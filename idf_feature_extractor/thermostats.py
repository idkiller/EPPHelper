from __future__ import annotations

from typing import Any

from .loads import expand_zonelist
from .utils import get_objects, normalize_name, safe_get


def _setpoint_index(idf: Any) -> dict[str, dict[str, str | None]]:
    index: dict[str, dict[str, str | None]] = {}
    for obj in get_objects(idf, "ThermostatSetpoint:SingleHeating"):
        name = safe_get(obj, "Name", default="")
        index[normalize_name(name)] = {"heating": safe_get(obj, "Setpoint_Temperature_Schedule_Name"), "cooling": None}
    for obj in get_objects(idf, "ThermostatSetpoint:SingleCooling"):
        name = safe_get(obj, "Name", default="")
        index[normalize_name(name)] = {"heating": None, "cooling": safe_get(obj, "Setpoint_Temperature_Schedule_Name")}
    for obj in get_objects(idf, "ThermostatSetpoint:DualSetpoint"):
        name = safe_get(obj, "Name", default="")
        index[normalize_name(name)] = {
            "heating": safe_get(obj, "Heating_Setpoint_Temperature_Schedule_Name"),
            "cooling": safe_get(obj, "Cooling_Setpoint_Temperature_Schedule_Name"),
        }
    return index


def _schedule_avg(schedules_summary: dict[str, Any], schedule_name: str | None) -> float | None:
    if not schedule_name:
        return None
    summaries = schedules_summary.get("summary", schedules_summary)
    for name, data in summaries.items():
        if normalize_name(name) == normalize_name(schedule_name):
            return data.get("rough_avg")
    return None


def extract_thermostat_features(idf: Any, schedules_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    schedules_summary = schedules_summary or {}
    setpoints = _setpoint_index(idf)
    zonelists = expand_zonelist(idf)
    controlled_zones: set[str] = set()
    heating: list[float] = []
    cooling: list[float] = []
    zone_setpoints: dict[str, dict[str, float | None]] = {}

    for control in get_objects(idf, "ZoneControl:Thermostat"):
        zone_ref = safe_get(control, "Zone_or_ZoneList_Name", "Zone_or_Zonelist_Name", "Zone_Name")
        zones = zonelists.get(normalize_name(zone_ref), [str(zone_ref)] if zone_ref else [])
        controlled_zones.update(normalize_name(zone) for zone in zones)
        zone_heat: list[float] = []
        zone_cool: list[float] = []
        for i in range(1, 11):
            object_name = safe_get(control, f"Control_{i}_Name")
            if not object_name:
                continue
            setpoint = setpoints.get(normalize_name(object_name))
            if not setpoint:
                continue
            heat_avg = _schedule_avg(schedules_summary, setpoint.get("heating"))
            cool_avg = _schedule_avg(schedules_summary, setpoint.get("cooling"))
            if heat_avg is not None:
                heating.append(heat_avg)
                zone_heat.append(heat_avg)
            if cool_avg is not None:
                cooling.append(cool_avg)
                zone_cool.append(cool_avg)
        for zone in zones:
            zone_setpoints[normalize_name(zone)] = {
                "heating_setpoint_avg_c": sum(zone_heat) / len(zone_heat) if zone_heat else None,
                "cooling_setpoint_avg_c": sum(zone_cool) / len(zone_cool) if zone_cool else None,
                "zone_setpoint": {
                    "heating_setpoint_avg_c": sum(zone_heat) / len(zone_heat) if zone_heat else None,
                    "cooling_setpoint_avg_c": sum(zone_cool) / len(zone_cool) if zone_cool else None,
                },
            }

    return {
        "thermostats": {
            "controlled_zone_count": len(controlled_zones),
            "cooling_setpoint_avg_c": sum(cooling) / len(cooling) if cooling else None,
            "heating_setpoint_avg_c": sum(heating) / len(heating) if heating else None,
        },
        "zone_thermostats": zone_setpoints,
    }
