from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

from .utils import get_objects, normalize_name, safe_float, safe_get


def extract_vertices(obj: Any) -> list[tuple[float, float, float]]:
    vertex_items = safe_get(obj, "vertices", default=None)
    if isinstance(vertex_items, list):
        vertices_from_list = []
        for vertex in vertex_items:
            if not isinstance(vertex, dict):
                continue
            x = safe_float(vertex.get("vertex_x_coordinate"))
            y = safe_float(vertex.get("vertex_y_coordinate"))
            z = safe_float(vertex.get("vertex_z_coordinate"))
            if x is not None and y is not None and z is not None:
                vertices_from_list.append((x, y, z))
        if vertices_from_list:
            return vertices_from_list

    count = safe_float(safe_get(obj, "Number_of_Vertices"), default=None)
    max_vertices = int(count) if count is not None else 200
    vertices: list[tuple[float, float, float]] = []
    for i in range(1, max_vertices + 1):
        x = safe_float(safe_get(obj, f"Vertex_{i}_Xcoordinate", f"Vertex_{i}_X_coordinate", f"vertex_{i}_x_coordinate"))
        y = safe_float(safe_get(obj, f"Vertex_{i}_Ycoordinate", f"Vertex_{i}_Y_coordinate", f"vertex_{i}_y_coordinate"))
        z = safe_float(safe_get(obj, f"Vertex_{i}_Zcoordinate", f"Vertex_{i}_Z_coordinate", f"vertex_{i}_z_coordinate"))
        if x is None or y is None or z is None:
            if count is not None:
                continue
            break
        vertices.append((x, y, z))
    return vertices


def polygon_area_3d(vertices: list[tuple[float, float, float]]) -> float:
    if len(vertices) < 3:
        return 0.0
    nx = ny = nz = 0.0
    for i, current in enumerate(vertices):
        nxt = vertices[(i + 1) % len(vertices)]
        nx += (current[1] - nxt[1]) * (current[2] + nxt[2])
        ny += (current[2] - nxt[2]) * (current[0] + nxt[0])
        nz += (current[0] - nxt[0]) * (current[1] + nxt[1])
    return 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz)


def surface_normal(vertices: list[tuple[float, float, float]]) -> tuple[float, float, float] | None:
    if len(vertices) < 3:
        return None
    nx = ny = nz = 0.0
    for i, current in enumerate(vertices):
        nxt = vertices[(i + 1) % len(vertices)]
        nx += (current[1] - nxt[1]) * (current[2] + nxt[2])
        ny += (current[2] - nxt[2]) * (current[0] + nxt[0])
        nz += (current[0] - nxt[0]) * (current[1] + nxt[1])
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length == 0:
        return None
    return (nx / length, ny / length, nz / length)


def surface_tilt_deg(normal: tuple[float, float, float] | None) -> float | None:
    if normal is None:
        return None
    z = max(-1.0, min(1.0, normal[2]))
    return math.degrees(math.acos(abs(z)))


def surface_azimuth_deg(normal: tuple[float, float, float] | None) -> float | None:
    if normal is None:
        return None
    x, y, _ = normal
    if abs(x) < 1e-9 and abs(y) < 1e-9:
        return None
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def orientation_from_azimuth(azimuth_deg: float | None) -> str:
    if azimuth_deg is None:
        return "unknown"
    az = azimuth_deg % 360.0
    if az >= 315 or az < 45:
        return "north"
    if az < 135:
        return "east"
    if az < 225:
        return "south"
    if az < 315:
        return "west"
    return "unknown"


def _surface_type(obj: Any) -> str:
    return str(safe_get(obj, "Surface_Type", default="") or "").strip().lower()


def _outside_bc(obj: Any) -> str:
    return str(safe_get(obj, "Outside_Boundary_Condition", default="") or "").strip().lower()


def _group_floor_indices(zone_floor_z: dict[str, float | None], tolerance: float = 0.3) -> dict[str, int | None]:
    pairs = sorted((z, zone) for zone, z in zone_floor_z.items() if z is not None)
    groups: list[list[tuple[float, str]]] = []
    for z, zone in pairs:
        if not groups or abs(z - sum(item[0] for item in groups[-1]) / len(groups[-1])) > tolerance:
            groups.append([(z, zone)])
        else:
            groups[-1].append((z, zone))
    mapping: dict[str, int | None] = {zone: None for zone in zone_floor_z}
    for index, group in enumerate(groups, start=1):
        for _, zone in group:
            mapping[zone] = index
    return mapping


