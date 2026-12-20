"""Chrome Web Store search and one-click installs for Gloom.

The store is intentionally small and dependency-free: Chrome Web Store search
results are read from the server-rendered search page (no JavaScript/headless
browser required), packages are downloaded from Google's official CRX update
endpoint, stripped of the CRX envelope and installed through
:class:`gloom.browser.extensions.ExtensionsController` (Manifest V3 only).

All network activity happens only after an explicit user search/install from
the Extensions settings page; startup never contacts the store.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

STORE_SEARCH_URL = "https://chromewebstore.google.com/search/"
CRX_DOWNLOAD_URL = (
    "https://clients2.google.com/service/update2/crx"
    "?response=redirect&prodversion=131.0&acceptformat=crx2,crx3"
    "&x=id%3D{ext_id}%26uc"
)
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
MAX_CRX_BYTES = 100 * 1024 * 1024
MAX_ICON_BYTES = 1024 * 1024

_EXTENSION_ID_RE = re.compile(r"^[a-p]{32}$")
_CALLBACK_RE = re.compile(
    r"AF_initDataCallback\(\{key:\s*'[^']*',\s*hash:\s*'[^']*',\s*data:(.*?),"
    r"\s*sideChannel:\s*\{.*?\}\}\);",
    re.S,
)


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_search_html(html: str, limit: int = 12) -> list[dict[str, Any]]:
    """Extract Manifest V3 extensions from a Chrome Web Store search page."""
    if not isinstance(html, str) or not html:
        return []
    collected: list[Any] = []
    for match in _CALLBACK_RE.finditer(html):
        raw = match.group(1)
        if "manifest_version" not in raw:
            continue
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            continue

        def walk(node: Any, depth: int = 0) -> None:
            if depth > 14 or not isinstance(node, list):
                return
            if (
                len(node) >= 19
                and isinstance(node[0], str)
                and _EXTENSION_ID_RE.match(node[0])
                and isinstance(node[2], str)
            ):
                collected.append(node)
                return
            for child in node:
                walk(child, depth + 1)

        walk(data)
        if collected:
            break

    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in collected:
        ext_id = item[0]
        if ext_id in seen:
            continue
        manifest: dict[str, Any] = {}
        raw_manifest = item[18] if len(item) > 18 else ""
        if isinstance(raw_manifest, str) and raw_manifest.strip():
            try:
                loaded = json.loads(raw_manifest)
                if isinstance(loaded, dict):
                    manifest = loaded
            except (ValueError, TypeError):
                manifest = {}
        manifest_version = manifest.get("manifest_version")
        # Qt WebEngine supports Manifest V3 only; never offer incompatible
        # store entries that would fail to install.
        if manifest_version not in (3, None):
            continue
        seen.add(ext_id)
        category = ""
        if len(item) > 11 and isinstance(item[11], list) and item[11]:
            category = str(item[11][0] or "")
        results.append(
            {
                "id": ext_id,
                "name": str(item[2] or ext_id).strip() or ext_id,
                "description": " ".join(str(item[6] or "").split()),
                "icon_url": str(item[5] or "") if len(item) > 5 else "",
                "rating": _as_float(item[3] if len(item) > 3 else 0),
                "rating_count": _as_int(item[4] if len(item) > 4 else 0),
                "users": _as_int(item[14] if len(item) > 14 else 0),
                "category": category,
                "manifest_version": manifest_version,
            }
        )
        if len(results) >= max(1, limit):
            break
    return results


def _read_varint(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while offset < len(data):
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, offset
        shift += 7
        if shift > 63:
            break
    raise ValueError("Corrupt CRX protobuf")


def _protobuf_fields(data: bytes) -> list[tuple[int, int, Any]]:
    fields: list[tuple[int, int, Any]] = []
    offset = 0
    while offset < len(data):
        tag, offset = _read_varint(data, offset)
        field, wire = tag >> 3, tag & 7
        if wire == 0:
            value, offset = _read_varint(data, offset)
            fields.append((field, wire, value))
        elif wire == 1:
            if offset + 8 > len(data):
                raise ValueError("Corrupt CRX header")
            fields.append((field, wire, data[offset : offset + 8]))
            offset += 8
        elif wire == 2:
            length, offset = _read_varint(data, offset)
            if offset + length > len(data):
                raise ValueError("Corrupt CRX header")
            fields.append((field, wire, data[offset : offset + length]))
            offset += length
        elif wire == 5:
            if offset + 4 > len(data):
                raise ValueError("Corrupt CRX header")
            fields.append((field, wire, data[offset : offset + 4]))
            offset += 4
        else:
            raise ValueError("Corrupt CRX header")
    return fields


def crx_public_key(data: bytes) -> bytes:
    """Return the signing public key (SPKI DER) embedded in a CRX package."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 16:
        raise ValueError("Downloaded file is not a CRX extension package")
    blob = bytes(data)
    if blob[:4] != b"Cr24":
        raise ValueError("Downloaded file is not a CRX extension package")
    version = int.from_bytes(blob[4:8], "little")
    if version == 2:
        pub_len = int.from_bytes(blob[8:12], "little")
        if 16 + pub_len > len(blob):
            raise ValueError("Corrupt CRX header")
        return blob[16 : 16 + pub_len]
    if version != 3:
        raise ValueError(f"Unsupported CRX version: {version}")
    header_len = int.from_bytes(blob[8:12], "little")
    header = blob[12 : 12 + header_len]
    if len(header) != header_len:
        raise ValueError("Corrupt CRX header")
    proofs: list[bytes] = []
    crx_id = b""
    for field, wire, value in _protobuf_fields(header):
        # sha256_with_rsa = 2, sha256_with_ecdsa = 3, + other proof types
        if field in (2, 3) and wire == 2 and isinstance(value, bytes):
            for sub_field, sub_wire, sub_value in _protobuf_fields(value):
                if sub_field == 1 and sub_wire == 2 and isinstance(sub_value, bytes):
                    proofs.append(sub_value)
        elif field == 10000 and wire == 2 and isinstance(value, bytes):
            for sub_field, sub_wire, sub_value in _protobuf_fields(value):
                if sub_field == 1 and sub_wire == 2 and isinstance(sub_value, bytes):
                    crx_id = sub_value
    # A CRX3 header may carry developer and publisher proofs; the real
    # extension ID is the proof whose key hashes to signed_header_data.crx_id.
    if crx_id and proofs:
        for proof in proofs:
            digest = hashlib.sha256(proof).digest()[:16]
            if digest == crx_id[:16]:
                return proof
    if proofs:
        return proofs[0]
    raise ValueError("CRX package has no public key")


