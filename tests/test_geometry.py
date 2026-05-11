from idf_feature_extractor.geometry import extract_geometry_features, extract_vertices, polygon_area_3d


def test_zone_feature_extraction(minimal_idf):
    result = extract_geometry_features(minimal_idf)
    assert result["geometry"]["zone_count"] == 2
    assert result["geometry"]["floor_count_estimated"] == 2
    assert result["zones"][0]["floor_area_m2"] == 100.0
    assert result["zones"][0]["volume_m3"] == 300.0


def test_building_surface_vertices_and_polygon_area(minimal_idf):
    floor = minimal_idf.objects["BUILDINGSURFACE:DETAILED"][0]
    vertices = extract_vertices(floor)
    assert len(vertices) == 4
    assert polygon_area_3d(vertices) == 100.0


def test_window_area_and_wwr(minimal_idf):
    result = extract_geometry_features(minimal_idf)
    assert result["geometry"]["window_area_m2"] == 4.0
    assert round(result["geometry"]["wwr"], 6) == round(4.0 / 30.0, 6)
