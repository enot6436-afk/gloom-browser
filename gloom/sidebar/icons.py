"""Sidebar app icons for Gloom (no network).

Three icon sources are supported:
- ``builtin:<key>`` original brand logos bundled locally in
  ``gloom/assets/brand/<key>.png`` (from :mod:`gloom.sidebar.catalog`), with a
  locally painted fallback if an asset is ever missing
- local PNG/SVG paths saved on disk (for example a tab favicon saved by
  ``save_app_icon``)
- deterministic gradient monogram badges for any other pinned URL/name
"""

from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication

from gloom.sidebar.catalog import CATALOG, CatalogApp, catalog_entry, parse_builtin_icon
from gloom.sidebar.model import PinnedApp

_GENERIC_GRADIENTS = (
    ("#ff2d55", "#ff7a3d"),
    ("#3b82f6", "#22d3ee"),
    ("#8b5cf6", "#ec4899"),
    ("#10b981", "#3ddc84"),
    ("#f59e0b", "#ef4444"),
    ("#06b6d4", "#6366f1"),
)

_BRAND_ASSET_DIR = Path(__file__).resolve().parent.parent / "assets" / "brand"
_BRAND_ASSET_CACHE: dict[str, QPixmap] = {}


def _brand_asset_pixmap(key: str) -> QPixmap | None:
    """Load one bundled original brand logo (cached, no network)."""
    cached = _BRAND_ASSET_CACHE.get(key)
    if cached is not None and not cached.isNull():
        return cached
    path = _BRAND_ASSET_DIR / f"{key}.png"
    if not path.is_file():
        return None
    pixmap = QPixmap(str(path))
    if pixmap.isNull():
        return None
    _BRAND_ASSET_CACHE[key] = pixmap
    return pixmap


def _color(value: Any, fallback: str) -> QColor:
    color = QColor(str(value)) if value is not None else QColor()
    if not color.isValid():
        color = QColor(fallback)
    return color


def _with_alpha(color: QColor, alpha: int) -> QColor:
    result = QColor(color)
    result.setAlpha(max(0, min(255, int(alpha))))
    return result


def _hash_index(text: str, modulo: int) -> int:
    digest = hashlib.sha1(text.encode("utf-8", "ignore")).digest()
    return int.from_bytes(digest[:4], "big") % max(1, modulo)


def _initials(name: str, fallback: str = "G") -> str:
    words = [part for part in str(name or "").replace("_", " ").replace("-", " ").split() if part]
    if not words:
        words = [str(fallback or "G")]
    letters = "".join(word[0] for word in words[:2]).upper()
    letters = "".join(ch for ch in letters if ch.isalnum())
    if not letters:
        letters = str(fallback or "G")[:2].upper()
    return letters[:2]


def _host(url: str) -> str:
    try:
        from urllib.parse import urlsplit

        return (urlsplit(url).hostname or "").lower()
    except Exception:
        return ""


def _draw_text_glyph(painter: QPainter, text: str, size: float = 44.0) -> None:
    font = QFont("DejaVu Sans")
    font.setBold(True)
    font.setPixelSize(int(size))
    painter.setFont(font)
    painter.setPen(QColor("#ffffff"))
    painter.drawText(QRectF(4, 4, 92, 92), Qt.AlignmentFlag.AlignCenter, text)


