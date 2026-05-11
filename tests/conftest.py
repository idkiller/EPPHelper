from __future__ import annotations

import pytest


class Obj:
    def __init__(self, **kwargs):
        self.fieldnames = list(kwargs.keys())
        for key, value in kwargs.items():
            setattr(self, key, value)

    def __getitem__(self, key):
        return getattr(self, key)


class FakeModel:
    def __init__(self, objects):
        self.objects = {key.upper(): value for key, value in objects.items()}


@pytest.fixture
def minimal_model():
    return FakeModel(
        {
            "Version": [Obj(Version_Identifier="24.2")],
            "Building": [Obj(Name="Sample Building", North_Axis="0", Terrain="City")],
            "Zone": [
                Obj(Name="Zone1", Z_Origin="0", Ceiling_Height="3", Volume="300", Floor_Area="100"),
                Obj(Name="Zone2", Z_Origin="3.2", Ceiling_Height="3", Floor_Area="50"),
            ],
            "BuildingSurface:Detailed": [
                Obj(
                    Name="Zone1 Floor",
                    Surface_Type="Floor",
                    Zone_Name="Zone1",
                    Outside_Boundary_Condition="Ground",
                    Number_of_Vertices="4",
                    Vertex_1_Xcoordinate="0",
                    Vertex_1_Ycoordinate="0",
                    Vertex_1_Zcoordinate="0",
                    Vertex_2_Xcoordinate="10",
                    Vertex_2_Ycoordinate="0",
                    Vertex_2_Zcoordinate="0",
                    Vertex_3_Xcoordinate="10",
                    Vertex_3_Ycoordinate="10",
                    Vertex_3_Zcoordinate="0",
                    Vertex_4_Xcoordinate="0",
                    Vertex_4_Ycoordinate="10",
                    Vertex_4_Zcoordinate="0",
                ),
                Obj(
                    Name="North Wall",
                    Surface_Type="Wall",
                    Zone_Name="Zone1",
                    Outside_Boundary_Condition="Outdoors",
                    Number_of_Vertices="4",
                    Vertex_1_Xcoordinate="0",
                    Vertex_1_Ycoordinate="10",
                    Vertex_1_Zcoordinate="0",
                    Vertex_2_Xcoordinate="10",
                    Vertex_2_Ycoordinate="10",
                    Vertex_2_Zcoordinate="0",
                    Vertex_3_Xcoordinate="10",
                    Vertex_3_Ycoordinate="10",
                    Vertex_3_Zcoordinate="3",
                    Vertex_4_Xcoordinate="0",
                    Vertex_4_Ycoordinate="10",
                    Vertex_4_Zcoordinate="3",
                ),
                Obj(
                    Name="Zone1 Roof",
                    Surface_Type="Roof",
                    Zone_Name="Zone1",
                    Outside_Boundary_Condition="Outdoors",
                    Number_of_Vertices="4",
                    Vertex_1_Xcoordinate="0",
                    Vertex_1_Ycoordinate="0",
                    Vertex_1_Zcoordinate="3",
                    Vertex_2_Xcoordinate="10",
                    Vertex_2_Ycoordinate="0",
                    Vertex_2_Zcoordinate="3",
                    Vertex_3_Xcoordinate="10",
                    Vertex_3_Ycoordinate="10",
                    Vertex_3_Zcoordinate="3",
                    Vertex_4_Xcoordinate="0",
                    Vertex_4_Ycoordinate="10",
                    Vertex_4_Zcoordinate="3",
                ),
                Obj(
                    Name="Zone2 Floor",
                    Surface_Type="Floor",
                    Zone_Name="Zone2",
                    Outside_Boundary_Condition="Surface",
                    Number_of_Vertices="4",
                    Vertex_1_Xcoordinate="0",
                    Vertex_1_Ycoordinate="0",
                    Vertex_1_Zcoordinate="3.2",
                    Vertex_2_Xcoordinate="5",
                    Vertex_2_Ycoordinate="0",
                    Vertex_2_Zcoordinate="3.2",
                    Vertex_3_Xcoordinate="5",
                    Vertex_3_Ycoordinate="10",
                    Vertex_3_Zcoordinate="3.2",
                    Vertex_4_Xcoordinate="0",
                    Vertex_4_Ycoordinate="10",
                    Vertex_4_Zcoordinate="3.2",
                ),
            ],
            "FenestrationSurface:Detailed": [
                Obj(
                    Name="North Window",
                    Surface_Type="Window",
                    Building_Surface_Name="North Wall",
                    Multiplier="2",
                    Number_of_Vertices="4",
                    Vertex_1_Xcoordinate="2",
                    Vertex_1_Ycoordinate="10",
                    Vertex_1_Zcoordinate="1",
                    Vertex_2_Xcoordinate="4",
                    Vertex_2_Ycoordinate="10",
                    Vertex_2_Zcoordinate="1",
                    Vertex_3_Xcoordinate="4",
                    Vertex_3_Ycoordinate="10",
                    Vertex_3_Zcoordinate="2",
                    Vertex_4_Xcoordinate="2",
                    Vertex_4_Ycoordinate="10",
                    Vertex_4_Zcoordinate="2",
                )
            ],
            "Construction": [Obj(Name="Exterior Wall", Outside_Layer="Brick", Layer_2="Insulation")],
            "Material": [
                Obj(Name="Brick", Thickness="0.1", Conductivity="0.5"),
                Obj(Name="Insulation", Thickness="0.08", Conductivity="0.04"),
            ],
            "ZoneList": [Obj(Name="All Zones", Zone_1_Name="Zone1", Zone_2_Name="Zone2")],
            "People": [Obj(Name="People", Zone_or_ZoneList_Name="All Zones", Number_of_People_Calculation_Method="People/Area", People_per_Zone_Floor_Area="0.1")],
            "Lights": [Obj(Name="Lights", Zone_or_ZoneList_Name="Zone1", Design_Level_Calculation_Method="Watts/Area", Watts_per_Zone_Floor_Area="9")],
            "ElectricEquipment": [Obj(Name="Equip", Zone_or_ZoneList_Name="Zone1", Design_Level_Calculation_Method="EquipmentLevel", Design_Level="1200")],
            "Schedule:Compact": [
                Obj(Name="Office Occupancy", Schedule_Type_Limits_Name="Fraction", Field_1="Through: 12/31", Field_2="For: Weekdays", Field_3="Until: 08:00", Field_4="0", Field_5="Until: 18:00", Field_6="1"),
                Obj(Name="Heat SP", Schedule_Type_Limits_Name="Temperature", Field_1="20"),
                Obj(Name="Cool SP", Schedule_Type_Limits_Name="Temperature", Field_1="26"),
            ],
            "ThermostatSetpoint:DualSetpoint": [
                Obj(Name="Dual SP", Heating_Setpoint_Temperature_Schedule_Name="Heat SP", Cooling_Setpoint_Temperature_Schedule_Name="Cool SP")
            ],
            "ZoneControl:Thermostat": [
                Obj(Name="Thermostat", Zone_or_ZoneList_Name="All Zones", Control_1_Object_Type="ThermostatSetpoint:DualSetpoint", Control_1_Name="Dual SP")
            ],
            "AirConditioner:VariableRefrigerantFlow": [Obj(Name="VRF")],
            "PlantLoop": [Obj(Name="Plant")],
            "Coil:Cooling:DX:SingleSpeed": [Obj(Name="DX")],
            "Fan:OnOff": [Obj(Name="Fan")],
            "Pump:VariableSpeed": [Obj(Name="Pump")],
        }
    )


@pytest.fixture
def minimal_idf(minimal_model):
    return minimal_model
