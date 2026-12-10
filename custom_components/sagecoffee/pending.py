"""Settings the cloud is still holding for the machine.

A command is answered in two reports. The first comes when the cloud accepts
it: the machine's own values are unchanged and the new one sits in ``desired``.
The second comes when the machine has applied it and emptied ``desired``.
Showing only the machine's values makes an entity flip back to the old value
between the two, so a value waiting in ``desired`` is shown instead.
"""

from __future__ import annotations

from typing import Any

# Report key -> the coordinator's key. Only settings the machine is known to
# apply: one it ignores (the time zone) would stay in ``desired`` and be shown
# for good.
PENDING_SETTINGS = {
    "work_light_brightness": "work_light_brightness",
    "brightness": "brightness",
    "theme": "theme",
    "vol": "volume",
    "idle_time": "idle_time",
    "temp_unit": "temperature_unit",
}


def pending_settings(desired: Any) -> dict[str, Any]:
    """Return the settings waiting in a report's ``desired``, by coordinator key."""
    cfg = desired.get("cfg") if isinstance(desired, dict) else None
    default = cfg.get("default") if isinstance(cfg, dict) else None
    if not isinstance(default, dict):
        return {}
    return {
        state_key: default[key]
        for key, state_key in PENDING_SETTINGS.items()
        if key in default
    }
