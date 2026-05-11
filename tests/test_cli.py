import json

from idf_feature_extractor.cli import main
from tests.test_epw import _write_epw


def test_cli_prints_json_to_stdout(tmp_path, capsys):
    path = tmp_path / "model.epJSON"
    path.write_text(
        json.dumps(
            {
                "Version": {"Version 1": {"version_identifier": "24.2"}},
                "Building": {"Tiny Office": {"north_axis": 0, "terrain": "City"}},
                "Zone": {"Zone A": {"floor_area": 10}},
            }
        ),
        encoding="utf-8",
    )
    assert main([str(path)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["building"]["name"] == "Tiny Office"


def test_cli_only_zone_outputs_plaintext(tmp_path, capsys):
    path = tmp_path / "model.epJSON"
    path.write_text(json.dumps({"Zone": {"Zone A": {}, "Zone B": {}}}), encoding="utf-8")
    assert main([str(path), "--only-zone"]) == 0
    assert capsys.readouterr().out.splitlines() == ["Zone A", "Zone B"]


def test_cli_zone_filters_zones(tmp_path, capsys):
    path = tmp_path / "model.epJSON"
    path.write_text(json.dumps({"Zone": {"Zone A": {"floor_area": 10}, "Zone B": {"floor_area": 20}}}), encoding="utf-8")
    assert main([str(path), "-zone", "Zone B"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert [zone["name"] for zone in output["zones"]] == ["Zone B"]


def test_cli_llm_outputs_compact_global_payload(tmp_path, capsys):
    path = tmp_path / "model.epJSON"
    path.write_text(
        json.dumps(
            {
                "Building": {"Tiny Office": {"terrain": "City"}},
                "Zone": {"Zone A": {"floor_area": 10}},
            }
        ),
        encoding="utf-8",
    )
    assert main([str(path), "--llm"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert set(output) == {"building", "features", "zones_summary", "warnings"}
    assert output["building"]["name"] == "Tiny Office"
    assert "zones" not in output


def test_cli_compact_outputs_short_zone_records(tmp_path, capsys):
    path = tmp_path / "model.epJSON"
    path.write_text(json.dumps({"Zone": {"Zone A": {"floor_area": 10}}}), encoding="utf-8")
    assert main([str(path), "--compact"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert "features" in output
    assert output["zones"][0]["name"] == "Zone A"
    assert "volume_m3" not in output["zones"][0]


def test_cli_zones_summary_outputs_aggregate_only(tmp_path, capsys):
    path = tmp_path / "model.epJSON"
    path.write_text(json.dumps({"Zone": {"Zone A": {"floor_area": 10}, "Zone B": {"floor_area": 20}}}), encoding="utf-8")
    assert main([str(path), "--zones-summary"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["count"] == 2
    assert "zones" not in output


def test_cli_epw_only_outputs_weather_summary(tmp_path, capsys):
    epw = tmp_path / "weather.epw"
    _write_epw(epw)
    assert main(["--epw", str(epw)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["location"]["city"] == "Test City"
    assert output["climate"]["annual_avg_temp_c"] == 14.666666666666666


def test_cli_epw_date_outputs_day_summary(tmp_path, capsys):
    epw = tmp_path / "weather.epw"
    _write_epw(epw)
    assert main(["--epw", str(epw), "--epw-date", "01-02"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["day"]["date"] == "01-02"


def test_cli_similar_weather_days(tmp_path, capsys):
    epw = tmp_path / "weather.epw"
    _write_epw(epw)
    assert main(["--epw", str(epw), "--similar-date", "01-01", "--top-k", "1"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["similar_days"][0]["date"] == "01-03"
