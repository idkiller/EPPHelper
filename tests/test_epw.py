from idf_feature_extractor.epw import (
    day_summary,
    extract_epw_summary,
    load_epw,
    merge_epw_into_building_summary,
    similar_weather_days,
)


def _row(month, day, hour, dry, rh, ghi, illum, wind_dir, wind_speed):
    values = [
        2024,
        month,
        day,
        hour,
        0,
        "",
        dry,
        dry - 2,
        rh,
        101325,
        0,
        0,
        300,
        ghi,
        100,
        50,
        illum,
        1000,
        500,
        10,
        wind_dir,
        wind_speed,
        5,
        5,
        20,
        99999,
        9,
        999999999,
        20,
        0.1,
        0,
        88,
        999,
        0,
        0,
    ]
    return ",".join(str(value) for value in values)


def _write_epw(path):
    lines = [
        "LOCATION,Test City,TS,USA,TMYx,000001,40.0,-80.0,-5.0,100.0",
        "DESIGN CONDITIONS,0",
        "TYPICAL/EXTREME PERIODS,0",
        "GROUND TEMPERATURES,0",
        "HOLIDAYS/DAYLIGHT SAVINGS,No,0,0,0",
        "COMMENTS 1,Test",
        "COMMENTS 2,Test",
        "DATA PERIODS,1,1,Data,Sunday,1/1,12/31",
        _row(1, 1, 1, 10, 50, 100, 10000, 180, 2),
        _row(1, 1, 2, 12, 60, 200, 20000, 190, 3),
        _row(1, 2, 1, 20, 70, 300, 30000, 270, 4),
        _row(1, 2, 2, 22, 80, 400, 40000, 280, 5),
        _row(1, 3, 1, 11, 55, 110, 11000, 185, 2.2),
        _row(1, 3, 2, 13, 65, 210, 21000, 195, 3.2),
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def test_epw_summary_and_day(tmp_path):
    path = tmp_path / "weather.epw"
    _write_epw(path)
    epw = load_epw(str(path))
    summary = extract_epw_summary(epw)
    assert summary["location"]["city"] == "Test City"
    assert summary["data"]["hourly_row_count"] == 6
    assert summary["climate"]["annual_avg_temp_c"] == 14.666666666666666
    assert day_summary(epw, "01-02")["avg_dry_bulb_c"] == 21.0


def test_similar_weather_days(tmp_path):
    path = tmp_path / "weather.epw"
    _write_epw(path)
    epw = load_epw(str(path))
    similar = similar_weather_days(epw, target_date="01-01", top_k=1)
    assert similar[0]["date"] == "01-03"


def test_merge_epw_into_building_summary(tmp_path):
    path = tmp_path / "weather.epw"
    _write_epw(path)
    epw_summary = extract_epw_summary(load_epw(str(path)))
    merged = merge_epw_into_building_summary(
        {"climate": {}, "llm_features": {}, "warnings": ["Climate features are null because no EPW/weather input is provided."]},
        epw_summary,
    )
    assert merged["climate"]["annual_avg_temp_c"] == epw_summary["climate"]["annual_avg_temp_c"]
    assert "Climate features are null because no EPW/weather input is provided." not in merged["warnings"]
