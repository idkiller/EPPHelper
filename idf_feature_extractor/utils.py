from __future__ import annotations

from typing import Any


EMPTY_VALUES = {"", "autocalculate", "autosize", "na", "n/a", "none", "null"}


def normalize_field_name(name: Any) -> str:
    text = str(name or "").strip().lower()
    for char in [" ", "-", "/", ":", "(", ")", "."]:
        text = text.replace(char, "_")
    while "__" in text:
        text = text.replace("__", "_")
    return text.strip("_")


def _name_variants(name: str) -> list[str]:
    base = str(name).strip()
    variants = [base]
    variants.append(base.replace(" ", "_").replace("-", "_").replace("/", "_"))
    variants.append(base.replace(":", "_").replace(" ", "_").replace("-", "_").replace("/", "_"))
    variants.append(variants[-1].replace("__", "_"))
    variants.append(normalize_field_name(base))
    return list(dict.fromkeys(variants))


def safe_get(obj: Any, *names: str, default: Any = None) -> Any:
    for name in names:
        for variant in _name_variants(name):
            if hasattr(obj, variant):
                value = getattr(obj, variant)
                if value not in ["", None]:
                    return value
            try:
                value = obj[variant]
                if value not in ["", None]:
                    return value
            except Exception:
                pass
        data = getattr(obj, "_data", None)
        if isinstance(data, dict):
            lookup = {normalize_field_name(key): key for key in data}
            real_key = lookup.get(normalize_field_name(name))
            if real_key is not None and data[real_key] not in ["", None]:
                return data[real_key]
    return default


def safe_float(value: Any, default: float | None = None) -> float | None:
    try:
        if value is None:
            return default
        text = str(value).strip().lower()
        if text in EMPTY_VALUES:
            return default
        return float(value)
    except Exception:
        return default


def safe_str(value: Any, default: str | None = None) -> str | None:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def normalize_name(name: Any) -> str:
    return str(name or "").strip().lower()


def get_objects(model: Any, object_type: str) -> list[Any]:
    key = object_type.upper()
    objects = getattr(model, "objects", {})
    if hasattr(objects, "get"):
        return list(objects.get(key, []))
    return []


def get_object_type_keys(model: Any) -> list[str]:
    objects = getattr(model, "objects", {})
    return [str(key).upper() for key in getattr(objects, "keys", lambda: [])()]


def iter_field_values(obj: Any) -> list[tuple[str, Any]]:
    data = getattr(obj, "_data", None)
    if isinstance(data, dict):
        return [("Name", getattr(obj, "Name", None)), *data.items()]
    fieldnames = list(getattr(obj, "fieldnames", []) or [])
    values: list[tuple[str, Any]] = []
    for field in fieldnames:
        values.append((field, safe_get(obj, field)))
    if values:
        return values
    for name, value in vars(obj).items():
        if not name.startswith("_"):
            values.append((name, value))
    return values
