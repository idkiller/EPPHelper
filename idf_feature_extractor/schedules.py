from __future__ import annotations

from typing import Any

from .utils import get_objects, iter_field_values, safe_float, safe_get


EXCLUDED_KEYWORDS = ("through", "for", "until", "interpolate")


def extract_schedule_summary(idf: Any) -> dict[str, Any]:
    summaries: dict[str, dict[str, float]] = {}
    for schedule in get_objects(idf, "Schedule:Compact"):
        name = safe_get(schedule, "Name", default="")
        values: list[float] = []
        field_values = iter_field_values(schedule)
        data = safe_get(schedule, "data", default=None)
        if isinstance(data, list):
            field_values.extend((f"data_{idx}", item.get("field")) for idx, item in enumerate(data) if isinstance(item, dict))
        for field, value in field_values:
            field_l = str(field).lower()
            text = str(value).strip() if value is not None else ""
            text_l = text.lower()
            if field_l in {"name", "schedule_type_limits_name"}:
                continue
            if ":" in text_l or any(keyword in text_l for keyword in EXCLUDED_KEYWORDS):
                continue
            number = safe_float(text)
            if number is not None:
                values.append(number)
        if values:
            summaries[str(name)] = {"min": min(values), "max": max(values), "rough_avg": sum(values) / len(values)}
    return {
        "schedules": {"count": len(get_objects(idf, "Schedule:Compact")), "summary": summaries},
        "warnings": ["Schedule summary is approximate and not time-weighted."],
    }
