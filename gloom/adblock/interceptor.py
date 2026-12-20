"""QtWebEngine request interceptor for Gloom's built-in adblock (S4.2).

The same interceptor instance is installed on the normal-tab profile and on
each isolated sidebar-panel profile. It has no network side effects.
"""

from __future__ import annotations

import sys
from typing import Any

from PySide6.QtCore import QObject, Signal
from PySide6.QtWebEngineCore import QWebEngineUrlRequestInterceptor

from gloom.adblock.blocklist import host_from_url, should_block
from gloom.adblock.lists import NetworkRules, get_network_rules


class AdblockRequestInterceptor(QWebEngineUrlRequestInterceptor):
    """Block matching subresource requests and count them for this session."""

    blocked = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._enabled = True
        self._blocked_count = 0
        self._send_dnt = False
        self._send_gpc = False
        self._rules = self._load_rules()

    @staticmethod
    def _load_rules() -> NetworkRules:
        """Read active rules once; bundled lists are the safe fallback."""
        try:
            return get_network_rules()
        except Exception as exc:
            print(f"[gloom.adblock] using bundled rules: {exc}", file=sys.stderr)
            return NetworkRules(domains=(), url_patterns=())

    def reload_rules(self) -> None:
        """Refresh cached rules after a background filter-list update."""
        self._rules = self._load_rules()

    def set_enabled(self, enabled: Any) -> None:
        self._enabled = bool(enabled)

    def is_enabled(self) -> bool:
        return self._enabled

    def blocked_count(self) -> int:
        return self._blocked_count

    def reset_count(self) -> None:
        self._blocked_count = 0

    def set_privacy_headers(self, dnt: Any, gpc: Any) -> None:
        """Enable/disable Do Not Track and Global Privacy Control headers."""
        self._send_dnt = bool(dnt)
        self._send_gpc = bool(gpc)

    def _apply_privacy_headers(self, info: Any) -> None:
        if not (self._send_dnt or self._send_gpc):
            return
        try:
            if self._send_dnt:
                info.setHttpHeader(b"DNT", b"1")
            if self._send_gpc:
                info.setHttpHeader(b"Sec-GPC", b"1")
        except Exception as exc:
            print(f"[gloom.adblock] privacy headers unavailable: {exc}", file=sys.stderr)

    def interceptRequest(self, info: Any) -> None:  # noqa: N802 - Qt API name
        """Qt callback; may run off the GUI thread, so only emit a signal."""
        self._apply_privacy_headers(info)
        if not self._enabled:
            return
        url = ""
        try:
            url = info.requestUrl().toString()
            first_party_url = ""
            try:
                first_party_url = info.firstPartyUrl().toString()
            except Exception:
                pass
            try:
                resource_type = info.resourceType()
            except Exception:
                resource_type = None
            if not should_block(
                url,
                first_party_url,
                resource_type,
                domains=self._rules.domains,
                url_patterns=self._rules.url_patterns,
            ):
                return
            info.block(True)
        except Exception as exc:
            print(f"[gloom.adblock] could not block request: {exc}", file=sys.stderr)
            return

        self._blocked_count += 1
        self.blocked.emit(host_from_url(url))