def _draw_glyph(painter: QPainter, entry: CatalogApp | None, glyph: str, label: str) -> None:
    white = QColor("#ffffff")
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(white)
    if glyph == "play":
        path = QPainterPath()
        path.moveTo(37, 27)
        path.lineTo(74, 50)
        path.lineTo(37, 73)
        path.closeSubpath()
        painter.drawPath(path)
    elif glyph == "plane":
        path = QPainterPath()
        path.moveTo(16, 49)
        path.lineTo(85, 19)
        path.lineTo(60, 84)
        path.lineTo(46, 60)
        path.closeSubpath()
        painter.drawPath(path)
        painter.setBrush(QColor(255, 255, 255, 120))
        path2 = QPainterPath()
        path2.moveTo(46, 60)
        path2.lineTo(85, 19)
        path2.lineTo(50, 66)
        path2.closeSubpath()
        painter.drawPath(path2)
    elif glyph == "chat":
        path = QPainterPath()
        path.addRoundedRect(QRectF(20, 22, 60, 46), 18, 18)
        tail = QPainterPath()
        tail.moveTo(36, 64)
        tail.lineTo(34, 82)
        tail.lineTo(52, 66)
        tail.closeSubpath()
        path = path.united(tail)
        painter.drawPath(path)
        # Inner handset-ish curves in brand color.
        brand = _color(entry.colors[1] if entry else "#128c7e", "#128c7e")
        pen = QPen(brand, 6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(38, 35, 24, 22), 30 * 16, 230 * 16)
    elif glyph == "note":
        painter.setBrush(white)
        painter.drawEllipse(QPointF(39, 70), 11, 8)
        pen = QPen(white, 8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(49, 68), QPointF(49, 28))
        painter.drawLine(QPointF(49, 30), QPointF(73, 38))
        # Two-tone TikTok-ish edges.
        pen2 = QPen(QColor("#25f4ee"), 4)
        pen2.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen2)
        painter.drawLine(QPointF(45, 68), QPointF(45, 31))
    elif glyph == "camera":
        pen = QPen(white, 7)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(21, 28, 58, 48), 15, 15)
        painter.drawEllipse(QPointF(50, 52), 12, 12)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(white)
        painter.drawEllipse(QPointF(68, 38), 4, 4)
    elif glyph == "game":
        path = QPainterPath()
        path.addRoundedRect(QRectF(19, 29, 62, 42), 21, 21)
        painter.drawPath(path)
        brand = _color(entry.colors[0] if entry else "#5865f2", "#5865f2")
        painter.setBrush(brand)
        painter.drawEllipse(QPointF(39, 50), 6, 7)
        painter.drawEllipse(QPointF(61, 50), 6, 7)
        painter.drawRoundedRect(QRectF(43, 62, 14, 4), 2, 2)
    elif glyph == "music":
        pen = QPen(white, 8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(22, 36, 56, 26), 25 * 16, 130 * 16)
        painter.drawArc(QRectF(26, 48, 48, 22), 25 * 16, 130 * 16)
        painter.drawArc(QRectF(31, 60, 38, 16), 25 * 16, 130 * 16)
    elif glyph == "twitch":
        path = QPainterPath()
        path.moveTo(24, 24)
        path.lineTo(78, 24)
        path.lineTo(78, 64)
        path.lineTo(62, 64)
        path.lineTo(50, 78)
        path.lineTo(50, 64)
        path.lineTo(24, 64)
        path.closeSubpath()
        painter.drawPath(path)
        brand = _color(entry.colors[0] if entry else "#9146ff", "#9146ff")
        pen = QPen(brand, 6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(40, 39), QPointF(40, 52))
        painter.drawLine(QPointF(61, 39), QPointF(61, 52))
    elif glyph == "x":
        pen = QPen(white, 10)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(28, 27), QPointF(72, 73))
        painter.drawLine(QPointF(72, 27), QPointF(28, 73))
    elif glyph == "reddit":
        painter.drawEllipse(QPointF(50, 54), 23, 21)
        painter.setBrush(white)
        painter.drawEllipse(QPointF(50, 22), 7, 7)
        pen = QPen(white, 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(50, 29), QPointF(50, 38))
        painter.drawLine(QPointF(50, 30), QPointF(64, 24))
        brand = _color(entry.colors[0] if entry else "#ff4500", "#ff4500")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(brand)
        painter.drawEllipse(QPointF(41, 51), 4, 4)
        painter.drawEllipse(QPointF(59, 51), 4, 4)
        pen = QPen(brand, 4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(QRectF(40, 54, 20, 14), 200 * 16, 140 * 16)
    elif glyph == "mail":
        pen = QPen(white, 6)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(QRectF(18, 29, 64, 44), 8, 8)
        painter.drawPolyline([QPointF(22, 34), QPointF(50, 55), QPointF(78, 34)])
    elif glyph == "spark":
        path = QPainterPath()
        path.moveTo(50, 15)
        path.quadTo(55, 45, 85, 50)
        path.quadTo(55, 55, 50, 85)
        path.quadTo(45, 55, 15, 50)
        path.quadTo(45, 45, 50, 15)
        painter.drawPath(path)
    elif glyph == "branch":
        pen = QPen(white, 7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(white)
        painter.drawEllipse(QPointF(31, 30), 8, 8)
        painter.drawEllipse(QPointF(31, 72), 8, 8)
        painter.drawEllipse(QPointF(69, 43), 8, 8)
        painter.drawLine(QPointF(31, 38), QPointF(31, 64))
        path = QPainterPath()
        path.moveTo(31, 52)
        path.cubicTo(31, 42, 49, 43, 61, 43)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
    else:
        text = "VK" if (entry and entry.key == "vk") else ("P" if (entry and entry.key == "pinterest") else ("N" if (entry and entry.key == "netflix") else _initials(label)))
        _draw_text_glyph(painter, text, 42.0 if len(text) <= 1 else 34.0)


def _rounded_gradient_pixmap(
    size: int,
    scale: int,
    color_a: str,
    color_b: str,
    entry: CatalogApp | None = None,
    label: str = "G",
) -> QPixmap:
    scale = max(1, int(scale))
    size = max(8, int(size))
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        painter.scale((size * scale) / 100.0, (size * scale) / 100.0)
        gradient = QLinearGradient(8, 4, 92, 96)
        first = _color(color_a, "#ff2d55")
        second = _color(color_b, "#ff7a3d")
        gradient.setColorAt(0.0, first.lighter(112))
        gradient.setColorAt(0.55, first)
        gradient.setColorAt(1.0, second)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(QRectF(3, 3, 94, 94), 28, 28)
        # Subtle top gloss.
        gloss = QLinearGradient(0, 0, 0, 55)
        gloss.setColorAt(0.0, QColor(255, 255, 255, 46))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setBrush(gloss)
        painter.drawRoundedRect(QRectF(8, 6, 84, 48), 22, 22)
        glyph = entry.glyph if entry is not None else "monogram"
        _draw_glyph(painter, entry, glyph, label)
    finally:
        painter.end()
    if scale > 1:
        try:
            pixmap.setDevicePixelRatio(float(scale))
        except Exception:
            pass
    return pixmap


def brand_pixmap(key: Any, size: int = 24, scale: int = 2) -> QPixmap:
    entry = catalog_entry(key)
    if entry is None:
        return _rounded_gradient_pixmap(size, scale, "#ff2d55", "#ff7a3d", None, "G")
    source = _brand_asset_pixmap(entry.key)
    if source is not None:
        logical = max(8, int(size))
        scale = max(1, int(scale))
        pixel = logical * scale
        scaled = source.scaled(
            pixel,
            pixel,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        canvas = QPixmap(pixel, pixel)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        try:
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            painter.drawPixmap(
                (pixel - scaled.width()) // 2,
                (pixel - scaled.height()) // 2,
                scaled,
            )
        finally:
            painter.end()
        if scale > 1:
            try:
                canvas.setDevicePixelRatio(float(scale))
            except Exception:
                pass
        return canvas
    return _rounded_gradient_pixmap(size, scale, entry.colors[0], entry.colors[1], entry, entry.name)


def generic_pixmap(
    name: str,
    url: str,
    size: int = 24,
    scale: int = 2,
    accent: str = "#ff2d55",
    accent2: str = "#ff7a3d",
) -> QPixmap:
    seed = f"{_host(url)}|{name}|{url}"
    # Prefer brand colours for known domains even if the icon token is missing.
    from gloom.sidebar.catalog import catalog_entry_for_url

    entry = catalog_entry_for_url(url)
    if entry is not None:
        return brand_pixmap(entry.key, size, scale)
    pair = _GENERIC_GRADIENTS[_hash_index(seed, len(_GENERIC_GRADIENTS))]
    label = _initials(name) if str(name or "").strip() else _initials(_host(url) or url)
    # Keep accent influence for unknown generic apps while staying distinguishable.
    if not str(name or "").strip():
        pair = (accent, accent2)
    return _rounded_gradient_pixmap(size, scale, pair[0], pair[1], None, label)


def _icon_from_pixmaps(pixmaps: list[QPixmap]) -> QIcon:
    icon = QIcon()
    for pixmap in pixmaps:
        if pixmap is not None and not pixmap.isNull():
            icon.addPixmap(pixmap)
    return icon


def existing_icon_path(icon: Any) -> Path | None:
    text = icon.strip() if isinstance(icon, str) else ""
    if not text or len(text) > 4000:
        return None
    try:
        path = Path(text).expanduser()
        return path if path.is_file() else None
    except (OSError, ValueError):
        return None


def app_icon(
    app: PinnedApp | Any,
    *,
    size: int = 24,
    accent: str = "#ff2d55",
    accent2: str = "#ff7a3d",
) -> QIcon:
    """Return the best available local icon for a PinnedApp-like object."""
    if isinstance(app, PinnedApp):
        icon_value, name, url = app.icon, app.name, app.url
    else:
        icon_value = getattr(app, "icon", "")
        name = getattr(app, "name", "")
        url = getattr(app, "url", "")
    path = existing_icon_path(icon_value)
    if path is not None:
        loaded = QIcon(str(path))
        if not loaded.isNull():
            return loaded
    key = parse_builtin_icon(icon_value)
    if key:
        return _icon_from_pixmaps([brand_pixmap(key, size, 1), brand_pixmap(key, size, 2)])
    try:
        from gloom.sidebar.favicon import cached_favicon_path

        fetched = cached_favicon_path(url)
    except Exception:
        fetched = None
    if fetched is not None:
        loaded = QIcon(str(fetched))
        if not loaded.isNull():
            return loaded
    return _icon_from_pixmaps(
        [
            generic_pixmap(str(name), str(url), size, 1, accent, accent2),
            generic_pixmap(str(name), str(url), size, 2, accent, accent2),
        ]
    )


def icon_from_pixmap(pixmap: QPixmap) -> QIcon:
    icon = QIcon()
    if pixmap is not None and not pixmap.isNull():
        icon.addPixmap(pixmap)
    return icon


def save_app_icon(icon: QIcon | None, seed: str) -> str:
    """Save a tab favicon locally into the Gloom data dir; return its path or ""."""
    if icon is None:
        return ""
    try:
        if icon.isNull():
            return ""
        pixmap = icon.pixmap(64, 64)
        if pixmap is None or pixmap.isNull():
            return ""
        from gloom.browser.storage import get_data_dir

        target_dir = get_data_dir() / "sidebar_icons"
        target_dir.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha1(str(seed or "app").encode("utf-8", "ignore")).hexdigest()[:16]
        target = target_dir / f"app-{digest}.png"
        fd, tmp_name = tempfile.mkstemp(prefix=target.name + ".", suffix=".tmp", dir=str(target_dir))
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            if not pixmap.save(str(tmp_path), "PNG"):
                tmp_path.unlink(missing_ok=True)
                return ""
            os.replace(tmp_path, target)
        except Exception:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            return ""
        return str(target)
    except Exception:
        return ""


def clear_saved_app_icon(icon_value: Any) -> None:
    """Best-effort cleanup when removing a pinned app with a saved favicon."""
    path = existing_icon_path(icon_value)
    if path is None:
        return
    try:
        from gloom.browser.storage import get_data_dir

        icon_dir = (get_data_dir() / "sidebar_icons").resolve()
        resolved = path.resolve()
        if resolved.parent == icon_dir and resolved.suffix.lower() == ".png":
            resolved.unlink(missing_ok=True)
    except Exception:
        pass


__all__ = [
    "app_icon",
    "brand_pixmap",
    "clear_saved_app_icon",
    "existing_icon_path",
    "generic_pixmap",
    "icon_from_pixmap",
    "save_app_icon",
]
