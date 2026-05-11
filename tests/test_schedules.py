from idf_feature_extractor.schedules import extract_schedule_summary
from idf_feature_extractor.thermostats import extract_thermostat_features


def test_schedule_compact_rough_summary(minimal_idf):
    result = extract_schedule_summary(minimal_idf)
    assert result["schedules"]["count"] == 3
    office = result["schedules"]["summary"]["Office Occupancy"]
    assert office["min"] == 0.0
    assert office["max"] == 1.0
    assert office["rough_avg"] == 0.5
    assert result["warnings"]


def test_thermostat_setpoint_schedule_matching(minimal_idf):
    schedules = extract_schedule_summary(minimal_idf)["schedules"]
    result = extract_thermostat_features(minimal_idf, schedules)
    assert result["thermostats"]["controlled_zone_count"] == 2
    assert result["thermostats"]["heating_setpoint_avg_c"] == 20.0
    assert result["thermostats"]["cooling_setpoint_avg_c"] == 26.0
