from __future__ import annotations

from typing import Any

from .envelope import extract_envelope_features
from .geometry import extract_geometry_features
from .hvac import classify_hvac
from .loads import extract_load_features
from .schedules import extract_schedule_summary
from .thermostats import extract_thermostat_features
from .utils import get_objects, safe_float, safe_get
from .utils import normalize_name


def _first(idf: Any, object_type: str) -> Any | None:
    objects = get_objects(idf, object_type)
    return objects[0] if objects else None


def extract_building_summary(idf: Any) -> dict[str, Any]:
    warnings: list[str] = []
    version_obj = _first(idf, "Version")
    building_obj = _first(idf, "Building")

    geometry_result = extract_geometry_features(idf)
    schedule_result = extract_schedule_summary(idf)
    envelope_result = extract_envelope_features(idf)
    loads_result = extract_load_features(idf, geometry_result.get("_zone_floor_areas"))
    thermostat_result = extract_thermostat_features(idf, schedule_result["schedules"])
    hvac_result = classify_hvac(idf)
    infiltration = _extract_infiltration(idf, geometry_result.get("_zone_floor_areas", {}))
    operation = _extract_operation_features(schedule_result["schedules"])
    envelope_thermal = _extract_envelope_thermal(envelope_result["envelope"], geometry_result)
    building_type = _guess_building_type(
        safe_get(building_obj, "Name", default=None) if building_obj else None,
        [zone["name"] for zone in geometry_result["zones"]],
    )

    for result in [schedule_result, loads_result]:
        warnings.extend(result.get("warnings", []))
    warnings.append("HVAC classification is approximate and based on object presence, not loop graph analysis.")
    warnings.append("Climate features are null because no EPW/weather input is provided.")

    summary = {
        "version": str(safe_get(version_obj, "Version_Identifier", default="unknown")) if version_obj else "unknown",
        "building": {
            "name": safe_get(building_obj, "Name", default=None) if building_obj else None,
            "north_axis": safe_float(safe_get(building_obj, "North_Axis"), default=0.0) if building_obj else None,
            "terrain": safe_get(building_obj, "Terrain", default=None) if building_obj else None,
        },
        "geometry": {**geometry_result["geometry"], "building_type_guess": building_type},
        "zones": _merge_zone_features(
            geometry_result["zones"],
            loads_result.get("zone_loads", {}),
            thermostat_result.get("zone_thermostats", {}),
            operation.get("zone_operation", {}),
        ),
        "envelope": {**envelope_result["envelope"], "thermal": {**envelope_thermal, **infiltration["global"]}},
        "loads": loads_result["loads"],
        "schedules": schedule_result["schedules"],
        "thermostats": {**thermostat_result["thermostats"], **operation["global"]},
        "hvac": hvac_result["hvac"],
        "climate": _empty_climate(),
        "derived": _derive_global_features(
            geometry_result["geometry"],
            envelope_thermal,
            loads_result["loads"],
            {**thermostat_result["thermostats"], **operation["global"]},
            hvac_result["hvac"],
        ),
        "llm_features": {},
        "confidence": {
            "geometry": "high" if geometry_result["geometry"]["zone_count"] else "low",
            "envelope_u_value": _envelope_confidence(envelope_result["envelope"]),
            "schedule": "low",
            "hvac": hvac_result["confidence"]["hvac"],
            "thermostat": "medium" if thermostat_result["thermostats"]["controlled_zone_count"] else "low",
        },
        "warnings": sorted(set(warnings)),
    }
    _attach_zone_infiltration(summary["zones"], infiltration["zones"])
    summary["llm_features"] = _build_llm_features(summary)
    return summary


def _envelope_confidence(envelope: dict[str, Any]) -> str:
    confidences = [item.get("confidence") for item in envelope.get("constructions", [])]
    if not confidences:
        return "low"
    if "low" in confidences:
        return "low"
    if "medium" in confidences:
        return "medium"
    return "high"


