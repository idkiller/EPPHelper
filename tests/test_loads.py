from idf_feature_extractor.geometry import extract_geometry_features
from idf_feature_extractor.loads import expand_zonelist, extract_load_features


def test_zonelist_expansion(minimal_idf):
    mapping = expand_zonelist(minimal_idf)
    assert mapping["all zones"] == ["Zone1", "Zone2"]


def test_people_lights_equipment_density(minimal_idf):
    geometry = extract_geometry_features(minimal_idf)
    result = extract_load_features(minimal_idf, geometry["_zone_floor_areas"])
    assert result["loads"]["people"]["avg_people_per_m2"] == 0.1
    assert result["loads"]["lights"]["avg_w_per_m2"] == 9.0
    assert result["loads"]["equipment"]["avg_w_per_m2"] == 12.0
