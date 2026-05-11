from __future__ import annotations

from typing import Any

from .utils import get_object_type_keys, get_objects


def classify_hvac(model: Any) -> dict[str, Any]:
    keys = get_object_type_keys(model)

    def has_exact(name: str) -> bool:
        return name.upper() in keys and bool(get_objects(model, name))

    def has_prefix(prefix: str) -> bool:
        pfx = prefix.upper()
        return any(key.startswith(pfx) and bool(get_objects(model, key)) for key in keys)

    result = {
        "has_air_loop": has_exact("AirLoopHVAC"),
        "has_plant_loop": has_exact("PlantLoop"),
        "has_chiller": has_prefix("Chiller:"),
        "has_boiler": has_prefix("Boiler:"),
        "has_vrf": has_exact("AirConditioner:VariableRefrigerantFlow"),
        "has_ideal_loads": has_exact("ZoneHVAC:IdealLoadsAirSystem"),
        "has_dx_cooling": has_prefix("Coil:Cooling:DX:"),
        "has_electric_heating": has_exact("Coil:Heating:Electric"),
        "has_fan": has_prefix("Fan:"),
        "has_pump": has_prefix("Pump:"),
    }
    result["fan_count_estimate"] = sum(len(get_objects(model, key)) for key in keys if key.startswith("FAN:"))
    result["pump_count_estimate"] = sum(len(get_objects(model, key)) for key in keys if key.startswith("PUMP:"))
    if result["has_ideal_loads"]:
        guess = "IdealLoads"
    elif result["has_vrf"]:
        guess = "VRF"
    elif result["has_chiller"] and result["has_boiler"]:
        guess = "Central Chilled Water + Boiler"
    elif result["has_chiller"]:
        guess = "Central Chilled Water"
    elif result["has_dx_cooling"]:
        guess = "DX Cooling"
    elif result["has_air_loop"]:
        guess = "Central AirLoop"
    else:
        guess = "Unknown"
    result["primary_system_guess"] = guess
    result["hvac_type"] = guess
    hvac_related = any(value for key, value in result.items() if key.startswith("has_"))
    return {"hvac": result, "confidence": {"hvac": "medium" if hvac_related and guess != "Unknown" else "low"}}
