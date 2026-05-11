from __future__ import annotations

from typing import Any

from .utils import get_objects, normalize_name, safe_float, safe_get


def _material_index(idf: Any) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for obj in get_objects(idf, "Material"):
        name = safe_get(obj, "Name", default="")
        thickness = safe_float(safe_get(obj, "Thickness"))
        conductivity = safe_float(safe_get(obj, "Conductivity"))
        r_value = (thickness / conductivity) if thickness and conductivity else None
        index[normalize_name(name)] = {"name": name, "r": r_value}
    for object_type in ["Material:NoMass", "Material:AirGap"]:
        for obj in get_objects(idf, object_type):
            name = safe_get(obj, "Name", default="")
            index[normalize_name(name)] = {"name": name, "r": safe_float(safe_get(obj, "Thermal_Resistance"))}
    for obj in get_objects(idf, "WindowMaterial:SimpleGlazingSystem"):
        name = safe_get(obj, "Name", default="")
        index[normalize_name(name)] = {
            "name": name,
            "u": safe_float(safe_get(obj, "UFactor", "U_Factor")),
            "shgc": safe_float(safe_get(obj, "Solar_Heat_Gain_Coefficient")),
        }
    for obj in get_objects(idf, "WindowMaterial:Glazing"):
        name = safe_get(obj, "Name", default="")
        thickness = safe_float(safe_get(obj, "Thickness"))
        conductivity = safe_float(safe_get(obj, "Conductivity"))
        r_value = (thickness / conductivity) if thickness and conductivity else None
        index[normalize_name(name)] = {
            "name": name,
            "r": r_value,
            "shgc": safe_float(safe_get(obj, "Solar_Heat_Gain_Coefficient", "Solar_Transmittance_at_Normal_Incidence")),
        }
    for obj in get_objects(idf, "WindowMaterial:Gas"):
        name = safe_get(obj, "Name", default="")
        thickness = safe_float(safe_get(obj, "Thickness"))
        conductivity = safe_float(safe_get(obj, "Conductivity"))
        r_value = (thickness / conductivity) if thickness and conductivity else None
        index[normalize_name(name)] = {"name": name, "r": r_value}
    return index


def _construction_layers(construction: Any) -> list[str]:
    layers: list[str] = []
    outside = safe_get(construction, "Outside_Layer")
    if outside:
        layers.append(str(outside))
    for i in range(2, 101):
        value = safe_get(construction, f"Layer_{i}")
        if not value:
            break
        layers.append(str(value))
    return layers


def extract_envelope_features(idf: Any) -> dict[str, Any]:
    materials = _material_index(idf)
    constructions = []
    for construction in get_objects(idf, "Construction"):
        name = safe_get(construction, "Name", default="")
        layers = _construction_layers(construction)
        total_r = 0.13 + 0.04
        known = 0
        direct_u: float | None = None
        shgc: float | None = None
        for layer in layers:
            mat = materials.get(normalize_name(layer))
            if not mat:
                continue
            if mat.get("u") is not None and len(layers) == 1:
                direct_u = mat["u"]
                shgc = mat.get("shgc")
                known += 1
                continue
            if mat.get("r") is not None:
                total_r += mat["r"]
                known += 1
            if shgc is None and mat.get("shgc") is not None:
                shgc = mat.get("shgc")
        u_value = direct_u if direct_u is not None else (1.0 / total_r if known else None)
        if not layers or known == 0:
            confidence = "low"
        elif known < len(layers):
            confidence = "medium"
        else:
            confidence = "high"
        constructions.append(
            {
                "name": name,
                "layers": layers,
                "estimated_u_value_w_m2k": u_value,
                "estimated_shgc": shgc,
                "confidence": confidence,
            }
        )
    return {"envelope": {"constructions": constructions}}
