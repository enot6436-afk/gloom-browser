"""Privacy mode foundation for Gloom (stdlib-only).

S4.1 introduces an explicit, small mode model that later steps can extend
(S4.2 adblock defaults, S5.1 settings UI). It deliberately has no side
effects: applying a mode only updates the config with safe, transparent
baseline values. There is no telemetry in any mode and no network work here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

STANDARD_MODE = "standard"
PRIVATE_MODE = "private"
CUSTOM_MODE = "custom"
UNSET_MODE = "unset"

PRIVACY_MODES: tuple[str, ...] = (STANDARD_MODE, PRIVATE_MODE, CUSTOM_MODE)

WIZARD_COMPLETED_KEY = "wizard_completed"
ADBLOCK_ENABLED_KEY = "adblock_enabled"


@dataclass(frozen=True)
class PrivacyPolicy:
    """Baseline policy for one privacy mode.

    ``telemetry_enabled`` is always False: telemetry is not implemented and
    must never be enabled by a mode. ``adblock_enabled`` is a default hint
    for S4.2; S4.1 does not implement request blocking.
    """

    mode: str
    adblock_enabled: bool = False
    telemetry_enabled: bool = False


def normalize_privacy_mode(value: Any) -> str:
    """Return a known mode, or UNSET_MODE for missing/invalid values."""
    if isinstance(value, str):
        candidate = value.strip().lower()
        if candidate in PRIVACY_MODES:
            return candidate
    return UNSET_MODE


def policy_for_mode(mode: Any) -> PrivacyPolicy:
    """Return the baseline policy for ``mode`` (safe default when unset)."""
    normalized = normalize_privacy_mode(mode)
    if normalized == UNSET_MODE:
        return PrivacyPolicy(mode=UNSET_MODE, adblock_enabled=False)
    # Custom starts from minimal defaults; S4.2/S5.1 can refine them.
    return PrivacyPolicy(
        mode=normalized,
        adblock_enabled=normalized != CUSTOM_MODE,
    )


def policy_from_config(config: Any) -> PrivacyPolicy:
    """Read the effective policy from a config dict without changing it."""
    if not isinstance(config, dict):
        return policy_for_mode(UNSET_MODE)
    privacy = config.get("privacy")
    if not isinstance(privacy, dict):
        return policy_for_mode(UNSET_MODE)

    mode = normalize_privacy_mode(privacy.get("mode"))
    baseline = policy_for_mode(mode)
    if mode == UNSET_MODE:
        return baseline

    stored_adblock = privacy.get(ADBLOCK_ENABLED_KEY)
    adblock_enabled = (
        stored_adblock if isinstance(stored_adblock, bool) else baseline.adblock_enabled
    )
    return PrivacyPolicy(mode=mode, adblock_enabled=adblock_enabled)


def wizard_completed(config: Any) -> bool:
    """Return True only for an explicitly confirmed privacy choice."""
    if not isinstance(config, dict):
        return False
    privacy = config.get("privacy")
    if not isinstance(privacy, dict):
        return False
    return privacy.get(WIZARD_COMPLETED_KEY) is True


def needs_privacy_wizard(config: Any) -> bool:
    """Whether the first-run wizard must be shown.

    Show it when no valid mode was chosen or when the choice was never
    confirmed (missing/reset flag). Invalid values are treated as unset, so
    a corrupted config safely leads to the wizard instead of a silent mode.
    """
    if not isinstance(config, dict):
        return True
    privacy = config.get("privacy")
    if not isinstance(privacy, dict):
        return True
    if normalize_privacy_mode(privacy.get("mode")) == UNSET_MODE:
        return True
    return not wizard_completed(config)


def apply_privacy_mode(config: dict[str, Any], mode: Any) -> PrivacyPolicy | None:
    """Persist a confirmed choice in memory; return its policy.

    Invalid/unset values are ignored so the wizard can be shown again.
    Disk persistence is left to the config module (the caller saves).
    """
    normalized = normalize_privacy_mode(mode)
    if normalized == UNSET_MODE:
        return None

    policy = policy_for_mode(normalized)
    privacy = config.get("privacy")
    if not isinstance(privacy, dict):
        privacy = {}
        config["privacy"] = privacy
    privacy["mode"] = normalized
    privacy[WIZARD_COMPLETED_KEY] = True
    privacy[ADBLOCK_ENABLED_KEY] = policy.adblock_enabled
    return policy
