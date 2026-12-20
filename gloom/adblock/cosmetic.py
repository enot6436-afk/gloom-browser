"""Basic cosmetic element hiding for Gloom (stdlib-only, offline rules).

S4.3 injects a small, validated CSS rule set into pages for selected domains.
The rules are deliberately narrow: hiding broad containers (``body``, ``html``,
``*``) or YouTube's in-stream ad player would break normal browsing or video
playback. In-stream ads are left alone; only clearly separate ad overlays,
companion slots and feed display ads are hidden.

No Qt import lives here so rule matching/validation can be checked without a
GUI or PySide6.
"""

from __future__ import annotations

import json
import re
from typing import Any, Iterable

from gloom.adblock.blocklist import host_from_url, host_matches

# ``*`` applies to every host. Keep each selector specific to an ad widget.
BUILTIN_COSMETIC_SELECTORS: dict[str, tuple[str, ...]] = {
    "*": (
        "ins.adsbygoogle",
        ".adsbygoogle",
    ),
    "youtube.com": (
        ".ytp-ad-overlay-container",
        "#player-ads",
        ".ytd-display-ad-renderer",
    ),
}

MAX_SELECTORS_PER_DOMAIN = 200
MAX_SELECTOR_LENGTH = 200
MAX_DOMAINS = 200

# Only characters that are safe inside a CSS selector and cannot close a
# <style> element or introduce CSS declarations.
_SAFE_SELECTOR_RE = re.compile(r"^[A-Za-z0-9_ \t.#\[\]='\"^$~|:()*+>_-]+$")
_SAFE_DOMAIN_RE = re.compile(r"^[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?$")
_FORBIDDEN_SELECTORS = frozenset(
    {"*", "html", "body", "head", "title", "script", "style", "iframe", ":root"}
)
_DANGEROUS_SELECTOR_FRAGMENTS = (
    "url(",
    "expression(",
    "@import",
    "javascript:",
    "data:",
    "<!--",
)


def clean_domain(value: Any) -> str:
    """Return a normalized host/domain, or an empty string when invalid."""
    if not isinstance(value, str):
        return ""
    domain = value.strip().lower().rstrip(".")
    if not domain or domain == "*" or len(domain) > 253 or ".." in domain:
        return ""
    if not _SAFE_DOMAIN_RE.fullmatch(domain):
        return ""
    return domain


def clean_selector(value: Any) -> str:
    """Return a safe CSS selector, or an empty string when it must be dropped."""
    if not isinstance(value, str):
        return ""
    selector = value.strip()
    if not selector or len(selector) > MAX_SELECTOR_LENGTH:
        return ""
    if not _SAFE_SELECTOR_RE.fullmatch(selector):
        return ""
    lowered = selector.lower()
    if lowered in _FORBIDDEN_SELECTORS:
        return ""
    if any(fragment in lowered for fragment in _DANGEROUS_SELECTOR_FRAGMENTS):
        return ""
    return selector


def normalize_cosmetic_map(payload: Any) -> dict[str, tuple[str, ...]]:
    """Validate a downloaded cosmetic payload into a domain -> selectors map.

    Expected shape: ``{"selectors": {"youtube.com": [".ad"], "*": [".x"]}}``.
    Anything else yields an empty map so callers can safely fall back.
    """
    if not isinstance(payload, dict):
        return {}
    raw = payload.get("selectors")
    if not isinstance(raw, dict):
        return {}
    result: dict[str, tuple[str, ...]] = {}
    for key, values in list(raw.items())[:MAX_DOMAINS]:
        domain = "*" if isinstance(key, str) and key.strip() == "*" else clean_domain(key)
        if not domain or not isinstance(values, (list, tuple)):
            continue
        selectors: list[str] = []
        seen: set[str] = set()
        for value in values:
            selector = clean_selector(value)
            if selector and selector not in seen:
                seen.add(selector)
                selectors.append(selector)
            if len(selectors) >= MAX_SELECTORS_PER_DOMAIN:
                break
        if selectors:
            result[domain] = tuple(selectors)
    return result


