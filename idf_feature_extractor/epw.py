from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path
from typing import Any


EPW_COLUMNS = [
    "year",
    "month",
    "day",
    "hour",
    "minute",
    "data_source_uncertainty_flags",
    "dry_bulb_c",
    "dew_point_c",
    "relative_humidity_pct",
    "atmospheric_station_pressure_pa",
    "extraterrestrial_horizontal_radiation_wh_m2",
    "extraterrestrial_direct_normal_radiation_wh_m2",
    "horizontal_infrared_radiation_intensity_wh_m2",
    "global_horizontal_radiation_wh_m2",
    "direct_normal_radiation_wh_m2",
    "diffuse_horizontal_radiation_wh_m2",
    "global_horizontal_illuminance_lux",
    "direct_normal_illuminance_lux",
    "diffuse_horizontal_illuminance_lux",
    "zenith_luminance_cd_m2",
    "wind_direction_deg",
    "wind_speed_m_s",
    "total_sky_cover_tenths",
    "opaque_sky_cover_tenths",
    "visibility_km",
    "ceiling_height_m",
    "present_weather_observation",
    "present_weather_codes",
    "precipitable_water_mm",
    "aerosol_optical_depth_thousandths",
    "snow_depth_cm",
    "days_since_last_snowfall",
    "albedo",
    "liquid_precipitation_depth_mm",
    "liquid_precipitation_quantity_hr",
]

MISSING_VALUES = {999, 9999, 99999, 999999, 999999999}


def load_epw(path: str) -> dict[str, Any]:
    epw_path = Path(path)
    if not epw_path.exists():
        raise FileNotFoundError(f"EPW file not found: {epw_path}")
    lines = epw_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(lines) < 9:
        raise RuntimeError(f"EPW file is too short: {epw_path}")
    rows = []
    for values in csv.reader(lines[8:]):
        if len(values) != len(EPW_COLUMNS):
            continue
        rows.append(dict(zip(EPW_COLUMNS, values)))
    return {"path": str(epw_path), "headers": lines[:8], "location": _parse_location(lines[0]), "rows": rows}


def extract_epw_summary(epw: dict[str, Any]) -> dict[str, Any]:
    rows = epw["rows"]
    dry = _series(rows, "dry_bulb_c")
    rh = _series(rows, "relative_humidity_pct")
    ghi = _series(rows, "global_horizontal_radiation_wh_m2")
    dni = _series(rows, "direct_normal_radiation_wh_m2")
    dhi = _series(rows, "diffuse_horizontal_radiation_wh_m2")
    global_illum = _series(rows, "global_horizontal_illuminance_lux")
    wind_speed = _series(rows, "wind_speed_m_s")
    wind_dir = _series(rows, "wind_direction_deg")
    daily = daily_summaries(epw)
    return {
        "location": epw["location"],
        "data": {"hourly_row_count": len(rows), "daily_count": len(daily)},
        "climate": {
            "climate_zone": None,
            "annual_avg_temp_c": _avg(dry),
            "heating_degree_days": _degree_days(daily, base_c=18.3, mode="heating"),
            "cooling_degree_days": _degree_days(daily, base_c=18.3, mode="cooling"),
            "peak_drybulb_temp_c": max(dry) if dry else None,
            "min_drybulb_temp_c": min(dry) if dry else None,
            "annual_solar_radiation": (sum(ghi) / 1000.0) if ghi else None,
            "annual_global_horizontal_radiation_kwh_m2": (sum(ghi) / 1000.0) if ghi else None,
            "annual_direct_normal_radiation_kwh_m2": (sum(dni) / 1000.0) if dni else None,
            "annual_diffuse_horizontal_radiation_kwh_m2": (sum(dhi) / 1000.0) if dhi else None,
            "humidity_profile": {
                "avg_relative_humidity_pct": _avg(rh),
                "max_relative_humidity_pct": max(rh) if rh else None,
                "humid_hours_rh_above_70": sum(1 for value in rh if value >= 70),
            },
            "avg_global_horizontal_illuminance_lux": _avg(global_illum),
            "avg_wind_speed_m_s": _avg(wind_speed),
            "max_wind_speed_m_s": max(wind_speed) if wind_speed else None,
            "prevailing_wind_direction_deg": _circular_mean(wind_dir),
        },
        "derived": _derive_epw_climate(daily, ghi, rh),
    }