def extract_geometry_features(idf: Any) -> dict[str, Any]:
    zones = get_objects(idf, "Zone")
    surfaces = get_objects(idf, "BuildingSurface:Detailed")
    windows = get_objects(idf, "FenestrationSurface:Detailed")

    surface_index: dict[str, dict[str, Any]] = {}
    floor_area_by_zone: dict[str, float] = defaultdict(float)
    floor_z_by_zone: dict[str, list[float]] = defaultdict(list)
    zone_wall_area: dict[str, float] = defaultdict(float)
    zone_exterior_wall_area: dict[str, float] = defaultdict(float)
    zone_roof_area: dict[str, float] = defaultdict(float)
    zone_window_area: dict[str, float] = defaultdict(float)
    zone_wall_by_orientation: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    zone_window_by_orientation: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    wall_area = roof_area = floor_area = 0.0
    exterior_wall_area = 0.0
    wall_area_by_orientation: dict[str, float] = defaultdict(float)

    for surface in surfaces:
        name = safe_get(surface, "Name", default="")
        stype = _surface_type(surface)
        zone_name = safe_get(surface, "Zone_Name", default="")
        vertices = extract_vertices(surface)
        area = polygon_area_3d(vertices)
        normal = surface_normal(vertices)
        orientation = orientation_from_azimuth(surface_azimuth_deg(normal))
        is_exterior_wall = stype == "wall" and _outside_bc(surface) == "outdoors"

        surface_index[normalize_name(name)] = {
            "name": name,
            "surface_type": stype,
            "zone_name": zone_name,
            "construction_name": safe_get(surface, "Construction_Name", default=None),
            "area_m2": area,
            "is_exterior_wall": is_exterior_wall,
            "orientation": orientation,
        }

        zkey = normalize_name(zone_name)
        if is_exterior_wall:
            wall_area += area
            exterior_wall_area += area
            wall_area_by_orientation[orientation] += area
            if zone_name:
                zone_wall_area[zkey] += area
                zone_exterior_wall_area[zkey] += area
                zone_wall_by_orientation[zkey][orientation] += area
        elif stype == "wall":
            wall_area += area
            if zone_name:
                zone_wall_area[zkey] += area
        elif stype in {"roof", "ceiling"}:
            roof_area += area
            if zone_name:
                zone_roof_area[zkey] += area
        elif stype == "floor":
            floor_area += area
            if zone_name:
                floor_area_by_zone[normalize_name(zone_name)] += area
                if vertices:
                    floor_z_by_zone[normalize_name(zone_name)].append(min(v[2] for v in vertices))

    window_area = 0.0
    window_area_by_orientation: dict[str, float] = defaultdict(float)
    parent_surface_index: dict[str, str] = {}
    window_index: dict[str, dict[str, Any]] = {}
    for window in windows:
        parent = safe_get(window, "Building_Surface_Name", default="")
        parent_data = surface_index.get(normalize_name(parent))
        if not parent_data or not parent_data.get("is_exterior_wall"):
            continue
        area = polygon_area_3d(extract_vertices(window))
        multiplier = safe_float(safe_get(window, "Multiplier"), default=1.0) or 1.0
        area *= multiplier
        orientation = parent_data.get("orientation", "unknown")
        parent_zone = normalize_name(parent_data.get("zone_name"))
        window_area += area
        window_area_by_orientation[orientation] += area
        window_index[normalize_name(safe_get(window, "Name", default=""))] = {
            "name": safe_get(window, "Name", default=""),
            "construction_name": safe_get(window, "Construction_Name", default=None),
            "area_m2": area,
            "parent_surface_name": parent,
            "zone_name": parent_data.get("zone_name"),
            "orientation": orientation,
        }
        if parent_zone:
            zone_window_area[parent_zone] += area
            zone_window_by_orientation[parent_zone][orientation] += area
        parent_surface_index[normalize_name(safe_get(window, "Name", default=""))] = normalize_name(parent)

    zone_floor_z: dict[str, float | None] = {}
    for zone in zones:
        zname = normalize_name(safe_get(zone, "Name", default=""))
        z_values = floor_z_by_zone.get(zname, [])
        zone_floor_z[zname] = min(z_values) if z_values else safe_float(safe_get(zone, "Z_Origin"))
    floor_indices = _group_floor_indices(zone_floor_z)

    zone_items: list[dict[str, Any]] = []
    total_zone_floor_area = 0.0
    conditioned_area = 0.0
    for zone in zones:
        name = safe_get(zone, "Name", default="")
        zkey = normalize_name(name)
        z_floor_area = safe_float(safe_get(zone, "Floor_Area"))
        if z_floor_area is None:
            z_floor_area = floor_area_by_zone.get(zkey) or None
        volume = safe_float(safe_get(zone, "Volume"))
        if volume is None and z_floor_area is not None:
            ceiling_height = safe_float(safe_get(zone, "Ceiling_Height"))
            if ceiling_height is not None:
                volume = z_floor_area * ceiling_height
        z_min = zone_floor_z.get(zkey)
        z_max = None
        if z_min is not None:
            ceiling_height = safe_float(safe_get(zone, "Ceiling_Height"))
            z_max = z_min + ceiling_height if ceiling_height is not None else None
        is_conditioned = None
        if z_floor_area is not None:
            total_zone_floor_area += z_floor_area
            conditioned_area += z_floor_area
        zone_wwr = (zone_window_area.get(zkey, 0.0) / zone_exterior_wall_area.get(zkey, 0.0)) if zone_exterior_wall_area.get(zkey) else None
        by_orientation = {}
        for orientation in ["north", "east", "south", "west"]:
            denom = zone_wall_by_orientation[zkey].get(orientation, 0.0)
            by_orientation[orientation] = (zone_window_by_orientation[zkey].get(orientation, 0.0) / denom) if denom else None
        dominant_orientation = _dominant_orientation(zone_window_by_orientation[zkey], zone_wall_by_orientation[zkey])
        zone_items.append(
            {
                "name": name,
                "floor_area_m2": z_floor_area,
                "zone_floor_area": z_floor_area,
                "volume_m3": volume,
                "z_min": z_min,
                "z_max": z_max,
                "estimated_floor_index": floor_indices.get(zkey),
                "zone_floor_index": floor_indices.get(zkey),
                "is_conditioned": is_conditioned,
                "conditioned_or_not": is_conditioned,
                "wall_area_m2": zone_wall_area.get(zkey) or None,
                "exterior_wall_area_m2": zone_exterior_wall_area.get(zkey) or None,
                "roof_area_m2": zone_roof_area.get(zkey) or None,
                "window_area_m2": zone_window_area.get(zkey) or None,
                "wwr": zone_wwr,
                "zone_wwr": zone_wwr,
                "wwr_by_orientation": by_orientation,
                "zone_orientation": dominant_orientation,
                "perimeter_or_interior": "perimeter" if zone_exterior_wall_area.get(zkey, 0.0) > 0 else "interior",
                "zone_peak_solar_exposure": _zone_peak_solar_exposure(by_orientation),
            }
        )

    wwr_by_orientation = {}
    for orientation in ["north", "east", "south", "west"]:
        denom = wall_area_by_orientation.get(orientation, 0.0)
        wwr_by_orientation[orientation] = (window_area_by_orientation.get(orientation, 0.0) / denom) if denom else None

    return {
        "geometry": {
            "zone_count": len(zones),
            "floor_count_estimated": len({v for v in floor_indices.values() if v is not None}) or None,
            "total_floor_area_m2": total_zone_floor_area or floor_area or None,
            "conditioned_floor_area_m2": conditioned_area or None,
            "wall_area_m2": wall_area or None,
            "exterior_wall_area_m2": exterior_wall_area or None,
            "roof_area_m2": roof_area or None,
            "floor_area_m2": floor_area or None,
            "window_area_m2": window_area or None,
            "wwr": (window_area / exterior_wall_area) if exterior_wall_area else None,
            "wwr_by_orientation": wwr_by_orientation,
            "north_wwr": wwr_by_orientation.get("north"),
            "east_wwr": wwr_by_orientation.get("east"),
            "south_wwr": wwr_by_orientation.get("south"),
            "west_wwr": wwr_by_orientation.get("west"),
        },
        "zones": zone_items,
        "_surface_index": surface_index,
        "_window_index": window_index,
        "_parent_surface_index": parent_surface_index,
        "_zone_floor_areas": {normalize_name(item["name"]): item["floor_area_m2"] for item in zone_items},
    }


def _dominant_orientation(
    window_by_orientation: dict[str, float], wall_by_orientation: dict[str, float]
) -> str | None:
    source = window_by_orientation if any(window_by_orientation.values()) else wall_by_orientation
    if not source:
        return None
    orientation, area = max(source.items(), key=lambda item: item[1])
    return orientation if area > 0 else None


def _zone_peak_solar_exposure(wwr_by_orientation: dict[str, float | None]) -> str:
    west = wwr_by_orientation.get("west") or 0.0
    south = wwr_by_orientation.get("south") or 0.0
    east = wwr_by_orientation.get("east") or 0.0
    if west >= 0.4 or (west >= 0.25 and west >= south and west >= east):
        return "high"
    if west >= 0.15 or south >= 0.3 or east >= 0.3:
        return "medium"
    return "low"
