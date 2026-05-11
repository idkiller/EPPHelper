from idf_feature_extractor.hvac import classify_hvac


def test_hvac_object_presence_classification(minimal_idf):
    result = classify_hvac(minimal_idf)
    hvac = result["hvac"]
    assert hvac["primary_system_guess"] == "VRF"
    assert hvac["has_vrf"] is True
    assert hvac["has_dx_cooling"] is True
    assert hvac["has_fan"] is True
    assert result["confidence"]["hvac"] == "medium"