def merge_cosmetic_maps(
    base: dict[str, Iterable[str]],
    extra: dict[str, Iterable[str]],
) -> dict[str, tuple[str, ...]]:
    """Merge maps without losing bundled rules; dedupe and cap each domain."""
    merged: dict[str, tuple[str, ...]] = {}
    domains = set(base) | set(extra)
    for domain in domains:
        if domain != "*" and not clean_domain(domain):
            continue
        seen: set[str] = set()
        ordered: list[str] = []
        for source in (base.get(domain, ()), extra.get(domain, ())):
            for value in source:
                selector = clean_selector(value)
                if selector and selector not in seen:
                    seen.add(selector)
                    ordered.append(selector)
                if len(ordered) >= MAX_SELECTORS_PER_DOMAIN:
                    break
            if len(ordered) >= MAX_SELECTORS_PER_DOMAIN:
                break
        if ordered:
            merged[domain] = tuple(ordered)
    return merged


def selectors_for_url(
    url: Any,
    rules: dict[str, Iterable[str]] | None = None,
) -> tuple[str, ...]:
    """Return selectors that apply to ``url`` (generic rules first).

    ``rules`` defaults to the bundled map. Host matching covers exact hosts and
    their subdomains, mirroring the network blocklist behavior.
    """
    source = BUILTIN_COSMETIC_SELECTORS if rules is None else rules
    host = host_from_url(url)
    result: list[str] = []
    seen: set[str] = set()
    for domain, selectors in source.items():
        if domain != "*" and not host_matches(host, domain):
            continue
        for value in selectors:
            selector = clean_selector(value)
            if selector and selector not in seen:
                seen.add(selector)
                result.append(selector)
    return tuple(result)


def build_cosmetic_script_source(
    rules: dict[str, Iterable[str]] | None = None,
) -> str:
    """Build a JS snippet that installs (or refreshes) a hidden-elements style.

    Selectors are sanitized before being JSON-encoded, so a downloaded list
    cannot inject arbitrary scripts/CSS declarations. The snippet uses the
    page's own hostname to select rules, which lets one script serve tabs and
    isolated panel profiles alike.
    """
    source = BUILTIN_COSMETIC_SELECTORS if rules is None else rules
    safe_map: dict[str, list[str]] = {}
    for domain, values in source.items():
        key = "*" if domain == "*" else clean_domain(domain)
        if not key:
            continue
        selectors = []
        for value in values:
            selector = clean_selector(value)
            if selector and selector not in selectors:
                selectors.append(selector)
        if selectors:
            safe_map[key] = selectors[:MAX_SELECTORS_PER_DOMAIN]

    encoded = json.dumps(safe_map, ensure_ascii=True, separators=(",", ":")).replace("</", "<\\/")
    return f"""(function () {{
  try {{
    var map = {encoded};
    var host = (window.location && window.location.hostname || '').toLowerCase();
    var seen = {{}};
    var selectors = [];
    function add(items) {{
      for (var i = 0; i < items.length; i++) {{
        var s = items[i];
        if (!seen[s]) {{ seen[s] = 1; selectors.push(s); }}
      }}
    }}
    add(map['*'] || []);
    for (var domain in map) {{
      if (!Object.prototype.hasOwnProperty.call(map, domain) || domain === '*') continue;
      if (host === domain || host.slice(-(domain.length + 1)) === '.' + domain) {{
        add(map[domain]);
      }}
    }}
    if (!selectors.length) return;
    var css = [];
    for (var j = 0; j < selectors.length; j++) {{
      css.push(selectors[j] + ' {{ display: none !important; }}');
    }}
    var style = document.querySelector('style[data-gloom-cosmetic="gloom"]');
    if (!style) {{
      style = document.createElement('style');
      style.setAttribute('data-gloom-cosmetic', 'gloom');
      var parent = document.head || document.documentElement;
      if (!parent) return;
      parent.appendChild(style);
    }}
    style.textContent = css.join('\\n');
  }} catch (e) {{}}
}})();"""