def filter_summary_for_zone(summary: dict[str, Any], zone_name: str) -> dict[str, Any]:
    target = normalize_name(zone_name)
    zones = [zone for zone in summary.get("zones", []) if normalize_name(zone.get("name")) == target]
    if not zones:
        raise ValueError(f"Zone not found: {zone_name}")
    filtered = dict(summary)
    filtered["zones"] = zones
    return filtered


def list_zone_names(summary: dict[str, Any]) -> list[str]:
    return [str(zone.get("name")) for zone in summary.get("zones", []) if zone.get("name")]


def build_llm_summary(summary: dict[str, Any]) -> dict[str, Any]:
    features = _compact_value(summary.get("llm_features", {}), drop_none=True)
    return {
        "building": _compact_value(
            {
                "name": summary.get("building", {}).get("name"),
                "type": features.get("building_type_guess"),
                "floor_area_m2": features.get("total_floor_area_m2"),
                "conditioned_area_m2": features.get("conditioned_floor_area_m2"),
                "zone_count": features.get("zone_count"),
                "floor_count": features.get("floor_count_estimated"),
            },
            drop_none=True,
        ),
        "features": features,
        "zones_summary": build_zones_summary(summary),
        "warnings": _short_warnings(summary),
    }


def build_compact_summary(summary: dict[str, Any]) -> dict[str, Any]:
    features = summary.get("llm_features", {})
    zones = [_compact_zone(zone) for zone in summary.get("zones", [])]
    return _compact_value(
        {
            "version": summary.get("version"),
            "building": {
                "name": summary.get("building", {}).get("name"),
                "type": features.get("building_type_guess"),
                "terrain": summary.get("building", {}).get("terrain"),
            },
            "features": features,
            "zones_summary": build_zones_summary(summary),
            "zones": zones,
            "confidence": summary.get("confidence"),
            "warnings": _short_warnings(summary),
        },
        drop_none=True,
    )


def build_zones_summary(summary: dict[str, Any]) -> dict[str, Any]:
    zones = summary.get("zones", [])

    def values(key: str) -> list[float]:
        return [zone[key] for zone in zones if isinstance(zone.get(key), (int, float))]

    def avg(items: list[float]) -> float | None:
        return sum(items) / len(items) if items else None

    def max_zone(key: str) -> str | None:
        candidates = [zone for zone in zones if isinstance(zone.get(key), (int, float))]
        if not candidates:
            return None
        return max(candidates, key=lambda zone: zone[key]).get("name")

    perimeter_count = sum(1 for zone in zones if zone.get("perimeter_or_interior") == "perimeter")
    interior_count = sum(1 for zone in zones if zone.get("perimeter_or_interior") == "interior")
    conditioned_count = sum(1 for zone in zones if zone.get("conditioned_or_not") is True)
    floors = sorted({zone.get("zone_floor_index") for zone in zones if zone.get("zone_floor_index") is not None})
    return _compact_value(
        {
            "count": len(zones),
            "perimeter_count": perimeter_count,
            "interior_count": interior_count,
            "conditioned_count": conditioned_count or None,
            "floor_indices": floors,
            "avg_zone_area_m2": avg(values("zone_floor_area")),
            "max_zone_area_m2": max(values("zone_floor_area")) if values("zone_floor_area") else None,
            "avg_zone_wwr": avg(values("zone_wwr")),
            "avg_zone_internal_gain_w_m2": avg(values("zone_internal_gain_density")),
            "max_internal_gain_zone": max_zone("zone_internal_gain_density"),
            "max_wwr_zone": max_zone("zone_wwr"),
            "high_solar_risk_zone_count": sum(1 for zone in zones if zone.get("zone_peak_solar_exposure") == "high"),
        },
        drop_none=True,
    )


