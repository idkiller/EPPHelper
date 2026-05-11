from __future__ import annotations

from typing import Any
from collections import defaultdict

from .utils import get_objects, iter_field_values, normalize_name, safe_float, safe_get


def expand_zonelist(idf: Any) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for zonelist in get_objects(idf, "ZoneList"):
        name = safe_get(zonelist, "Name", default="")
        zones: list[str] = []
        for field, value in iter_field_values(zonelist):
            if normalize_name(field) == "name" or not value:
                continue
            if isinstance(value, list):
                zones.extend(str(item) for item in value if item)
                continue
            if "zone" in normalize_name(field):
                zones.append(str(value))
        mapping[normalize_name(name)] = zones
    return mapping


def _target_zones(name: Any, zonelists: dict[str, list[str]]) -> list[str]:
    key = normalize_name(name)
    return zonelists.get(key) or ([str(name)] if name else [])


def _weighted_average(values: list[tuple[float, float]]) -> float | None:
    total_area = sum(area for _, area in values if area)
    if total_area <= 0:
        return None
    return sum(value * area for value, area in values if area) / total_area


def _zone_area_sum(zones: list[str], zone_floor_areas: dict[str, float | None]) -> float | None:
    areas = [zone_floor_areas.get(normalize_name(zone)) for zone in zones]
    valid = [area for area in areas if area is not None]
    return sum(valid) if valid and len(valid) == len(zones) else None


def _zone_ref(obj: Any) -> Any:
    return safe_get(
        obj,
        "Zone_or_ZoneList_Name",
        "Zone_or_Zonelist_Name",
        "Zone_or_ZoneList_or_Space_or_SpaceList_Name",
        "Zone_Name",
    )


def extract_load_features(idf: Any, zone_floor_areas: dict[str, float | None] | None = None) -> dict[str, Any]:
    zone_floor_areas = zone_floor_areas or {}
    warnings: list[str] = []
    zonelists = expand_zonelist(idf)

    total_people: float | None = 0.0
    people_values: list[tuple[float, float]] = []
    zone_people_density: dict[str, list[float]] = defaultdict(list)
    zone_total_people: dict[str, float] = defaultdict(float)
    for obj in get_objects(idf, "People"):
        zones = _target_zones(_zone_ref(obj), zonelists)
        area = _zone_area_sum(zones, zone_floor_areas)
        method = normalize_name(safe_get(obj, "Number_of_People_Calculation_Method", default=""))
        density = safe_float(safe_get(obj, "People_per_Zone_Floor_Area"))
        people = safe_float(safe_get(obj, "Number_of_People"))
        area_per_person = safe_float(safe_get(obj, "Zone_Floor_Area_per_Person"))
        if "area/person" in method or "area per person" in method:
            density = (1.0 / area_per_person) if area_per_person else None
        elif ("people" in method and "area" not in method) or people is not None:
            if people is not None:
                total_people = (total_people or 0.0) + people
                density = (people / area) if area else density
        if density is not None and area:
            people_values.append((density, area))
            for zone in zones:
                zone_people_density[normalize_name(zone)].append(density)
                zone_area = zone_floor_areas.get(normalize_name(zone))
                if zone_area:
                    zone_total_people[normalize_name(zone)] += density * zone_area
        elif density is None:
            warnings.append("People density could not be calculated for one or more People objects.")

    light_values: list[tuple[float, float]] = []
    zone_lighting_density: dict[str, list[float]] = defaultdict(list)
    for obj in get_objects(idf, "Lights"):
        zones = _target_zones(_zone_ref(obj), zonelists)
        area = _zone_area_sum(zones, zone_floor_areas)
        wpm2 = safe_float(safe_get(obj, "Watts_per_Zone_Floor_Area"))
        level = safe_float(safe_get(obj, "Lighting_Level"))
        if wpm2 is None and level is not None and area:
            wpm2 = level / area
        if wpm2 is not None and area:
            light_values.append((wpm2, area))
            for zone in zones:
                zone_lighting_density[normalize_name(zone)].append(wpm2)
        elif wpm2 is None:
            warnings.append("Lights W/m2 could not be calculated for one or more Lights objects.")

    equipment_values: list[tuple[float, float]] = []
    zone_equipment_density: dict[str, list[float]] = defaultdict(list)
    for obj in get_objects(idf, "ElectricEquipment"):
        zones = _target_zones(_zone_ref(obj), zonelists)
        area = _zone_area_sum(zones, zone_floor_areas)
        wpm2 = safe_float(safe_get(obj, "Watts_per_Zone_Floor_Area"))
        level = safe_float(safe_get(obj, "Design_Level"))
        if wpm2 is None and level is not None and area:
            wpm2 = level / area
        if wpm2 is not None and area:
            equipment_values.append((wpm2, area))
            for zone in zones:
                zone_equipment_density[normalize_name(zone)].append(wpm2)
        elif wpm2 is None:
            warnings.append("ElectricEquipment W/m2 could not be calculated for one or more objects.")

    zone_loads: dict[str, dict[str, float | None]] = {}
    for zone_key in set(zone_floor_areas) | set(zone_people_density) | set(zone_lighting_density) | set(zone_equipment_density):
        people_density = _simple_avg(zone_people_density.get(zone_key, []))
        lighting = _simple_avg(zone_lighting_density.get(zone_key, []))
        equipment = _simple_avg(zone_equipment_density.get(zone_key, []))
        internal_gain = (lighting or 0.0) + (equipment or 0.0) + ((people_density or 0.0) * 120.0)
        zone_loads[zone_key] = {
            "people_per_m2": people_density,
            "total_people": zone_total_people.get(zone_key) or None,
            "lighting_w_per_m2": lighting,
            "equipment_w_per_m2": equipment,
            "internal_gain_density_w_m2": internal_gain if internal_gain > 0 else None,
            "zone_internal_gain_density": internal_gain if internal_gain > 0 else None,
        }

    avg_people = _weighted_average(people_values)
    avg_lighting = _weighted_average(light_values)
    avg_equipment = _weighted_average(equipment_values)
    internal_gain_density = (avg_lighting or 0.0) + (avg_equipment or 0.0) + ((avg_people or 0.0) * 120.0)

    return {
        "loads": {
            "people": {
                "total_people": total_people if total_people else None,
                "avg_people_per_m2": avg_people,
                "people_per_m2": avg_people,
            },
            "lights": {"avg_w_per_m2": avg_lighting, "lighting_w_per_m2": avg_lighting},
            "equipment": {"avg_w_per_m2": avg_equipment, "equipment_w_per_m2": avg_equipment},
            "internal_gain_density_w_m2": internal_gain_density if internal_gain_density > 0 else None,
        },
        "zone_loads": zone_loads,
        "warnings": warnings,
    }


def _simple_avg(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None
