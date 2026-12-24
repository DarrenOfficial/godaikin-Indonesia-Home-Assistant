"""
Which settings each GO DAIKIN app feature sends.

The payloads, conflicts and mode limits follow the GO DAIKIN app (2.2.91), so a
Command from Home Assistant leaves the unit in the same state as the app would.
This module has no Home Assistant imports so it can be tested on its own.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from .types import AircondMode, AircondSwing, ShadowState

Payload = dict[str, int]

COOL = (AircondMode.COOL,)
COOL_DRY = (AircondMode.COOL, AircondMode.DRY)

# --- Fan -----------------------------------------------------------------------

FAN_AUTO = "auto"
FAN_QUIET = "quiet"
FAN_LOW = "low"

# mode: (Set_Fan, Set_FanExtend). "low", "medium" and "high" send the same
# Set_Fan as on 3-level units, so automations work on both.
_FAN_LEVELS_5 = {
    "low": (2, 0),
    "medium_low": (2, 1),
    "medium": (4, 0),
    "medium_high": (8, 1),
    "high": (8, 0),
}
_FAN_LEVELS_3 = {"low": (2, 0), "medium": (4, 0), "high": (8, 0)}
_SET_FAN_AUTO = 128


def has_five_fan_levels(state: ShadowState) -> bool:
    """The app shows 5 levels on units with this control algorithm, else 3."""
    return state.Inf_IDAlgo == 1


def fan_modes(state: ShadowState) -> list[str]:
    levels = _FAN_LEVELS_5 if has_five_fan_levels(state) else _FAN_LEVELS_3
    quiet = [FAN_QUIET] if state.Ena_Silent else []
    return [FAN_AUTO, *quiet, *levels]


def fan_mode(state: ShadowState) -> str | None:
    if state.Ena_Silent and state.Set_Silent:
        return FAN_QUIET
    if state.Set_Fan == _SET_FAN_AUTO:
        return FAN_AUTO
    if has_five_fan_levels(state):
        for mode, level in _FAN_LEVELS_5.items():
            if level == (state.Set_Fan, state.Set_FanExtend):
                return mode
    for mode, (fan, _) in _FAN_LEVELS_3.items():
        if fan == state.Set_Fan:
            return mode
    return None


def fan_payload(state: ShadowState, mode: str) -> Payload:
    if mode == FAN_QUIET:
        return feature_on(state, "Set_Silent")
    payload = _off(state, ["Set_Silent", "Set_Turbo"])
    if mode == FAN_AUTO:
        fan, extend = _SET_FAN_AUTO, 0
    else:
        # Fall back to a 5-level mode's Set_Fan on a 3-level unit.
        fan, extend = _FAN_LEVELS_5[mode]
    payload["Set_Fan"] = fan
    if has_five_fan_levels(state):
        payload["Set_FanExtend"] = extend
    return payload


# --- On/off features and what they exclude -------------------------------------

_ENABLE_FIELDS = {
    "Set_Breeze": "Ena_Breeze",
    "Set_CFAir": "Ena_CFAir",
    "Set_Ecoplus": "Ena_Ecoplus",
    "Set_Icoolx": "Ena_Icoolx",
    "Set_IntEye": "Ena_IntEye",
    "Set_LRLvr": "Ena_LRSwing",
    "Set_MDemand": "Ena_MDemand",
    "Set_MoSupp": "Ena_MoSupp",
    "Set_ODQuiet": "Ena_ODQuiet",
    "Set_Silent": "Ena_Silent",
    "Set_SmEcomax": "Ena_SmEcomax",
    "Set_SmPwrfulplus": "Ena_SmPwrfulplus",
    "Set_SmSleepplus": "Ena_SmSleepplus",
    "Set_Turbo": "Ena_Turbo",
}

# Settings the app switches off when it switches one of these on.
_EXCLUDES = {
    "Set_CFAir": ("Set_Swing", "Set_LRLvr"),
    "Set_Icoolx": ("Set_MoSupp", "Set_MDemand"),
    "Set_MDemand": ("Set_Silent", "Set_Turbo", "Set_Icoolx"),
    "Set_MoSupp": ("Set_Icoolx", "Set_ODQuiet"),
    "Set_ODQuiet": ("Set_Turbo", "Set_Icoolx"),
    "Set_Silent": ("Set_Turbo", "Set_ODQuiet", "Set_Ecoplus", "Set_MDemand"),
    "Set_Turbo": ("Set_Silent", "Set_ODQuiet", "Set_Ecoplus", "Set_MDemand"),
}


def _off(state: ShadowState, fields: Iterable[str]) -> Payload:
    """Zero the given settings, leaving out ones the unit doesn't have."""
    return {
        name: 0
        for name in fields
        if name not in _ENABLE_FIELDS
        or getattr(state, _ENABLE_FIELDS[name])
        or getattr(state, name)
    }


