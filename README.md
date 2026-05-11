# Energy Feature Extractor

EnergyPlus epJSON + EPW feature extractor for LLM, rule-engine, and MCP backdata.

This tool does not parse raw IDF, does not use eppy, and does not run EnergyPlus. It reads structured epJSON plus optional EPW weather data and creates rough building/weather features for downstream prediction, QA/QC, benchmarking, and rule-based reasoning.

## Install

```bash
uv pip install -e ".[idf_feature_extractor]"
```

## CLI

Write building JSON to stdout:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON --pretty
```

Compact global payload for direct LLM input:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON --llm
```

Compact global payload plus shortened zone records:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON --compact
```

Aggregate zone statistics only:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON --zones-summary --pretty
```

Write JSON to a file:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON -o building_feature_summary.json --pretty --debug
```

Combine building epJSON and EPW weather:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON --epw USA_IL_Chicago-OHare.Intl.AP.725300_TMY3.epw --llm
```

Analyze EPW only:

```bash
uv run energy-feature-extractor --epw USA_IL_Chicago-OHare.Intl.AP.725300_TMY3.epw --pretty
```

Show one EPW day:

```bash
uv run energy-feature-extractor --epw USA_IL_Chicago-OHare.Intl.AP.725300_TMY3.epw --epw-date 07-15 --pretty
```

Find similar weather days using a date as the target:

```bash
uv run energy-feature-extractor --epw USA_IL_Chicago-OHare.Intl.AP.725300_TMY3.epw --similar-date 07-15 --top-k 5
```

Find similar weather days using explicit target metrics:

```bash
uv run energy-feature-extractor --epw weather.epw --dry-bulb-c 26 --illuminance-lux 30000 --wind-direction-deg 180 --wind-speed-m-s 4 --top-k 10
```

Print zone names only, one name per line:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON --only-zone
```

Print global summary plus one selected zone:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON -zone "Floor 1 Cafe" --pretty
```

The projection flags can be combined with `-zone`. For example:

```bash
uv run energy-feature-extractor HospitalLowEnergy.epJSON -zone "Floor 1 Cafe" --compact --pretty
```

`idf-feature-extractor` remains available as a backward-compatible alias, but `energy-feature-extractor` is the preferred command name.

`--debug` writes warnings to stderr so stdout remains valid JSON unless `--only-zone` is used.

## Output

The full output keeps structured sections:

- `building`
- `geometry`
- `zones`
- `envelope`
- `loads`
- `schedules`
- `thermostats`
- `hvac`
- `climate`
- `derived`
- `llm_features`
- `confidence`
- `warnings`

`llm_features` is a flattened global feature map intended for LLM/MCP use. Zone-specific values are stored in each item under `zones[]`.

For smaller LLM prompts, prefer:

- `--llm`: global features plus aggregate zone statistics, no zone records
- `--compact`: global features plus shortened zone records
- `--zones-summary`: aggregate zone statistics only

Example global feature keys:

```json
{
  "llm_features": {
    "total_floor_area_m2": 38556.621123839985,
    "conditioned_floor_area_m2": 38556.621123839985,
    "floor_count_estimated": 5,
    "zone_count": 130,
    "building_type_guess": "Hospital",
    "wall_area_m2": 35766.837764953234,
    "roof_area_m2": 38556.62112383997,
    "window_area_m2": 3288.0095725999986,
    "wwr": 0.3999981378778369,
    "north_wwr": 0.3999975038956948,
    "east_wwr": 0.3999963936209119,
    "south_wwr": 0.3999987479757339,
    "west_wwr": 0.3999998790474003,
    "avg_wall_u_value": 0.23905795229598562,
    "avg_roof_u_value": 1.3675685113212421,
    "avg_floor_u_value": 1.8825253702274003,
    "window_u_value_avg": 1.6361886429258903,
    "window_shgc_avg": 0.3196,
    "infiltration_estimate": 0.0002567,
    "lighting_w_per_m2": 9.731317264416756,
    "equipment_w_per_m2": 12.478430760811888,
    "people_per_m2": 0.10337985273983306,
    "internal_gain_density_w_m2": 34.615330354008606,
    "cooling_setpoint_avg_c": 22.841025641025638,
    "heating_setpoint_avg_c": 20.24666666666667,
    "operation_hours_per_day": 10.338045112781955,
    "occupancy_schedule_avg": 0.43075187969924816,
    "hvac_type": "Central Chilled Water + Boiler",
    "fan_count_estimate": 151,
    "pump_count_estimate": 6,
    "cooling_dominant": true,
    "likely_high_energy_building": true,
    "peak_solar_exposure_west": "medium"
  }
}
```

Example zone feature keys:

```json
{
  "name": "Floor 1 Cafe",
  "zone_floor_area": 373.28441471999986,
  "zone_orientation": null,
  "zone_wwr": null,
  "zone_internal_gain_density": 139.93798599703834,
  "zone_setpoint": {
    "heating_setpoint_avg_c": 19.700000000000003,
    "cooling_setpoint_avg_c": 23.6
  },
  "zone_operation_hours": null,
  "zone_floor_index": 1,
  "perimeter_or_interior": "interior",
  "conditioned_or_not": null,
  "zone_peak_solar_exposure": "low"
}
```

## Feature Coverage

Implemented from epJSON:

- Building and geometry: floor area, conditioned area approximation, floors, zones, wall/roof/window area, WWR, orientation WWR, building type guess
- Envelope: construction layer U-value estimates, area-weighted wall/roof/floor/window U-values, approximate window SHGC when available
- Internal loads: people, lighting, equipment, internal gain density, global and zone-level summaries
- Thermostats and operation: heating/cooling setpoint averages, rough occupancy schedule average, rough operation hours
- HVAC: object-presence classification, air/plant/chiller/boiler/VRF/DX/ideal-load flags, fan/pump counts
- Derived inference: cooling/heating dominance, high-energy likelihood, west solar exposure, envelope/load/operation/HVAC scores

Returned as null with warnings:

- Climate zone
- Annual average outdoor temperature
- HDD/CDD
- Peak/min drybulb
- Annual solar radiation
- Humidity profile

These are filled when `--epw` is supplied, except `climate_zone`, which still needs a climate-zone lookup table.

## Tests

```bash
pytest
```

The tests cover loader smoke, geometry, envelope, loads, schedules, thermostats, HVAC classification, and final summary schema.
They also cover EPW annual climate summaries, daily weather lookup, and similar-day search.

## Current Limits

- Schedule summaries are rough numeric summaries and are not 8760 time-weighted expansions.
- HVAC type is object-presence based, not loop graph parsing.
- Zone conditioned status is still null unless a later HVAC terminal graph pass is added.
- Envelope U-values are approximations from material layer R-values.
- `climate_zone` is null until an ASHRAE climate-zone lookup table is added.
- Similar-day search uses normalized feature distance over daily averages; it is intended for retrieval, not statistical weather generation.

## Future Work

- ASHRAE climate-zone lookup from location
- IDF to epJSON conversion workflow outside this extractor
- Schedule:Day/Week/Year 8760 expansion
- HVAC loop graph parsing
- eplusout.sql / eplusout.csv validation
- Prototype building matcher
- Approximate energy calculator
