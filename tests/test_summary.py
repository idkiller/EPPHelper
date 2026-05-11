import json

from idf_feature_extractor.loader import load_epjson
from idf_feature_extractor.summary import extract_building_summary


def test_loader_loads_epjson(tmp_path):
    epjson_path = tmp_path / "input.epJSON"
    epjson_path.write_text(
        json.dumps(
            {
                "Version": {"Version 1": {"version_identifier": "24.2"}},
                "Building": {"Test Building": {"north_axis": 0, "terrain": "City"}},
            }
        ),
        encoding="utf-8",
    )
    loaded = load_epjson(str(epjson_path))
    assert loaded.objects["VERSION"][0].Name == "Version 1"
    assert loaded.objects["BUILDING"][0].terrain == "City"


def test_final_summary_json_schema_smoke(minimal_idf):
    result = extract_building_summary(minimal_idf)
    for key in [
        "version",
        "building",
        "geometry",
        "zones",
        "envelope",
        "loads",
        "schedules",
        "thermostats",
        "hvac",
        "confidence",
        "warnings",
    ]:
        assert key in result
    assert result["version"] == "24.2"
    assert result["building"]["name"] == "Sample Building"
