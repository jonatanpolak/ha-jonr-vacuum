"""Complete MIoT v4 specification, enums, and state decoder for Jonr P20 Pro (xtl.vacuum.xm2216)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum
import json
from typing import Any


class JonrAction(Enum):
    """MIoT v4 actions for xtl.vacuum.xm2216 as (siid, aiid, in_piids)."""

    START_SWEEP = (2, 1, ())
    STOP_SWEEPING = (2, 2, ())
    PAUSE_SWEEPING = (2, 7, ())
    START_CHARGE = (16, 1, ())

    START_CLEAN = (17, 1, (8, 34))
    PAUSE_CONTINUE_WORK = (17, 2, (55,))
    STOP_CLEAN = (17, 3, ())
    SEEK_ROBOT = (17, 4, ())
    SET_VIRTUAL_WALLS = (17, 5, (56,))
    DEL_MAP = (17, 8, (58,))
    SWITCH_MAP = (17, 9, (58,))
    FAST_BUILDING = (17, 10, ())
    GET_MAP_DATA = (17, 12, ())
    GET_MAP_INFOS = (17, 13, ())
    SET_SCHEDULE_TIMER = (17, 16, (16,))
    RESET_CONSUMABLE = (17, 20, (33,))
    SET_DISTURB_SWITCH = (17, 24, (1,))
    SET_BREAK_SWITCH = (17, 25, (2,))
    SET_FAN_MODE = (17, 26, (13,))
    SET_WATER_MODE = (17, 27, (12,))
    SET_CLEAN_COUNT = (17, 28, (14,))
    SET_SAVE_MAP_SWITCH = (17, 29, (39,))
    SET_DISTURB_TIME = (17, 30, (18,))
    SET_VOLUME = (17, 31, (15,))
    SET_DUST_COLLECTION = (17, 32, (20,))
    SET_CARPET_PREFER = (17, 33, (11,))
    SET_CARPET_BOOST = (17, 34, (7,))
    SET_MOP_AUGMENT = (17, 35, (43,))
    SET_CHILD_LOCK = (17, 36, (6,))
    SET_ERP_SWITCH = (17, 38, (42,))
    SET_AUTO_SOLUTION = (17, 39, (44,))
    SET_WASH_MOP = (17, 40, (5,))
    SET_DRY_MOP = (17, 41, (4,))
    SET_COLLECT_DUST = (17, 42, (3,))
    SET_DRYING_TIME = (17, 43, (22,))
    SET_MOP_WASH_FREQ = (17, 44, (23,))
    SET_MOP_WASH_TEMP = (17, 45, (45,))
    SET_CLEAN_MODE = (17, 46, (10,))
    SET_MULTIFLOOR_SWITCH = (17, 47, (47,))
    SET_DRYING_SWITCH = (17, 48, (21,))
    MANUAL_CONTROL = (17, 49, (62,))
    SET_FINE_DRAG = (17, 50, (65,))
    EXIT_CONTROL_SWITCH = (17, 52, (68,))
    SET_CARPET_CLEAN_TWICE = (17, 55, (74,))
    SET_CARPET_CLEAN_FIRST = (17, 56, (75,))

    @property
    def siid(self) -> int:
        return self.value[0]

    @property
    def aiid(self) -> int:
        return self.value[1]

    @property
    def in_piids(self) -> tuple[int, ...]:
        return self.value[2]

    def build_params(self, values: list[Any]) -> list[tuple[int, Any]]:
        """Pair values with action input piids."""
        return list(zip(self.in_piids, values, strict=True))


class VacuumStatus(IntEnum):
    IDLE = 1
    BUSY = 2
    DELAY = 3
    MOPPING = 4
    SWEEPING_AND_MOPPING = 5
    PAUSED = 6
    SWEEPING = 7
    ERROR = 8
    CHARGING = 9
    GO_CHARGING = 10
    BREAK_CHARGING = 11
    GO_WASH = 12
    CHARGED = 13
    BUILDING_MAP = 14
    UPDATING = 15
    SLEEPING = 16
    RELOCATION = 17
    STATION_WORKING = 18
    MAPPING_PAUSE = 19
    GO_CHARGE_BREAK = 20
    WASH_BREAK = 21
    LINKING_DEVICE = 22
    GO_DUST = 23


VACUUM_STATUS_KEYS: dict[int, str] = {
    1: "idle",
    2: "busy",
    3: "delay",
    4: "mopping",
    5: "sweeping_and_mopping",
    6: "paused",
    7: "sweeping",
    8: "error",
    9: "charging",
    10: "go_charging",
    11: "break_charging",
    12: "go_wash",
    13: "charged",
    14: "building_map",
    15: "updating",
    16: "sleeping",
    17: "relocation",
    18: "station_working",
    19: "mapping_pause",
    20: "go_charge_break",
    21: "wash_break",
    22: "linking_device",
    23: "go_dust",
}

CLEAN_TYPE_STATUS_KEYS: dict[int, str] = {
    0: "none",
    1: "idle",
    2: "full_clean",
    3: "full_pause",
    4: "full_resume",
    5: "qmap",
    6: "qmap_pause",
    7: "qmap_resume",
    8: "area_clean",
    9: "area_pause",
    10: "area_resume",
    11: "zone_clean",
    12: "zone_pause",
    13: "zone_resume",
    14: "carpet_clean",
    15: "carpet_pause",
    16: "carpet_resume",
    17: "spot_clean",
    18: "spot_pause",
}

RETURN_STATUS_KEYS: dict[int, str] = {
    0: "none",
    1: "idle",
    2: "run",
    3: "pause",
    4: "resume",
}

CISTERN_STATUS_KEYS: dict[int, str] = {
    0: "normal",
    1: "uninstalled",
    2: "unusable",
    3: "fluid_low",
}

CLEAN_MODE_FROM_CODE: dict[int, str] = {
    0: "both_work",
    1: "only_sweep",
    2: "only_mop",
    3: "sweep_first",
    4: "custom",
}
CLEAN_MODE_TO_CODE: dict[str, int] = {v: k for k, v in CLEAN_MODE_FROM_CODE.items()}

FAN_MODE_FROM_CODE: dict[int, str] = {
    0: "quiet",
    1: "standard",
    2: "strong",
    3: "turbo",
}
FAN_MODE_TO_CODE: dict[str, int] = {v: k for k, v in FAN_MODE_FROM_CODE.items()}

WATER_MODE_FROM_CODE: dict[int, str] = {
    0: "low",
    1: "medium",
    2: "high",
}
WATER_MODE_TO_CODE: dict[str, int] = {v: k for k, v in WATER_MODE_FROM_CODE.items()}

FINE_DRAG_FROM_CODE: dict[int, str] = {
    0: "fast",
    1: "daily",
    2: "fine",
}
FINE_DRAG_TO_CODE: dict[str, int] = {v: k for k, v in FINE_DRAG_FROM_CODE.items()}

CARPET_PREFER_FROM_CODE: dict[int, str] = {
    0: "adaptive",
    1: "evade",
    2: "only",
    3: "ignore",
}
CARPET_PREFER_TO_CODE: dict[str, int] = {v: k for k, v in CARPET_PREFER_FROM_CODE.items()}

DUST_FREQ_FROM_CODE: dict[int, str] = {
    0: "off",
    1: "every_time",
    2: "low",
    3: "medium",
    4: "high",
}
DUST_FREQ_TO_CODE: dict[str, int] = {v: k for k, v in DUST_FREQ_FROM_CODE.items()}

DRYING_TIME_FROM_CODE: dict[int, str] = {
    120: "2h",
    180: "3h",
    240: "4h",
}
DRYING_TIME_TO_CODE: dict[str, int] = {v: k for k, v in DRYING_TIME_FROM_CODE.items()}

MOP_WASH_FREQ_FROM_CODE: dict[int, str] = {
    5: "5m",
    10: "10m",
    15: "15m",
}
MOP_WASH_FREQ_TO_CODE: dict[str, int] = {v: k for k, v in MOP_WASH_FREQ_FROM_CODE.items()}

MOP_WASH_TEMP_FROM_CODE: dict[int, str] = {
    0: "normal",
    1: "low",
    2: "high",
}
MOP_WASH_TEMP_TO_CODE: dict[str, int] = {v: k for k, v in MOP_WASH_TEMP_FROM_CODE.items()}

ROBOT_SET_STATUS: dict[str, int] = {
    "idle": 1,
    "qmap": 2,
    "full": 3,
    "room": 4,
    "zone": 5,
    "spot": 6,
    "clean_pause": 7,
    "clean_resume": 8,
    "return_dock": 9,
    "idle_to_return": 10,
    "pause_to_return": 11,
    "return_pause": 12,
    "return_resume": 13,
    "return_idle": 14,
}

MANUAL_DIRECTIONS: dict[str, int] = {
    "stop": 0,
    "up": 1,
    "forward": 1,
    "left": 2,
    "right": 3,
    "down": 4,
    "backward": 4,
}

CONSUMABLE_TYPES: tuple[str, ...] = (
    "sideBrush",
    "rollBrush",
    "filter",
    "mop",
    "engineSensor",
    "dustbag",
    "mopCleaningTrough",
)

ERROR_MESSAGES_EN: dict[int, str] = {
    0: "No error",
    4001: "Dust box not installed",
    4003: "Roller brush entangled",
    4004: "Side brush entangled",
    4005: "Drive wheel blocked",
    4006: "Drop sensor accumulated dust",
    4007: "Laser sensor obstructed",
    4008: "Laser sensor radar blocked",
    4009: "Drive wheel slipping",
    4011: "Laser sensor cover jammed",
    4012: "Robot stuck",
    4013: "Collision sensor jammed",
    4014: "Robot suspended",
    4016: "Robot tilted",
    4017: "Unable to start in restricted zone",
    4018: "Unable to start on carpet",
    4020: "Mop pad holder entangled",
    4021: "Mop pad holder not installed",
    4501: "Dust bag not installed",
    4502: "Insufficient water or clean water tank not installed",
    4503: "Dirty water full or dirty water tank not installed",
    4506: "Mop cleaning slot full or not installed",
    4507: "Mop cleaning slot full or not installed",
    4901: "Unable to auto refill water",
    4902: "Unable to auto drain water",
    4903: "Insufficient cleaning solution",
}

MESSAGE_DESCRIPTIONS_EN: dict[int, str] = {
    0: "No message",
    1001: "Charging complete, resuming cleaning at the breakpoint",
    1002: "Low battery, returning to charge",
    1003: "Firmware upgrade failed",
    1004: "Firmware upgrade successful",
    1005: "New firmware version available",
    1006: "Battery low, shutting down soon",
    1007: "Main unit about to shut down, return it to the station",
    1008: "Cleaning completed, returning to the station",
    1009: "Clean the dirty water tank to avoid odor",
    1010: "Scheduled cleaning started",
    1011: "Task conflict, scheduled cleaning cannot be executed",
    1012: "Scheduled cleaning skipped (Do Not Disturb period)",
    1013: "Low battery, scheduled cleaning cannot be executed",
    1014: "Selected area not found, cleaning ended",
    1015: "Lost, please return the robot to the station",
    2001: "Maintenance reminder: side brush",
    2002: "Maintenance reminder: roller brush",
    2003: "Maintenance reminder: dust box filter",
    2004: "Maintenance reminder: mop pads",
    2005: "Maintenance reminder: dust bag",
    2006: "Maintenance reminder: mop cleaning slot",
    2007: "Maintenance reminder: dirty water tank filter",
    2008: "Maintenance reminder: main unit sensor",
}

FAST_POLLING_PROPERTIES: tuple[tuple[int, int], ...] = (
    (2, 2),
    (16, 1),
    (17, 9),
    (17, 10),
    (17, 12),
    (17, 13),
    (17, 14),
    (17, 26),
    (17, 27),
    (17, 34),
    (17, 35),
    (17, 36),
    (17, 48),
    (17, 49),
    (17, 79),
)

ALL_READABLE_PROPERTIES: tuple[tuple[int, int], ...] = (
    (2, 2),
    (16, 1),
    (17, 1),
    (17, 2),
    (17, 6),
    (17, 7),
    (17, 9),
    (17, 10),
    (17, 11),
    (17, 12),
    (17, 13),
    (17, 14),
    (17, 15),
    (17, 19),
    (17, 20),
    (17, 21),
    (17, 22),
    (17, 23),
    (17, 26),
    (17, 27),
    (17, 29),
    (17, 30),
    (17, 31),
    (17, 32),
    (17, 34),
    (17, 35),
    (17, 36),
    (17, 39),
    (17, 42),
    (17, 43),
    (17, 44),
    (17, 45),
    (17, 47),
    (17, 48),
    (17, 49),
    (17, 50),
    (17, 51),
    (17, 52),
    (17, 53),
    (17, 54),
    (17, 65),
    (17, 74),
    (17, 75),
    (17, 79),
)


def decode_bool(raw: Any) -> bool | None:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return int(raw) != 0
    if isinstance(raw, str):
        low = raw.strip().lower()
        if low in {"1", "true", "yes", "on"}:
            return True
        if low in {"0", "false", "no", "off"}:
            return False
    return None


def decode_int(raw: Any) -> int | None:
    if isinstance(raw, bool):
        return int(raw)
    if isinstance(raw, (int, float)):
        return int(raw)
    if isinstance(raw, str):
        try:
            return int(raw.strip())
        except ValueError:
            return None
    return None


def decode_str(raw: Any) -> str | None:
    if isinstance(raw, str):
        return raw
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return str(raw)
    return None


def expand_zone_coordinates(coords: list[int]) -> list[int]:
    """Expand 4-int [x1, y1, x2, y2] rectangle into 8-int polygon expected by Jonr."""
    if len(coords) == 4:
        x1, y1, x2, y2 = coords
        min_x, max_x = min(x1, x2), max(x1, x2)
        min_y, max_y = min(y1, y2), max(y1, y2)
        return [min_x, min_y, max_x, min_y, max_x, max_y, min_x, max_y]
    if len(coords) == 8:
        return list(coords)
    raise ValueError("Zone coordinates must have 4 or 8 integers")


def parse_rooms_map(raw: str) -> dict[int, str]:
    """Parse '3=Living Room, 4=Kitchen' or newline-separated mappings."""
    rooms: dict[int, str] = {}
    if not raw:
        return rooms
    for chunk in raw.replace("\n", ",").split(","):
        item = chunk.strip()
        if not item or "=" not in item:
            continue
        k_str, v_str = item.split("=", 1)
        try:
            rid = int(k_str.strip())
        except ValueError:
            continue
        name = v_str.strip()
        if name:
            rooms[rid] = name
    return rooms


def error_description(code: int, *, is_station: bool = False) -> str:
    """Return human-readable error message for code."""
    if code == 0:
        return "No station error" if is_station else "No error"
    return ERROR_MESSAGES_EN.get(
        code, f"Unknown {'station ' if is_station else ''}error ({code})"
    )


def message_description(code: int) -> tuple[str, str]:
    """Return (text, category) where category is 'none'|'info'|'warning'|'maintenance'."""
    text = MESSAGE_DESCRIPTIONS_EN.get(code, f"Unknown message ({code})")
    if code == 0:
        return text, "none"
    if code == 1009 or 2001 <= code <= 2008:
        return text, "maintenance"
    if code in {1002, 1003, 1006, 1007, 1011, 1013, 1014, 1015}:
        return text, "warning"
    return text, "info"


@dataclass(slots=True)
class JonrState:
    """Consolidated state snapshot for Jonr P20 Pro."""

    model: str = "xtl.vacuum.xm2216"
    fw_ver: str = ""
    hw_ver: str = ""
    mac: str = ""
    rssi: int | None = None

    status_code: int = VacuumStatus.IDLE
    battery_level: int = 0
    clean_type_code: int = 1
    return_status_code: int = 1
    robot_status_raw: str = ""

    clean_mode: str = "both_work"
    fan_mode: str = "standard"
    water_mode: str = "medium"
    clean_count: int = 1
    fine_drag: str = "daily"
    clean_values_raw: str = "[]"

    clean_time_seconds: int = 0
    clean_area_sqm: int = 0
    clean_area_total_sqm: int = 0
    clean_count_total: int = 0
    clean_time_total_seconds: int = 0

    robot_error_code: int = 0
    station_error_code: int = 0
    message_code: int = 0

    dust_collection_freq: str = "every_time"
    drying_switch: bool = False
    drying_time: str = "2h"
    mop_wash_freq: str = "10m"
    mop_wash_temp: str = "normal"
    mop_augment_switch: bool = False
    auto_solution_switch: bool = False
    auto_water_change: bool = False

    clean_water_cistern: str = "normal"
    drain_cistern: str = "normal"
    dust_bag: str = "normal"
    mop_clean_tank: str = "normal"

    disturb_switch: bool = False
    disturb_config: dict[str, int] = field(
        default_factory=lambda: {
            "startHour": 22,
            "startMin": 0,
            "endHour": 8,
            "endMin": 0,
            "notDust": 0,
            "notDry": 0,
        }
    )
    break_clean_switch: bool = True
    child_lock: bool = False
    erp_switch: bool = False
    volume: int = 80

    carpet_boost_switch: bool = True
    carpet_prefer: str = "adaptive"
    carpet_clean_twice: bool = False
    carpet_clean_first: bool = False

    save_map_switch: bool = True
    multifloor_switch: bool = False

    consumables_remaining: dict[str, int] = field(default_factory=dict)
    raw_properties: dict[str, Any] = field(default_factory=dict)

    @property
    def status_key(self) -> str:
        return VACUUM_STATUS_KEYS.get(self.status_code, "idle")

    @property
    def clean_type_key(self) -> str:
        return CLEAN_TYPE_STATUS_KEYS.get(self.clean_type_code, "idle")

    @property
    def return_status_key(self) -> str:
        return RETURN_STATUS_KEYS.get(self.return_status_code, "idle")

    @property
    def has_problem(self) -> bool:
        return (
            self.robot_error_code != 0
            or self.station_error_code != 0
            or self.status_code == VacuumStatus.ERROR
            or self.clean_water_cistern != "normal"
            or self.drain_cistern != "normal"
            or self.dust_bag != "normal"
            or self.mop_clean_tank != "normal"
        )

    @property
    def needs_maintenance(self) -> bool:
        _, category = message_description(self.message_code)
        return category == "maintenance"

    @property
    def active_clean_ids(self) -> list[int]:
        try:
            parsed = json.loads(self.clean_values_raw)
        except json.JSONDecodeError:
            return []
        if not isinstance(parsed, list):
            return []
        out: list[int] = []
        for item in parsed:
            if (val := decode_int(item)) is not None:
                out.append(val)
        return out

    def apply_miio_info(self, info: dict[str, Any]) -> None:
        if m := decode_str(info.get("model")):
            self.model = m
        if fw := decode_str(info.get("fw_ver")):
            self.fw_ver = fw
        if hw := decode_str(info.get("hw_ver")):
            self.hw_ver = hw
        if mac := decode_str(info.get("mac")):
            self.mac = mac
        ap = info.get("ap")
        if isinstance(ap, dict) and (rssi := decode_int(ap.get("rssi"))) is not None:
            self.rssi = rssi

    def apply_properties(self, props: dict[tuple[int, int], Any]) -> None:
        """Apply raw (siid, piid) -> value dict onto JonrState."""
        for (siid, piid), val in props.items():
            self.raw_properties[f"{siid}.{piid}"] = val

        if (v := decode_int(props.get((2, 2)))) is not None:
            self.status_code = v
        if (v := decode_int(props.get((16, 1)))) is not None:
            self.battery_level = max(0, min(100, v))
        if (v := decode_bool(props.get((17, 1)))) is not None:
            self.disturb_switch = v
        if (v := decode_bool(props.get((17, 2)))) is not None:
            self.break_clean_switch = v
        if (v := decode_bool(props.get((17, 6)))) is not None:
            self.child_lock = v
        if (v := decode_bool(props.get((17, 7)))) is not None:
            self.carpet_boost_switch = v
        if (v := decode_int(props.get((17, 9)))) is not None:
            self.clean_type_code = v
        if (v := decode_int(props.get((17, 10)))) is not None:
            self.clean_mode = CLEAN_MODE_FROM_CODE.get(v, self.clean_mode)
        if (v := decode_int(props.get((17, 11)))) is not None:
            self.carpet_prefer = CARPET_PREFER_FROM_CODE.get(v, self.carpet_prefer)
        if (v := decode_int(props.get((17, 12)))) is not None:
            self.water_mode = WATER_MODE_FROM_CODE.get(v, self.water_mode)
        if (v := decode_int(props.get((17, 13)))) is not None:
            self.fan_mode = FAN_MODE_FROM_CODE.get(v, self.fan_mode)
        if (v := decode_int(props.get((17, 14)))) is not None:
            self.clean_count = max(1, min(2, v))
        if (v := decode_int(props.get((17, 15)))) is not None:
            self.volume = max(0, min(100, v))
        if (s := decode_str(props.get((17, 19)))) is not None:
            try:
                parsed = json.loads(s)
                if isinstance(parsed, dict):
                    self.disturb_config = {
                        k: int(parsed.get(k, self.disturb_config.get(k, 0)))
                        for k in ("startHour", "startMin", "endHour", "endMin", "notDust", "notDry")
                    }
            except (json.JSONDecodeError, ValueError, TypeError):
                pass
        if (v := decode_int(props.get((17, 20)))) is not None:
            self.dust_collection_freq = DUST_FREQ_FROM_CODE.get(v, self.dust_collection_freq)
        if (v := decode_bool(props.get((17, 21)))) is not None:
            self.drying_switch = v
        if (v := decode_int(props.get((17, 22)))) is not None:
            self.drying_time = DRYING_TIME_FROM_CODE.get(v, self.drying_time)
        if (v := decode_int(props.get((17, 23)))) is not None:
            self.mop_wash_freq = MOP_WASH_FREQ_FROM_CODE.get(v, self.mop_wash_freq)
        if (v := decode_int(props.get((17, 26)))) is not None:
            self.clean_time_seconds = max(0, v)
        if (v := decode_int(props.get((17, 27)))) is not None:
            self.clean_area_sqm = max(0, v)
        if (v := decode_int(props.get((17, 29)))) is not None:
            self.clean_area_total_sqm = max(0, v)
        if (v := decode_int(props.get((17, 30)))) is not None:
            self.clean_count_total = max(0, v)
        if (v := decode_int(props.get((17, 31)))) is not None:
            self.clean_time_total_seconds = max(0, v)
        if (s := decode_str(props.get((17, 32)))) is not None:
            try:
                items = json.loads(s)
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict) and (ctype := decode_str(item.get("type"))):
                            used = decode_int(item.get("used")) or 0
                            self.consumables_remaining[ctype] = max(0, min(100, 100 - used))
            except json.JSONDecodeError:
                pass
        if (s := decode_str(props.get((17, 34)))) is not None:
            self.clean_values_raw = s
        if (v := decode_int(props.get((17, 35)))) is not None:
            self.robot_error_code = v
        if (v := decode_int(props.get((17, 36)))) is not None:
            self.message_code = v
        if (v := decode_bool(props.get((17, 39)))) is not None:
            self.save_map_switch = v
        if (v := decode_bool(props.get((17, 42)))) is not None:
            self.erp_switch = v
        if (v := decode_bool(props.get((17, 43)))) is not None:
            self.mop_augment_switch = v
        if (v := decode_bool(props.get((17, 44)))) is not None:
            self.auto_solution_switch = v
        if (v := decode_int(props.get((17, 45)))) is not None:
            self.mop_wash_temp = MOP_WASH_TEMP_FROM_CODE.get(v, self.mop_wash_temp)
        if (v := decode_bool(props.get((17, 47)))) is not None:
            self.multifloor_switch = v
        if (v := decode_int(props.get((17, 48)))) is not None:
            self.return_status_code = v
        if (s := decode_str(props.get((17, 49)))) is not None:
            self.robot_status_raw = s
        if (v := decode_bool(props.get((17, 50)))) is not None:
            self.auto_water_change = v
        if (v := decode_int(props.get((17, 51)))) is not None:
            self.clean_water_cistern = CISTERN_STATUS_KEYS.get(v, self.clean_water_cistern)
        if (v := decode_int(props.get((17, 52)))) is not None:
            self.drain_cistern = CISTERN_STATUS_KEYS.get(v, self.drain_cistern)
        if (v := decode_int(props.get((17, 53)))) is not None:
            self.dust_bag = CISTERN_STATUS_KEYS.get(v, self.dust_bag)
        if (v := decode_int(props.get((17, 54)))) is not None:
            self.mop_clean_tank = CISTERN_STATUS_KEYS.get(v, self.mop_clean_tank)
        if (v := decode_int(props.get((17, 65)))) is not None:
            self.fine_drag = FINE_DRAG_FROM_CODE.get(v, self.fine_drag)
        if (v := decode_bool(props.get((17, 74)))) is not None:
            self.carpet_clean_twice = v
        if (v := decode_bool(props.get((17, 75)))) is not None:
            self.carpet_clean_first = v
        if (v := decode_int(props.get((17, 79)))) is not None:
            self.station_error_code = v