def merge_epw_into_building_summary(summary: dict[str, Any], epw_summary: dict[str, Any]) -> dict[str, Any]:
    merged = dict(summary)
    climate = dict(summary.get("climate", {}))
    climate.update(epw_summary.get("climate", {}))
    merged["climate"] = climate
    merged["weather"] = {
        "location": epw_summary.get("location"),
        "data": epw_summary.get("data"),
        "derived": epw_summary.get("derived"),
    }
    llm_features = dict(summary.get("llm_features", {}))
    for key in [
        "climate_zone",
        "annual_avg_temp_c",
        "heating_degree_days",
        "cooling_degree_days",
        "peak_drybulb_temp_c",
        "min_drybulb_temp_c",
        "annual_solar_radiation",
        "humidity_profile",
    ]:
        llm_features[key] = climate.get(key)
    merged["llm_features"] = llm_features
    warnings = [w for w in summary.get("warnings", []) if "Climate features are null" not in w]
    if climate.get("climate_zone") is None:
        warnings.append("Climate zone is null because no climate-zone lookup table is configured.")
    merged["warnings"] = sorted(set(warnings))
    return merged


def daily_summaries(epw: dict[str, Any]) -> list[dict[str, Any]]:
    grouped: dict[tuple[int, int], list[dict[str, str]]] = defaultdict(list)
    for row in epw["rows"]:
        grouped[(int(row["month"]), int(row["day"]))].append(row)
    days = []
    for (month, day), rows in sorted(grouped.items()):
        dry = _series(rows, "dry_bulb_c")
        rh = _series(rows, "relative_humidity_pct")
        ghi = _series(rows, "global_horizontal_radiation_wh_m2")
        illum = _series(rows, "global_horizontal_illuminance_lux")
        wind_speed = _series(rows, "wind_speed_m_s")
        wind_dir = _series(rows, "wind_direction_deg")
        days.append(
            {
                "date": f"{month:02d}-{day:02d}",
                "month": month,
                "day": day,
                "hour_count": len(rows),
                "avg_dry_bulb_c": _avg(dry),
                "max_dry_bulb_c": max(dry) if dry else None,
                "min_dry_bulb_c": min(dry) if dry else None,
                "avg_relative_humidity_pct": _avg(rh),
                "total_global_horizontal_radiation_kwh_m2": (sum(ghi) / 1000.0) if ghi else None,
                "avg_global_horizontal_illuminance_lux": _avg(illum),
                "avg_wind_speed_m_s": _avg(wind_speed),
                "max_wind_speed_m_s": max(wind_speed) if wind_speed else None,
                "prevailing_wind_direction_deg": _circular_mean(wind_dir),
            }
        )
    return days


def day_summary(epw: dict[str, Any], date_text: str) -> dict[str, Any]:
    month, day = parse_month_day(date_text)
    for item in daily_summaries(epw):
        if item["month"] == month and item["day"] == day:
            return item
    raise ValueError(f"Date not found in EPW: {date_text}")


