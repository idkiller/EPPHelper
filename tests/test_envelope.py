from idf_feature_extractor.envelope import extract_envelope_features


def test_construction_material_u_value(minimal_idf):
    result = extract_envelope_features(minimal_idf)
    construction = result["envelope"]["constructions"][0]
    assert construction["layers"] == ["Brick", "Insulation"]
    assert round(construction["estimated_u_value_w_m2k"], 3) == round(1 / (0.13 + 0.04 + 0.1 / 0.5 + 0.08 / 0.04), 3)
    assert construction["confidence"] == "high"