def crx_zip_payload(data: bytes) -> bytes:
    """Return the ZIP payload contained in a CRX2/CRX3 package."""
    if not isinstance(data, (bytes, bytearray)) or len(data) < 16:
        raise ValueError("Downloaded file is not a CRX extension package")
    blob = bytes(data)
    if blob[:4] != b"Cr24":
        if blob[:2] == b"PK":
            return blob
        raise ValueError("Downloaded file is not a CRX extension package")
    version = int.from_bytes(blob[4:8], "little")
    if version == 3:
        header_len = int.from_bytes(blob[8:12], "little")
        offset = 12 + header_len
    elif version == 2:
        pub_len = int.from_bytes(blob[8:12], "little")
        sig_len = int.from_bytes(blob[12:16], "little")
        offset = 16 + pub_len + sig_len
    else:
        raise ValueError(f"Unsupported CRX version: {version}")
    if offset <= 0 or offset >= len(blob):
        raise ValueError("Corrupt CRX header")
    payload = blob[offset:]
    if payload[:2] != b"PK":
        raise ValueError("CRX does not contain a ZIP archive")
    return payload


def extract_extension_zip(
    zip_bytes: bytes, dest_dir: Path, public_key: bytes | None = None
) -> Path:
    """Safely extract a Manifest V3 extension ZIP into ``dest_dir``.

    When ``public_key`` is supplied (Chrome Web Store CRX), the extracted
    manifest gets Chromium's ``key`` field so the installed extension keeps
    its real store ID instead of a hash of the temporary extraction path.
    """
    dest = Path(dest_dir)
    tmp = dest.with_name(dest.name + ".tmp")
    try:
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
            infos = archive.infolist()
            names = {info.filename.replace("\\", "/") for info in infos}
            if "manifest.json" not in names:
                raise ValueError("Extension package has no manifest.json")
            for info in infos:
                raw_name = info.filename.replace("\\", "/")
                if not raw_name or raw_name.endswith("/"):
                    continue
                parts = [part for part in raw_name.split("/") if part not in ("", ".")]
                if not parts or raw_name.startswith("/") or ".." in parts:
                    raise ValueError("Unsafe path inside extension archive")
                target = tmp.joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info, "r") as source, open(target, "wb") as output:
                    shutil.copyfileobj(source, output)
        manifest_path = tmp / "manifest.json"
        if not manifest_path.is_file():
            raise ValueError("Extension package has no manifest.json")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ValueError("Invalid manifest.json in extension package") from exc
        if not isinstance(manifest, dict):
            raise ValueError("Invalid manifest.json in extension package")
        if manifest.get("manifest_version") != 3:
            raise ValueError("Only Manifest V3 extensions are supported")
        if public_key:
            manifest["key"] = base64.b64encode(bytes(public_key)).decode("ascii")
            manifest_path.write_text(
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        if dest.exists():
            shutil.rmtree(dest)
        tmp.rename(dest)
        return dest
    except Exception:
        try:
            if tmp.exists():
                shutil.rmtree(tmp, ignore_errors=True)
        except OSError:
            pass
        raise


class ExtensionStore(QObject):
    """Async Chrome Web Store client bound to an ExtensionsController."""

    search_started = Signal(str)
    search_finished = Signal(object)  # list[dict]
    search_failed = Signal(str)
    icon_ready = Signal(str)
    install_started = Signal(str, str)  # extension id, name
    install_failed = Signal(str, str, str)  # extension id, name, error

    def __init__(
        self,
        extensions: Any,
        data_dir: Path | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._extensions = extensions
        self._data_dir = Path(data_dir) if data_dir is not None else None
        self._nam = QNetworkAccessManager(self)
        self._search_reply: Any = None
        self._search_token = 0
        self._results: dict[str, dict[str, Any]] = {}
        self._icon_urls: dict[str, str] = {}
        self._icon_pixmaps: dict[str, QPixmap] = {}
        self._icon_replies: set[Any] = set()
        self._crx_replies: dict[str, Any] = {}
        self._downloading: set[str] = set()
        self._awaiting_install: set[str] = set()
        try:
            if extensions is not None and hasattr(extensions, "install_settled"):
                extensions.install_settled.connect(self._on_install_settled)
        except Exception:
            pass

    # ---------------------------- Paths ----------------------------
    def _store_dir(self) -> Path:
        if self._data_dir is not None:
            return self._data_dir / "extensions" / "store"
        try:
            from gloom.browser.storage import get_data_dir

            return Path(get_data_dir()) / "extensions" / "store"
        except Exception:
            return Path.home() / ".local" / "share" / "gloom" / "extensions" / "store"

    def _package_dir(self, ext_id: str) -> Path:
        return self._store_dir() / "packages" / ext_id

    def _icon_cache_path(self, ext_id: str) -> Path:
        return self._store_dir() / "icons" / f"{ext_id}.img"

    # ---------------------------- State ----------------------------
    def is_available(self) -> bool:
        try:
            return bool(self._extensions is not None and self._extensions.is_available())
        except Exception:
            return False

    def is_installing(self, ext_id: str) -> bool:
        return bool(ext_id) and (
            ext_id in self._downloading or ext_id in self._awaiting_install
        )

    def _request_headers(self) -> QNetworkRequest:
        request = QNetworkRequest()
        request.setHeader(
            QNetworkRequest.KnownHeaders.UserAgentHeader, BROWSER_USER_AGENT
        )
        request.setAttribute(
            QNetworkRequest.Attribute.RedirectPolicyAttribute,
            QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy,
        )
        return request

    def _on_install_settled(self, ext_id: str, _ok: bool) -> None:
        self._awaiting_install.discard(str(ext_id or ""))

    # ---------------------------- Search ----------------------------
    def search(self, query: str) -> bool:
        text = " ".join(str(query or "").split())
        if not text:
            return False
        self.cancel_search()
        self._search_token += 1
        token = self._search_token
        self.search_started.emit(text)
        request = self._request_headers()
        request.setUrl(QUrl(STORE_SEARCH_URL + quote(text, safe="")))
        reply = self._nam.get(request)
        self._search_reply = reply
        reply.finished.connect(lambda r=reply, tok=token: self._finish_search(r, tok))
        return True

    def cancel_search(self) -> None:
        reply = self._search_reply
        self._search_reply = None
        if reply is not None:
            try:
                reply.abort()
                reply.deleteLater()
            except RuntimeError:
                pass

    def _finish_search(self, reply: Any, token: int) -> None:
        if reply is not self._search_reply or token != self._search_token:
            try:
                reply.deleteLater()
            except RuntimeError:
                pass
            return
        self._search_reply = None
        try:
            error = reply.error()
            status = reply.attribute(
                QNetworkRequest.Attribute.HttpStatusCodeAttribute
            )
            body = bytes(reply.readAll())
            error_text = str(reply.errorString() or "")
        except RuntimeError:
            return
        finally:
            try:
                reply.deleteLater()
            except RuntimeError:
                pass
        if error != QNetworkReply.NetworkError.NoError:
            self.search_failed.emit(error_text or "Network error")
            return
        if status is not None and int(status) != 200:
            self.search_failed.emit(f"HTTP {int(status)}")
            return
        try:
            html = body.decode("utf-8", "replace")
            results = parse_search_html(html, limit=12)
        except Exception as exc:
            self.search_failed.emit(str(exc))
            return
        self._results = {item["id"]: item for item in results}
        for item in results:
            if item.get("icon_url"):
                self._icon_urls[item["id"]] = str(item["icon_url"])
        self.search_finished.emit(results)

    # ---------------------------- Icons ----------------------------
    def icon_pixmap(self, ext_id: str, url: str = "", size: int = 40) -> QPixmap:
        ext_id = str(ext_id or "")
        if not ext_id:
            return QPixmap()
        cached = self._icon_pixmaps.get(ext_id)
        if cached is not None and not cached.isNull():
            return cached
        cache_file = self._icon_cache_path(ext_id)
        try:
            if cache_file.is_file() and cache_file.stat().st_size <= MAX_ICON_BYTES:
                pixmap = QPixmap(str(cache_file))
                if not pixmap.isNull():
                    pixmap = pixmap.scaled(
                        size,
                        size,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    self._icon_pixmaps[ext_id] = pixmap
                    return pixmap
        except OSError:
            pass
        icon_url = str(url or self._icon_urls.get(ext_id) or "").strip()
        if icon_url and all(
            self._icon_url_of(reply) != icon_url for reply in self._icon_replies
        ):
            self._fetch_icon(ext_id, icon_url, size)
        return QPixmap()

    def _icon_url_of(self, reply: Any) -> str:
        try:
            return str(reply.property("gloom_icon_url") or "")
        except RuntimeError:
            return ""

    def _fetch_icon(self, ext_id: str, url: str, size: int) -> None:
        request = self._request_headers()
        request.setUrl(QUrl(url))
        reply = self._nam.get(request)
        try:
            reply.setProperty("gloom_icon_url", url)
        except Exception:
            pass
        self._icon_replies.add(reply)
        reply.finished.connect(
            lambda r=reply, eid=ext_id, sz=size: self._finish_icon(r, eid, sz)
        )

    def _finish_icon(self, reply: Any, ext_id: str, size: int) -> None:
        self._icon_replies.discard(reply)
        try:
            error = reply.error()
            body = bytes(reply.readAll()) if error == QNetworkReply.NetworkError.NoError else b""
        except RuntimeError:
            return
        finally:
            try:
                reply.deleteLater()
            except RuntimeError:
                pass
        if not body or len(body) > MAX_ICON_BYTES:
            return
        pixmap = QPixmap()
        if not pixmap.loadFromData(body):
            return
        scaled = pixmap.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._icon_pixmaps[ext_id] = scaled
        try:
            cache_file = self._icon_cache_path(ext_id)
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_bytes(body)
        except OSError:
            pass
        self.icon_ready.emit(ext_id)

    # ---------------------------- Install ----------------------------
    def install(self, ext_id: str, name: str = "", icon_url: str = "") -> bool:
        ext_id = str(ext_id or "").strip()
        if not ext_id or not _EXTENSION_ID_RE.match(ext_id):
            return False
        label = str(name or ext_id).strip() or ext_id
        if not self.is_available():
            self.install_failed.emit(ext_id, label, "extensions unavailable")
            return False
        if self.is_installing(ext_id):
            return False
        try:
            for ext in self._extensions.extensions():
                if str(ext.get("id") or "") == ext_id and ext.get("installed", True):
                    return False
        except Exception:
            pass
        if icon_url:
            self._icon_urls[ext_id] = str(icon_url)
        self._downloading.add(ext_id)
        self.install_started.emit(ext_id, label)
        request = self._request_headers()
        request.setUrl(QUrl(CRX_DOWNLOAD_URL.format(ext_id=ext_id)))
        reply = self._nam.get(request)
        self._crx_replies[ext_id] = reply
        reply.finished.connect(
            lambda r=reply, eid=ext_id, nm=label: self._finish_crx(r, eid, nm)
        )
        return True

    def _finish_crx(self, reply: Any, ext_id: str, name: str) -> None:
        if self._crx_replies.get(ext_id) is reply:
            self._crx_replies.pop(ext_id, None)
        if ext_id in self._downloading:
            self._downloading.discard(ext_id)
        else:
            # A stale/cancelled reply; ignore its result entirely.
            try:
                reply.deleteLater()
            except RuntimeError:
                pass
            return
        try:
            error = reply.error()
            status = reply.attribute(
                QNetworkRequest.Attribute.HttpStatusCodeAttribute
            )
            body = bytes(reply.readAll())
            error_text = str(reply.errorString() or "")
        except RuntimeError:
            return
        finally:
            try:
                reply.deleteLater()
            except RuntimeError:
                pass
        if error != QNetworkReply.NetworkError.NoError:
            self.install_failed.emit(ext_id, name, error_text or "Network error")
            return
        if status is not None and int(status) != 200:
            self.install_failed.emit(ext_id, name, f"HTTP {int(status)}")
            return
        if len(body) > MAX_CRX_BYTES:
            self.install_failed.emit(ext_id, name, "package is too large")
            return
        try:
            payload = crx_zip_payload(body)
            public_key = crx_public_key(body)
            package_dir = extract_extension_zip(
                payload, self._package_dir(ext_id), public_key
            )
        except Exception as exc:
            self.install_failed.emit(ext_id, name, str(exc))
            return
        try:
            accepted = bool(self._extensions.install(str(package_dir)))
        except Exception as exc:
            print(f"[gloom.extensions] store install failed: {exc}", file=sys.stderr)
            accepted = False
        if accepted:
            self._awaiting_install.add(ext_id)
        else:
            self.install_failed.emit(ext_id, name, "extension manager rejected the package")

    def shutdown(self) -> None:
        self.cancel_search()
        for reply in list(self._icon_replies):
            try:
                reply.abort()
                reply.deleteLater()
            except RuntimeError:
                pass
        self._icon_replies.clear()
        for reply in list(self._crx_replies.values()):
            try:
                reply.abort()
                reply.deleteLater()
            except RuntimeError:
                pass
        self._crx_replies.clear()
        self._downloading.clear()
        self._awaiting_install.clear()


__all__ = [
    "BROWSER_USER_AGENT",
    "CRX_DOWNLOAD_URL",
    "ExtensionStore",
    "STORE_SEARCH_URL",
    "crx_public_key",
    "crx_zip_payload",
    "extract_extension_zip",
    "parse_search_html",
]
