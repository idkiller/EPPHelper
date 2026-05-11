from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .utils import normalize_field_name


class EpJsonObject:
    """Small adapter that exposes epJSON objects like named EnergyPlus objects."""

    def __init__(self, name: str, data: dict[str, Any]):
        self.Name = name
        self.name = name
        self._data = dict(data or {})
        self._field_lookup = {normalize_field_name(key): key for key in self._data}
        self.fieldnames = ["Name", *self._data.keys()]

    def __getitem__(self, key: str) -> Any:
        if normalize_field_name(key) == "name":
            return self.Name
        real_key = self._field_lookup.get(normalize_field_name(key))
        if real_key is None:
            raise KeyError(key)
        return self._data[real_key]

    def __getattr__(self, key: str) -> Any:
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc


class EpJsonModel:
    def __init__(self, raw: dict[str, Any]):
        self.raw = raw
        self.objects: dict[str, list[EpJsonObject]] = {}
        for object_type, objects in raw.items():
            if not isinstance(objects, dict):
                continue
            adapted = []
            for name, fields in objects.items():
                if isinstance(fields, dict):
                    adapted.append(EpJsonObject(str(name), fields))
            self.objects[object_type.upper()] = adapted


def load_epjson(epjson_path: str) -> EpJsonModel:
    path = Path(epjson_path)
    if not path.exists():
        raise FileNotFoundError(f"epJSON file not found: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Failed to parse epJSON file: {path}") from exc
    if not isinstance(raw, dict):
        raise RuntimeError(f"epJSON root must be an object: {path}")
    return EpJsonModel(raw)