def feature_on(state: ShadowState, name: str, value: int = 1) -> Payload:
    """Switch one feature on, and the ones it excludes off."""
    payload = _off(state, _EXCLUDES.get(name, ()))
    if name == "Set_CFAir":
        payload |= _without_eye_airflow(state)
    payload[name] = value
    return payload


# --- Intelligent Eye -----------------------------------------------------------

EYE_AIRFLOWS = ["off", "direct", "indirect"]
# Set_IntEye combines two settings: 0/1 no airflow, 2/3 direct, 4/5 indirect;
# odd values also save energy when nobody is in the room.


def eye_saving(state: ShadowState) -> bool:
    return bool(state.Set_IntEye % 2)


def eye_airflow(state: ShadowState) -> str | None:
    index = state.Set_IntEye // 2
    return EYE_AIRFLOWS[index] if index < len(EYE_AIRFLOWS) else None


def eye_payload(
    state: ShadowState, *, saving: bool | None = None, airflow: str | None = None
) -> Payload:
    """Change one of the two Intelligent Eye settings and keep the other."""
    if saving is None:
        saving = eye_saving(state)
    if airflow is None:
        airflow = eye_airflow(state) or "off"
    payload: Payload = {}
    if airflow != "off":
        payload = _off(state, ["Set_Swing", "Set_LRLvr", "Set_CFAir"])
    payload["Set_IntEye"] = 2 * EYE_AIRFLOWS.index(airflow) + saving
    return payload


def _without_eye_airflow(state: ShadowState) -> Payload:
    if state.Set_IntEye < 2:
        return {}
    return {"Set_IntEye": state.Set_IntEye % 2}


# --- Swing ---------------------------------------------------------------------

# Fixed positions, seen moving on the FTKH in both directions although it reports
# Ena_UDStep=0 and Ena_LRStep=0, so those flags can't be used to hide them.
# Up/down step 2 is the same spot as step 1, so it isn't offered.
SWING_MODES = {
    "Off": AircondSwing.OFF,
    "Auto": AircondSwing.AUTO,
    "Top": AircondSwing.STEP_1,
    "Upper middle": AircondSwing.STEP_3,
    "Lower middle": AircondSwing.STEP_4,
    "Bottom": AircondSwing.STEP_5,
}
# Left and right as seen when facing the unit.
SWING_HORIZONTAL_MODES = {
    "Off": AircondSwing.OFF,
    "Auto": AircondSwing.AUTO,
    "Left": AircondSwing.STEP_1,
    "Centre left": AircondSwing.STEP_2,
    "Centre": AircondSwing.STEP_3,
    "Centre right": AircondSwing.STEP_4,
    "Right": AircondSwing.STEP_5,
}


def swing_name(modes: dict[str, AircondSwing], value: int) -> str | None:
    """Name of a vane setting, or None for a value we don't know."""
    if modes is SWING_MODES and value == AircondSwing.STEP_2:
        value = AircondSwing.STEP_1
    return next((name for name, swing in modes.items() if swing == value), None)


def swing_payload(swing: AircondSwing) -> Payload:
    return {
        "Set_Swing": 1 if swing == AircondSwing.AUTO else 0,
        "Set_UDLvr": swing.value,
    }


def swing_horizontal_payload(state: ShadowState, swing: AircondSwing) -> Payload:
    return {"Set_LRLvr": swing.value, **_without_eye_airflow(state)}