def similar_weather_days(
    epw: dict[str, Any],
    *,
    target_date: str | None = None,
    top_k: int = 5,
    dry_bulb_c: float | None = None,
    illuminance_lux: float | None = None,
    wind_direction_deg: float | None = None,
    wind_speed_m_s: float | None = None,
    relative_humidity_pct: float | None = None,
) -> list[dict[str, Any]]:
    days = daily_summaries(epw)
    if target_date:
        target = day_summary(epw, target_date)
        dry_bulb_c = target["avg_dry_bulb_c"] if dry_bulb_c is None else dry_bulb_c
        illuminance_lux = target["avg_global_horizontal_illuminance_lux"] if illuminance_lux is None else illuminance_lux
        wind_direction_deg = target["prevailing_wind_direction_deg"] if wind_direction_deg is None else wind_direction_deg
        wind_speed_m_s = target["avg_wind_speed_m_s"] if wind_speed_m_s is None else wind_speed_m_s
        relative_humidity_pct = target["avg_relative_humidity_pct"] if relative_humidity_pct is None else relative_humidity_pct
    metrics = {
        "avg_dry_bulb_c": (dry_bulb_c, 15.0),
        "avg_global_horizontal_illuminance_lux": (illuminance_lux, 50000.0),
        "prevailing_wind_direction_deg": (wind_direction_deg, 180.0),
        "avg_wind_speed_m_s": (wind_speed_m_s, 8.0),
        "avg_relative_humidity_pct": (relative_humidity_pct, 50.0),
    }
    active = {key: value for key, value in metrics.items() if value[0] is not None}
    if not active:
        raise ValueError("Provide --similar-date or at least one target weather metric.")
    scored = []
    for item in days:
        if target_date and item["date"] == f"{parse_month_day(target_date)[0]:02d}-{parse_month_day(target_date)[1]:02d}":
            continue
        score = 0.0
        count = 0
        for key, (target_value, scale) in active.items():
            value = item.get(key)
            if value is None or target_value is None:
                continue
            if key == "prevailing_wind_direction_deg":
                delta = _angle_delta(value, target_value)
            else:
                delta = abs(value - target_value)
            score += (delta / scale) ** 2
            count += 1
        if count:
            result = dict(item)
            result["similarity_score"] = math.sqrt(score / count)
            scored.append(result)
    return sorted(scored, key=lambda item: item["similarity_score"])[:top_k]


def parse_month_day(date_text: str) -> tuple[int, int]:
    parts = str(date_text).strip().replace("/", "-").split("-")
    if len(parts) == 3:
        parts = parts[1:]
    if len(parts) != 2:
        raise ValueError("Date must be MM-DD or YYYY-MM-DD.")
    month, day = int(parts[0]), int(parts[1])
    if not (1 <= month <= 12 and 1 <= day <= 31):
        raise ValueError("Date must be MM-DD or YYYY-MM-DD.")
    return month, day


def _parse_location(line: str) -> dict[str, Any]:
    values = line.split(",")
    if len(values) < 10 or values[0].upper() != "LOCATION":
        return {}
    return {
        "city": values[1],
        "state": values[2],
        "country": values[3],
        "source": values[4],
        "wmo": values[5],
        "latitude": _float(values[6]),
        "longitude": _float(values[7]),
        "timezone": _float(values[8]),
        "elevation_m": _float(values[9]),
    }


def _series(rows: list[dict[str, str]], key: str) -> list[float]:
    values = []
    for row in rows:
        value = _float(row.get(key))
        if value is not None:
            values.append(value)
    return values


def _float(value: Any) -> float | None:
    try:
        number = float(str(value).strip())
    except Exception:
        return None
    if number in MISSING_VALUES:
        return None
    return number


def _avg(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _degree_days(daily: list[dict[str, Any]], base_c: float, mode: str) -> float | None:
    temps = [item["avg_dry_bulb_c"] for item in daily if item.get("avg_dry_bulb_c") is not None]
    if not temps:
        return None
    if mode == "heating":
        return sum(max(0.0, base_c - temp) for temp in temps)
    return sum(max(0.0, temp - base_c) for temp in temps)


def _circular_mean(values: list[float]) -> float | None:
    if not values:
        return None
    radians = [math.radians(value) for value in values]
    sin_avg = sum(math.sin(value) for value in radians) / len(radians)
    cos_avg = sum(math.cos(value) for value in radians) / len(radians)
    if abs(sin_avg) < 1e-12 and abs(cos_avg) < 1e-12:
        return None
    return (math.degrees(math.atan2(sin_avg, cos_avg)) + 360.0) % 360.0


def _angle_delta(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _derive_epw_climate(daily: list[dict[str, Any]], ghi: list[float], rh: list[float]) -> dict[str, Any]:
    hdd = _degree_days(daily, 18.3, "heating")
    cdd = _degree_days(daily, 18.3, "cooling")
    solar = sum(ghi) / 1000.0 if ghi else None
    avg_rh = _avg(rh)
    return {
        "cooling_dominant_climate": bool(cdd is not None and hdd is not None and cdd > hdd),
        "heating_dominant_climate": bool(cdd is not None and hdd is not None and hdd >= cdd),
        "humid_climate": bool(avg_rh is not None and avg_rh >= 70.0),
        "solar_intensity_level": "high" if solar and solar >= 1800 else "medium" if solar and solar >= 1200 else "low",
    }