def _merge_zone_features(
    zones: list[dict[str, Any]],
    zone_loads: dict[str, dict[str, Any]],
    zone_thermostats: dict[str, dict[str, Any]],
    zone_operation: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    merged = []
    for zone in zones:
        key = normalize_name(zone.get("name"))
        item = dict(zone)
        item.update(zone_loads.get(key, {}))
        item.update(zone_thermostats.get(key, {}))
        item.update(zone_operation.get(key, {}))
        item.setdefault("zone_operation_hours", item.get("operation_hours_per_day"))
        item.setdefault("zone_internal_gain_density", item.get("internal_gain_density_w_m2"))
        merged.append(item)
    return merged


def _compact_zone(zone: dict[str, Any]) -> dict[str, Any]:
    setpoint = zone.get("zone_setpoint") if isinstance(zone.get("zone_setpoint"), dict) else {}
    return _compact_value(
        {
            "name": zone.get("name"),
            "area_m2": zone.get("zone_floor_area") or zone.get("floor_area_m2"),
            "floor": zone.get("zone_floor_index") or zone.get("estimated_floor_index"),
            "type": zone.get("perimeter_or_interior"),
            "orientation": zone.get("zone_orientation"),
            "wwr": zone.get("zone_wwr"),
            "gain_w_m2": zone.get("zone_internal_gain_density"),
            "cooling_sp_c": setpoint.get("cooling_setpoint_avg_c") or zone.get("cooling_setpoint_avg_c"),
            "heating_sp_c": setpoint.get("heating_setpoint_avg_c") or zone.get("heating_setpoint_avg_c"),
            "hours_day": zone.get("zone_operation_hours"),
            "conditioned": zone.get("conditioned_or_not"),
            "solar_risk": zone.get("zone_peak_solar_exposure"),
        },
        drop_none=True,
    )


def _short_warnings(summary: dict[str, Any], limit: int = 5) -> list[str]:
    return list(summary.get("warnings", []))[:limit]


def _compact_value(value: Any, drop_none: bool = False) -> Any:
    if isinstance(value, float):
        return round(value, 3)
    if isinstance(value, list):
        return [_compact_value(item, drop_none=drop_none) for item in value]
    if isinstance(value, dict):
        compact = {}
        for key, item in value.items():
            if drop_none and item is None:
                continue
            if drop_none and item == []:
                continue
            compact[key] = _compact_value(item, drop_none=drop_none)
        return compact
    return value


def _build_llm_features(summary: dict[str, Any]) -> dict[str, Any]:
    geometry = summary["geometry"]
    envelope = summary["envelope"].get("thermal", {})
    loads = summary["loads"]
    thermostats = summary["thermostats"]
    hvac = summary["hvac"]
    climate = summary["climate"]
    derived = summary["derived"]
    return {
        "total_floor_area_m2": geometry.get("total_floor_area_m2"),
        "conditioned_floor_area_m2": geometry.get("conditioned_floor_area_m2"),
        "floor_count_estimated": geometry.get("floor_count_estimated"),
        "zone_count": geometry.get("zone_count"),
        "building_type_guess": geometry.get("building_type_guess"),
        "wall_area_m2": geometry.get("wall_area_m2"),
        "roof_area_m2": geometry.get("roof_area_m2"),
        "window_area_m2": geometry.get("window_area_m2"),
        "wwr": geometry.get("wwr"),
        "north_wwr": geometry.get("north_wwr"),
        "east_wwr": geometry.get("east_wwr"),
        "south_wwr": geometry.get("south_wwr"),
        "west_wwr": geometry.get("west_wwr"),
        "avg_wall_u_value": envelope.get("avg_wall_u_value"),
        "avg_roof_u_value": envelope.get("avg_roof_u_value"),
        "avg_floor_u_value": envelope.get("avg_floor_u_value"),
        "window_u_value_avg": envelope.get("window_u_value_avg"),
        "window_shgc_avg": envelope.get("window_shgc_avg"),
        "infiltration_estimate": envelope.get("infiltration_estimate"),
        "exterior_wall_area_m2": geometry.get("exterior_wall_area_m2"),
        "lighting_w_per_m2": loads.get("lights", {}).get("lighting_w_per_m2"),
        "equipment_w_per_m2": loads.get("equipment", {}).get("equipment_w_per_m2"),
        "people_per_m2": loads.get("people", {}).get("people_per_m2"),
        "total_people": loads.get("people", {}).get("total_people"),
        "internal_gain_density_w_m2": loads.get("internal_gain_density_w_m2"),
        "cooling_setpoint_avg_c": thermostats.get("cooling_setpoint_avg_c"),
        "heating_setpoint_avg_c": thermostats.get("heating_setpoint_avg_c"),
        "operation_hours_per_day": thermostats.get("operation_hours_per_day"),
        "weekend_operation": thermostats.get("weekend_operation"),
        "occupancy_schedule_avg": thermostats.get("occupancy_schedule_avg"),
        "hvac_type": hvac.get("hvac_type"),
        "has_air_loop": hvac.get("has_air_loop"),
        "has_plant_loop": hvac.get("has_plant_loop"),
        "has_vrf": hvac.get("has_vrf"),
        "has_chiller": hvac.get("has_chiller"),
        "has_boiler": hvac.get("has_boiler"),
        "has_dx_cooling": hvac.get("has_dx_cooling"),
        "has_ideal_loads": hvac.get("has_ideal_loads"),
        "fan_count_estimate": hvac.get("fan_count_estimate"),
        "pump_count_estimate": hvac.get("pump_count_estimate"),
        **climate,
        **derived,
    }


def _extract_envelope_thermal(envelope: dict[str, Any], geometry_result: dict[str, Any]) -> dict[str, Any]:
    constructions = {normalize_name(item["name"]): item for item in envelope.get("constructions", [])}

    def weighted(items: list[tuple[float | None, float]]) -> float | None:
        valid = [(value, area) for value, area in items if value is not None and area > 0]
        total = sum(area for _, area in valid)
        return sum(value * area for value, area in valid) / total if total else None

    wall = []
    roof = []
    floor = []
    for surface in geometry_result.get("_surface_index", {}).values():
        c = constructions.get(normalize_name(surface.get("construction_name")))
        u = c.get("estimated_u_value_w_m2k") if c else None
        stype = surface.get("surface_type")
        if stype == "wall" and surface.get("is_exterior_wall"):
            wall.append((u, surface.get("area_m2") or 0.0))
        elif stype in {"roof", "ceiling"}:
            roof.append((u, surface.get("area_m2") or 0.0))
        elif stype == "floor":
            floor.append((u, surface.get("area_m2") or 0.0))
    window_u = []
    window_shgc = []
    for window in geometry_result.get("_window_index", {}).values():
        c = constructions.get(normalize_name(window.get("construction_name")))
        window_u.append((c.get("estimated_u_value_w_m2k") if c else None, window.get("area_m2") or 0.0))
        window_shgc.append((c.get("estimated_shgc") if c else None, window.get("area_m2") or 0.0))
    return {
        "avg_wall_u_value": weighted(wall),
        "avg_roof_u_value": weighted(roof),
        "avg_floor_u_value": weighted(floor),
        "window_u_value_avg": weighted(window_u),
        "window_shgc_avg": weighted(window_shgc),
    }


def _extract_infiltration(model: Any, zone_floor_areas: dict[str, float | None]) -> dict[str, Any]:
    zone_values: dict[str, float] = {}
    weighted_values = []
    for obj in get_objects(model, "ZoneInfiltration:DesignFlowRate"):
        zone = safe_get(obj, "Zone_or_ZoneList_or_Space_or_SpaceList_Name", "Zone_or_ZoneList_Name", "Zone_Name")
        key = normalize_name(zone)
        value = (
            safe_float(safe_get(obj, "Air_Changes_per_Hour"))
            or safe_float(safe_get(obj, "Flow_Rate_per_Zone_Floor_Area"))
            or safe_float(safe_get(obj, "Flow_Rate_per_Exterior_Surface_Area"))
            or safe_float(safe_get(obj, "Design_Flow_Rate"))
        )
        if key and value is not None:
            zone_values[key] = value
            area = zone_floor_areas.get(key) or 1.0
            weighted_values.append((value, area))
    total_area = sum(area for _, area in weighted_values)
    avg = sum(value * area for value, area in weighted_values) / total_area if total_area else None
    return {"global": {"infiltration_estimate": avg}, "zones": zone_values}


def _attach_zone_infiltration(zones: list[dict[str, Any]], infiltration_by_zone: dict[str, float]) -> None:
    for zone in zones:
        zone["infiltration_estimate"] = infiltration_by_zone.get(normalize_name(zone.get("name")))


def _extract_operation_features(schedules: dict[str, Any]) -> dict[str, Any]:
    summaries = schedules.get("summary", {})
    occupancy = [
        data.get("rough_avg")
        for name, data in summaries.items()
        if "occup" in normalize_name(name) or "occ" in normalize_name(name)
    ]
    occupancy = [value for value in occupancy if value is not None]
    occupancy_avg = sum(occupancy) / len(occupancy) if occupancy else None
    operation_hours = occupancy_avg * 24.0 if occupancy_avg is not None else None
    return {
        "global": {
            "operation_hours_per_day": operation_hours,
            "weekend_operation": None,
            "occupancy_schedule_avg": occupancy_avg,
        },
        "zone_operation": {},
    }


def _empty_climate() -> dict[str, Any]:
    return {
        "climate_zone": None,
        "annual_avg_temp_c": None,
        "heating_degree_days": None,
        "cooling_degree_days": None,
        "peak_drybulb_temp_c": None,
        "min_drybulb_temp_c": None,
        "annual_solar_radiation": None,
        "humidity_profile": None,
    }


def _derive_global_features(
    geometry: dict[str, Any],
    envelope: dict[str, Any],
    loads: dict[str, Any],
    thermostats: dict[str, Any],
    hvac: dict[str, Any],
) -> dict[str, Any]:
    internal_gain = loads.get("internal_gain_density_w_m2")
    west_wwr = geometry.get("west_wwr") or 0.0
    avg_wall_u = envelope.get("avg_wall_u_value")
    envelope_score = _score_inverse(avg_wall_u, good=0.35, poor=1.2)
    internal_score = _score_direct(internal_gain, low=8.0, high=35.0)
    operation_score = _score_direct(thermostats.get("operation_hours_per_day"), low=8.0, high=18.0)
    complexity_score = sum(
        1
        for key in ["has_air_loop", "has_plant_loop", "has_chiller", "has_boiler", "has_vrf", "has_dx_cooling"]
        if hvac.get(key)
    )
    return {
        "cooling_dominant": True if west_wwr >= 0.35 or (internal_gain or 0.0) >= 25 else None,
        "heating_dominant": True if avg_wall_u is not None and avg_wall_u >= 1.0 else None,
        "likely_high_energy_building": True if (internal_gain or 0.0) >= 30 or (thermostats.get("operation_hours_per_day") or 0.0) >= 18 else False,
        "peak_solar_exposure_west": "high" if west_wwr >= 0.4 else "medium" if west_wwr >= 0.2 else "low",
        "envelope_quality_score": envelope_score,
        "internal_load_score": internal_score,
        "operational_intensity_score": operation_score,
        "hvac_complexity_score": complexity_score,
    }


def _score_direct(value: float | None, low: float, high: float) -> float | None:
    if value is None:
        return None
    return max(0.0, min(1.0, (value - low) / (high - low)))


def _score_inverse(value: float | None, good: float, poor: float) -> float | None:
    if value is None:
        return None
    return max(0.0, min(1.0, 1.0 - ((value - good) / (poor - good))))


def _guess_building_type(building_name: str | None, zone_names: list[str]) -> str | None:
    text = normalize_name(" ".join([building_name or "", *zone_names[:50]]))
    for key, label in [
        ("hospital", "Hospital"),
        ("office", "Office"),
        ("school", "School"),
        ("retail", "Retail"),
        ("hotel", "Hotel"),
        ("apartment", "Multifamily"),
        ("restaurant", "Restaurant"),
    ]:
        if key in text:
            return label
    return None