def is_3d_airflow(state: ShadowState) -> bool:
    return state.Set_UDLvr == state.Set_LRLvr == AircondSwing.AUTO


def airflow_3d_payload(state: ShadowState, on: bool) -> Payload:
    swing = AircondSwing.AUTO if on else AircondSwing.OFF
    return {**swing_payload(swing), **swing_horizontal_payload(state, swing)}


# --- Presets -------------------------------------------------------------------

PRESET_NONE = "none"


@dataclass(frozen=True)
class Preset:
    """A feature offered as a climate preset. Only one can be on at a time."""

    set_field: str
    value: int = 1
    min_enable: int = 1  # lowest Ena_* value that includes it
    also: Payload = field(default_factory=dict)
    modes: tuple[AircondMode, ...] | None = None  # None: any mode


# Outdoor Quiet, Comfort Airflow and Intelligent Eye are left out: they can be
# combined with these, so they only have their own switches.
# In the order the unit's active preset is looked up. Smart Humid's temperatures
# are the app's defaults for each activity level; they can be changed afterwards.
PRESETS: dict[str, Preset] = {
    "boost": Preset("Set_Turbo"),
    "low_watt_1": Preset("Set_MDemand", 1, modes=COOL_DRY),
    "low_watt_2": Preset("Set_MDemand", 2, 2, modes=COOL_DRY),
    "smart_humid_low": Preset("Set_Icoolx", 1, also={"Set_Temp": 26}, modes=COOL),
    "smart_humid_medium": Preset("Set_Icoolx", 2, also={"Set_Temp": 24}, modes=COOL),
    "smart_humid_high": Preset("Set_Icoolx", 3, also={"Set_Temp": 23}, modes=COOL),
    "smart_anti_mould": Preset("Set_MoSupp", modes=COOL),
    "comfort": Preset("Set_Breeze", also={"Set_Silent": 0}),
    "eco": Preset("Set_Ecoplus", also={"Set_Silent": 0}),
    "sleep": Preset("Set_Sleep", also={"Set_Silent": 0}),
}

_PRESET_FIELDS = tuple(
    dict.fromkeys(
        [preset.set_field for preset in PRESETS.values()]
        + ["Set_SmEcomax", "Set_SmSleepplus", "Set_SmPwrfulplus"]
    )
)


def _is_supported(state: ShadowState, preset: Preset) -> bool:
    if preset.set_field == "Set_Sleep":
        # Bar_* flags mark features the unit bars (the GO DAIKIN app hides
        # them): an FTKH reports Bar_Sleep=1 and its app has no Sleep button.
        return bool(state.Ena_Silent and not state.Bar_Sleep)
    return getattr(state, _ENABLE_FIELDS[preset.set_field]) >= preset.min_enable


def preset_modes(state: ShadowState) -> list[str]:
    return [PRESET_NONE] + [
        name for name, preset in PRESETS.items() if _is_supported(state, preset)
    ]


def preset_mode(state: ShadowState) -> str:
    for name in preset_modes(state)[1:]:
        preset = PRESETS[name]
        if getattr(state, preset.set_field) == preset.value:
            return name
    return PRESET_NONE


def preset_payload(state: ShadowState, name: str) -> Payload:
    """Switch to a preset, switching the other presets' features off.

    Features that aren't presets stay as they are, unless the app excludes them.
    """
    sleep = _is_supported(state, PRESETS["sleep"]) or state.Set_Sleep
    payload = _off(state, (f for f in _PRESET_FIELDS if f != "Set_Sleep" or sleep))
    # The unit switches Silent on together with Smart Anti-Mould.
    if state.Set_MoSupp and name != "smart_anti_mould":
        payload |= _off(state, ["Set_Silent"])
    if name == PRESET_NONE:
        return payload
    preset = PRESETS[name]
    payload = feature_on(state, preset.set_field) | payload
    return payload | {preset.set_field: preset.value} | preset.also


def allows_mode(state: ShadowState, name: str) -> bool:
    """Whether the app offers this preset in the unit's current mode."""
    modes = PRESETS[name].modes if name in PRESETS else None
    return modes is None or state.Set_Mode in modes
