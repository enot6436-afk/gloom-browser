"""Small built-in blocklist for Gloom (S4.2, stdlib-only, offline).

The rules ship with the application: there is no network access and no
filter-list download on startup. This module is intentionally pure so matching
can be checked without Qt. S4.3 adds optional rule overrides for user-triggered
list updates; bundled values remain the safe default.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

# Known ad/tracker hosts. A rule matches the exact host or any of its
# subdomains (e.g. "doubleclick.net" also blocks "googleads.g.doubleclick.net").
BLOCKED_DOMAINS: tuple[str, ...] = (
    "doubleclick.net",
    "googlesyndication.com",
    "googleadservices.com",
    "adservice.google.com",
    "google-analytics.com",
    "googletagmanager.com",
    "googletagservices.com",
    "advertising.com",
    "amazon-adsystem.com",
    "adnxs.com",
    "adsrvr.org",
    "criteo.com",
    "criteo.net",
    "taboola.com",
    "outbrain.com",
    "pubmatic.com",
    "rubiconproject.com",
    "openx.net",
    "casalemedia.com",
    "scorecardresearch.com",
    "quantserve.com",
    "facebook.net",
    "hotjar.com",
    "mixpanel.com",
    "segment.io",
    "segment.com",
    "amplitude.com",
    "yieldmo.com",
    "smartadserver.com",
    "smaato.net",
    "moatads.com",
    "adsafeprotected.com",
    "betrad.com",
    "bluekai.com",
    "demandbase.com",
    "popads.net",
)

# Conservative URL path fragments: only consulted for hosts that are not
# explicitly protected below, and never for top-level navigations.
BLOCKED_URL_PATTERNS: tuple[str, ...] = (
    "/pagead/",
    "/googleads/",
    "/doubleclick/",
    "/ads/",
    "/ad/",
    "/analytics/",
    "/track/",
    "/tracking/",
    "/pixel",
    "/beacon",
    "/banner",
)

# Essential first-party assets. These must never be blocked, otherwise normal
# browsing (and YouTube playback in particular) would break. Suffix rules cover
# the many CDN subdomains; exact rules avoid accidentally protecting ad
# subdomains of a general-purpose host such as google.com.
PROTECTED_SUFFIX_DOMAINS: tuple[str, ...] = (
    "youtube.com",
    "youtube-nocookie.com",
    "youtu.be",
    "googlevideo.com",
    "ytimg.com",
    "ggpht.com",
)
PROTECTED_EXACT_DOMAINS: tuple[str, ...] = (
    "google.com",
    "gstatic.com",
    "googleapis.com",
    "googleusercontent.com",
    "duckduckgo.com",
)


def host_from_url(url: Any) -> str:
    """Return a normalized host for *url* (or an empty string)."""
    if not isinstance(url, str) or not url.strip():
        return ""
    try:
        host = urlsplit(url.strip()).hostname or ""
    except ValueError:
        return ""
    host = host.strip().lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return host


def host_matches(host: str, domain: str) -> bool:
    """Whether *host* is *domain* or one of its subdomains."""
    if not host or not domain:
        return False
    return host == domain or host.endswith("." + domain)


def _resource_name(resource_type: Any) -> str:
    name = getattr(resource_type, "name", None)
    if isinstance(name, str):
        return name
    if resource_type is None:
        return ""
    return str(resource_type)


def _rule_tuple(value: Any, default: tuple[str, ...]) -> tuple[str, ...]:
    """Accept only simple string collections, otherwise keep bundled rules."""
    if not isinstance(value, (tuple, list)):
        return default
    items = tuple(str(item).strip().lower() for item in value if isinstance(item, str))
    return items or default


def should_block(
    url: Any,
    first_party_url: Any = "",
    resource_type: Any = None,
    *,
    domains: Iterable[str] | None = None,
    url_patterns: Iterable[str] | None = None,
) -> bool:
    """Return True when an adblock rule matches this request.

    ``resource_type`` may be a Qt enum or a plain name/string; keeping it
    opaque allows this helper to be tested without PySide6. Top-level
    navigations are never blocked so user navigation keeps working.

    S4.3: optional ``domains``/``url_patterns`` let a user-triggered list update
    supply additions. Protected domains are always the bundled ones, so an
    external list cannot break YouTube playback or essential first-party assets.
    """
    if not isinstance(url, str) or not url.strip():
        return False
    if "MainFrame" in _resource_name(resource_type):
        return False

    host = host_from_url(url)
    if not host:
        return False

    if any(host_matches(host, domain) for domain in PROTECTED_SUFFIX_DOMAINS):
        return False
    if host in PROTECTED_EXACT_DOMAINS:
        return False

    first_party_host = host_from_url(first_party_url)
    if first_party_host and host == first_party_host:
        return False

    blocked_domains = _rule_tuple(domains, BLOCKED_DOMAINS)
    blocked_patterns = _rule_tuple(url_patterns, BLOCKED_URL_PATTERNS)

    if any(host_matches(host, domain) for domain in blocked_domains):
        return True

    lowered = url.lower()
    return any(pattern in lowered for pattern in blocked_patterns)
