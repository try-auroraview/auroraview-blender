"""Main-thread Blender NeoGrid City procedural showcase controller."""

from __future__ import annotations

import base64
import math
import re
import tempfile
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

from auroraview_blender.runtime import require_main_thread

SHOWCASE_OBJECTS = (
    "NeoGridBuildings",
    "NeoGridSkybridges",
    "WetStreetDeck",
    "NexusCrownRing_Outer",
    "NexusCrownRing_Inner",
)

ZONES = ("avenue", "midrise", "megatower", "spire", "reactor")
_SLUG_RE = re.compile(r"^[A-Za-z0-9_-]{1,48}$")
_CHOREO_STEPS = {
    "act1_twin_arcology",
    "act2_agent_blade_amber",
    "act3_citadel_emerald",
    "act4_render_reveal",
    "render_close",
}

WEATHERS: dict[str, dict[str, Any]] = {
    "cyber_rain": {
        "name": "Cyber Rain",
        "world_bg": [0.008, 0.014, 0.03],
        "neon_primary": [0.0, 0.92, 1.0],
        "neon_secondary": [1.0, 0.16, 0.56],
        "key_color": [0.35, 0.72, 1.0],
        "key_az": -42.0,
        "key_el": 48.0,
        "rim_color": [1.0, 0.22, 0.62],
        "rim_az": 138.0,
        "rim_el": 34.0,
        "wetness": 0.93,
    },
    "blade_amber": {
        "name": "2049 Blade Amber",
        "world_bg": [0.042, 0.016, 0.004],
        "neon_primary": [1.0, 0.65, 0.08],
        "neon_secondary": [1.0, 0.28, 0.04],
        "key_color": [1.0, 0.52, 0.12],
        "key_az": -68.0,
        "key_el": 16.0,
        "rim_color": [1.0, 0.76, 0.32],
        "rim_az": 116.0,
        "rim_el": 28.0,
        "wetness": 0.68,
    },
    "emerald_matrix": {
        "name": "Bio-Emerald Matrix",
        "world_bg": [0.004, 0.022, 0.016],
        "neon_primary": [0.0, 1.0, 0.62],
        "neon_secondary": [0.18, 0.78, 1.0],
        "key_color": [0.35, 1.0, 0.78],
        "key_az": 38.0,
        "key_el": 52.0,
        "rim_color": [0.12, 0.68, 1.0],
        "rim_az": -140.0,
        "rim_el": 36.0,
        "wetness": 0.88,
    },
    "crimson_alert": {
        "name": "Crimson Sector Alert",
        "world_bg": [0.032, 0.005, 0.009],
        "neon_primary": [1.0, 0.12, 0.24],
        "neon_secondary": [1.0, 0.62, 0.06],
        "key_color": [1.0, 0.24, 0.3],
        "key_az": -28.0,
        "key_el": 44.0,
        "rim_color": [1.0, 0.72, 0.18],
        "rim_az": 152.0,
        "rim_el": 30.0,
        "wetness": 0.90,
    },
}

CAMERA_SHOTS: dict[str, dict[str, Any]] = {
    "wide_skyline": {
        "name": "Wide Orbit",
        "radius": 23.5,
        "z_start": 13.8,
        "z_end": 15.2,
        "target": (0.0, 0.0, 4.6),
        "lens": 26.0,
        "mode": "orbit",
    },
    "canyon_street": {
        "name": "Street Canyon",
        "start": (0.0, -14.2, 2.05),
        "end": (0.0, -9.8, 2.55),
        "target": (0.0, 2.2, 4.6),
        "lens": 26.0,
        "mode": "dolly",
    },
    "spire_crown": {
        "name": "Spire Crown",
        "radius": 8.4,
        "z_start": 8.2,
        "z_end": 8.8,
        "target": (0.0, 0.0, 5.8),
        "lens": 48.0,
        "mode": "orbit",
    },
    "top_blueprint": {
        "name": "Top Grid",
        "start": (11.2, -11.2, 19.2),
        "end": (9.8, -12.4, 19.2),
        "target": (0.0, 0.0, 1.5),
        "lens": 35.0,
        "mode": "dolly",
    },
}


def _blueprint_grid(name: str) -> list[list[dict[str, Any]]]:
    """Build deterministic 6x6 district parcels for the given blueprint preset."""
    grid: list[list[dict[str, Any]]] = []
    for r in range(6):
        row: list[dict[str, Any]] = []
        for c in range(6):
            if name == "neo_tokyo":
                if c == 2 or r == 3:
                    cell = {"zone": "avenue", "floors": 0, "accent": 0}
                elif (r, c) in {(2, 3), (1, 3)}:
                    cell = {"zone": "spire", "floors": 78, "accent": 0}
                elif (r, c) in {(1, 1), (4, 4), (4, 1)}:
                    cell = {"zone": "megatower", "floors": 56 + (r + c) * 2, "accent": 1}
                elif (r, c) == (2, 0):
                    cell = {"zone": "reactor", "floors": 24, "accent": 0}
                else:
                    cell = {"zone": "midrise", "floors": 22 + ((r * 7 + c * 5) % 20), "accent": 1}
            elif name == "twin_arcology":
                if c in {2, 3} and r in {1, 4}:
                    cell = {"zone": "spire", "floors": 88, "accent": 0 if r == 1 else 1}
                elif r in {2, 3} and c not in {1, 4}:
                    cell = {"zone": "avenue", "floors": 0, "accent": 0}
                elif c in {1, 4}:
                    cell = {"zone": "megatower", "floors": 60 + r * 3, "accent": 1}
                elif (r + c) % 4 == 0:
                    cell = {"zone": "reactor", "floors": 28, "accent": 0}
                else:
                    cell = {"zone": "midrise", "floors": 26 + ((r * 3 + c * 7) % 18), "accent": 1}
            elif name == "citadel_ring":
                dist = max(abs(r - 2.5), abs(c - 2.5))
                if dist < 1.0:
                    cell = {"zone": "spire", "floors": 92, "accent": 0}
                elif dist < 1.6 and (r == 2 or c == 3):
                    cell = {"zone": "avenue", "floors": 0, "accent": 0}
                elif dist > 2.2:
                    cell = {"zone": "megatower", "floors": 48 + ((r + c) % 16), "accent": 1}
                elif (r, c) in {(0, 2), (5, 3)}:
                    cell = {"zone": "reactor", "floors": 26, "accent": 0}
                else:
                    cell = {"zone": "midrise", "floors": 20 + ((r * 5 + c) % 16), "accent": 1}
            else:  # harbor_megablock
                if r >= 4:
                    cell = {"zone": "avenue", "floors": 0, "accent": 0}
                elif c in {1, 4} and r in {1, 2}:
                    cell = {"zone": "spire", "floors": 82, "accent": 0}
                elif c == 2:
                    cell = {"zone": "avenue", "floors": 0, "accent": 0}
                elif r in {0, 1}:
                    cell = {"zone": "megatower", "floors": 54 + c * 4, "accent": 1}
                else:
                    cell = {"zone": "midrise", "floors": 24 + c * 3, "accent": 1}
            row.append({"row": r, "col": c, **cell})
        grid.append(row)
    return grid


BLUEPRINTS: dict[str, dict[str, Any]] = {
    "neo_tokyo": {"name": "Neo-Tokyo Core", "height_scale": 1.0, "skybridges": 4},
    "twin_arcology": {"name": "Twin Arcology", "height_scale": 1.18, "skybridges": 6},
    "citadel_ring": {"name": "Citadel Ring", "height_scale": 1.35, "skybridges": 7},
    "harbor_megablock": {"name": "Harbor Megablock", "height_scale": 0.95, "skybridges": 3},
}


def _set_socket(node: Any, name: str, value: Any) -> None:
    sock = node.inputs.get(name) if hasattr(node.inputs, "get") else None
    if sock is None:
        for candidate in getattr(node, "inputs", ()):
            if getattr(candidate, "name", None) == name:
                sock = candidate
                break
    if sock is not None:
        sock.default_value = value


def _look_at(obj: Any, target: tuple[float, float, float]) -> None:
    from mathutils import Vector

    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def _sphere_pos(
    center: tuple[float, float, float], radius: float, az_deg: float, el_deg: float
) -> tuple[float, float, float]:
    az = math.radians(az_deg)
    el = math.radians(max(5.0, min(85.0, el_deg)))
    horizontal = radius * math.cos(el)
    return (
        center[0] + horizontal * math.sin(az),
        center[1] - horizontal * math.cos(az),
        center[2] + radius * math.sin(el),
    )


class ShowcaseController:
    """Thread-checked procedural cyberpunk city architect for Blender 5.1 EEVEE."""

    def __init__(self, bpy: Any, *, output_dir: Path | str | None = None) -> None:
        self.bpy = bpy
        self.output_dir = Path(output_dir).resolve() if output_dir is not None else None
        if self.output_dir is not None:
            self.output_dir.mkdir(parents=True, exist_ok=True)

        self.revision = 0
        self.blueprint = "neo_tokyo"
        self.weather = "cyber_rain"
        self.camera_shot_name = "wide_skyline"
        self.height_scale = 1.0
        self.density = 1.0
        self.skybridge_count = 4
        self.neon_boost = 11.0
        self.street_wetness = WEATHERS["cyber_rain"]["wetness"]
        self.grid = _blueprint_grid("neo_tokyo")
        self.metrics = {"buildings": 0, "skybridges": 0, "peak_floors": 78, "mesh_polys": 0}
        self._recompute_metrics()

        self.playing = False
        self.recording_active = False
        self.recording_frames = 0
        self.recording_dir: Path | None = None
        self._recording_step = 2
        self._recording_max = 360

        self.render_previews = 0
        self.graph_edits = 0
        self.agent_turns = 0
        self.floating_core_verified = False
        self._activity: deque[dict[str, Any]] = deque(maxlen=24)
        self._listeners: dict[str, list[Callable[[Any], None]]] = {}
        self._stage_ready = False

    def subscribe(self, event: str, callback: Callable[[Any], None]) -> Callable[[], None]:
        """Register a synchronous event listener matching auroraview_mcp.ToolSet."""
        require_main_thread()
        bucket = self._listeners.setdefault(event, [])
        bucket.append(callback)

        def unsubscribe() -> None:
            require_main_thread()
            if event in self._listeners and callback in self._listeners[event]:
                self._listeners[event].remove(callback)

        return unsubscribe

    def emit(self, event: str, payload: Any) -> None:
        for callback in list(self._listeners.get(event, ())):
            try:
                callback(payload)
            except Exception:
                pass

    def _record(self, source: str, action: str, detail: str) -> None:
        self._activity.appendleft(
            {"rev": self.revision, "source": source, "action": action, "detail": detail}
        )
        self.emit("showcase.activity", list(self._activity))

    def _recompute_metrics(self) -> tuple[float, float, int]:
        buildings = 0
        peak_floors = 0
        peak_rc = (2, 3)
        for row in self.grid:
            for cell in row:
                if cell["zone"] == "avenue" or cell["floors"] <= 0:
                    continue
                buildings += 1
                scaled = round(cell["floors"] * self.height_scale)
                if scaled > peak_floors:
                    peak_floors = scaled
                    peak_rc = (cell["row"], cell["col"])
        self.metrics["buildings"] = buildings
        self.metrics["skybridges"] = self.skybridge_count if buildings >= 4 else 0
        self.metrics["peak_floors"] = peak_floors
        px = (peak_rc[1] - 2.5) * 3.1
        py = (2.5 - peak_rc[0]) * 3.1
        return px, py, peak_floors

    def _ensure_material(
        self,
        name: str,
        *,
        base_color: tuple[float, float, float],
        metallic: float,
        roughness: float,
        emission_color: tuple[float, float, float] = (0.0, 0.0, 0.0),
        emission_strength: float = 0.0,
    ) -> Any:
        bpy = self.bpy
        mat = bpy.data.materials.get(name) if hasattr(bpy.data.materials, "get") else None
        if mat is None and hasattr(bpy.data.materials, "new"):
            mat = bpy.data.materials.new(name=name)
        if mat is None:
            return None
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            bsdf = nodes.new("ShaderNodeBsdfPrincipled")
        _set_socket(bsdf, "Base Color", (*base_color, 1.0))
        _set_socket(bsdf, "Metallic", metallic)
        _set_socket(bsdf, "Roughness", roughness)
        _set_socket(bsdf, "Coat Weight", 0.65)
        _set_socket(bsdf, "Emission Color", (*emission_color, 1.0))
        _set_socket(bsdf, "Emission Strength", emission_strength)
        return mat

    def _has_real_bmesh(self) -> bool:
        try:
            import bmesh  # noqa: F401

            return hasattr(self.bpy, "data") and hasattr(self.bpy.data, "meshes")
        except ImportError:
            return False

    def _get_or_create_mesh_obj(self, name: str, materials: list[Any]) -> Any:
        bpy = self.bpy
        scene = bpy.context.scene
        obj = scene.objects.get(name)
        if obj is None:
            mesh = bpy.data.meshes.new(f"{name}_Mesh")
            obj = bpy.data.objects.new(name, mesh)
            scene.collection.objects.link(obj)
        obj.data.materials.clear()
        for mat in materials:
            if mat is not None:
                obj.data.materials.append(mat)
        return obj

    def _rebuild_city_geometry(self) -> None:
        peak_x, peak_y, peak_floors = self._recompute_metrics()
        if not self._has_real_bmesh():
            return

        import bmesh
        from mathutils import Matrix

        mat_hull = self._ensure_material(
            "AV_City_Hull",
            base_color=(0.025, 0.03, 0.045),
            metallic=0.88,
            roughness=0.22,
        )
        w = WEATHERS[self.weather]
        p_col = tuple(w["neon_primary"])
        s_col = tuple(w["neon_secondary"])
        mat_neon1 = self._ensure_material(
            "AV_Neon_Primary",
            base_color=p_col,
            metallic=0.1,
            roughness=0.15,
            emission_color=p_col,
            emission_strength=self.neon_boost,
        )
        mat_neon2 = self._ensure_material(
            "AV_Neon_Secondary",
            base_color=s_col,
            metallic=0.1,
            roughness=0.15,
            emission_color=s_col,
            emission_strength=self.neon_boost * 0.9,
        )
        mat_street = self._ensure_material(
            "AV_Wet_Street",
            base_color=(0.014, 0.017, 0.024),
            metallic=0.65,
            roughness=max(0.03, 1.0 - self.street_wetness),
        )

        # Build main cyberpunk skyscraper towers in a single fast bmesh pass.
        bm = bmesh.new()
        pitch = 3.1
        occupied: list[tuple[int, int, float, float, float, int]] = []

        def add_box(
            cx: float, cy: float, z0: float, sx: float, sy: float, sz: float, mat_idx: int
        ) -> None:
            ret = bmesh.ops.create_cube(bm, size=1.0)
            verts = ret["verts"]
            xf = Matrix.Translation((cx, cy, z0 + sz * 0.5)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
            bmesh.ops.transform(bm, matrix=xf, verts=verts)
            for v in verts:
                for face in v.link_faces:
                    face.material_index = mat_idx

        for row in self.grid:
            for cell in row:
                if cell["zone"] == "avenue" or cell["floors"] <= 0:
                    continue
                r, c = cell["row"], cell["col"]
                cx = (c - 2.5) * pitch
                cy = (2.5 - r) * pitch
                total_h = max(0.8, cell["floors"] * 0.11 * self.height_scale)
                accent = 1 if cell["accent"] == 0 else 2
                w_scale = max(0.65, min(1.05, 0.85 * self.density))
                base_w = 2.15 * w_scale

                # Stepped tiers
                if cell["zone"] in {"spire", "megatower"}:
                    t1 = total_h * 0.52
                    t2 = total_h * 0.33
                    t3 = total_h * 0.15
                    add_box(cx, cy, 0.0, base_w, base_w, t1, 0)
                    add_box(cx, cy, t1, base_w * 0.72, base_w * 0.72, t2, 0)
                    add_box(cx, cy, t1 + t2, base_w * 0.44, base_w * 0.44, t3, 0)
                    # Horizontal neon crown/tier separator rings
                    add_box(cx, cy, t1 - 0.06, base_w * 1.04, base_w * 1.04, 0.09, accent)
                    add_box(cx, cy, t1 + t2 - 0.05, base_w * 0.76, base_w * 0.76, 0.08, 3 - accent)
                    # Vertical neon beacon spine & rooftop antenna
                    add_box(cx + base_w * 0.48, cy, 0.0, 0.11, 0.18, t1 * 0.96, accent)
                    add_box(
                        cx,
                        cy,
                        total_h,
                        0.10,
                        0.10,
                        1.35 if cell["zone"] == "spire" else 0.7,
                        accent,
                    )
                elif cell["zone"] == "reactor":
                    add_box(cx, cy, 0.0, base_w * 0.95, base_w * 0.95, total_h * 0.65, 0)
                    add_box(cx, cy, total_h * 0.65, base_w * 0.65, base_w * 0.65, 0.25, 1)
                else:
                    add_box(cx, cy, 0.0, base_w * 0.92, base_w * 0.92, total_h, 0)
                    add_box(cx, cy, total_h * 0.62, base_w * 0.96, base_w * 0.96, 0.08, accent)
                    add_box(cx, cy, total_h * 0.92, base_w * 0.94, base_w * 0.94, 0.08, accent)

                occupied.append((r, c, cx, cy, total_h, accent))

        city_obj = self._get_or_create_mesh_obj(
            "NeoGridBuildings", [mat_hull, mat_neon1, mat_neon2]
        )
        bm.to_mesh(city_obj.data)
        self.metrics["mesh_polys"] = len(city_obj.data.polygons)
        bm.free()

        # Elevated Skybridges connecting tall neighboring buildings
        bm_br = bmesh.new()
        tall = sorted(occupied, key=lambda item: item[4], reverse=True)
        bridges_built = 0
        seen_pairs: set[tuple[int, int, int, int]] = set()
        for i, a in enumerate(tall):
            if bridges_built >= self.skybridge_count:
                break
            for b in tall[i + 1 :]:
                if bridges_built >= self.skybridge_count:
                    break
                dr, dc = abs(a[0] - b[0]), abs(a[1] - b[1])
                if dr + dc != 1:
                    continue
                key = (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))
                if key in seen_pairs:
                    continue
                seen_pairs.add(key)
                mid_x = (a[2] + b[2]) * 0.5
                mid_y = (a[3] + b[3]) * 0.5
                z_br = min(a[4], b[4]) * 0.56
                sx = pitch * 0.92 if dc == 1 else 0.36
                sy = pitch * 0.92 if dr == 1 else 0.36
                ret = bmesh.ops.create_cube(bm_br, size=1.0)
                verts = ret["verts"]
                xf = Matrix.Translation((mid_x, mid_y, z_br)) @ Matrix.Diagonal((sx, sy, 0.16, 1.0))
                bmesh.ops.transform(bm_br, matrix=xf, verts=verts)
                for v in verts:
                    for face in v.link_faces:
                        face.material_index = 1 if bridges_built % 2 == 0 else 0
                bridges_built += 1

        br_obj = self._get_or_create_mesh_obj("NeoGridSkybridges", [mat_neon1, mat_neon2])
        bm_br.to_mesh(br_obj.data)
        bm_br.free()

        # Update Street & Hologram Ring positions over tallest spire
        street = self.bpy.context.scene.objects.get("WetStreetDeck")
        if street is not None and street.data.materials:
            _ = mat_street
        ring_z = max(2.0, peak_floors * 0.11 + 0.65)
        for ring_name in ("NexusCrownRing_Outer", "NexusCrownRing_Inner"):
            ring = self.bpy.context.scene.objects.get(ring_name)
            if ring is not None:
                ring.location = (peak_x, peak_y, ring_z)

    def _apply_weather_to_scene(self) -> None:
        w = WEATHERS[self.weather]
        scene = self.bpy.context.scene
        world = getattr(scene, "world", None)
        if world is not None and getattr(world, "use_nodes", False) and world.node_tree:
            bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
            if bg is not None:
                _set_socket(bg, "Color", (*w["world_bg"], 1.0))

        p_col = tuple(w["neon_primary"])
        s_col = tuple(w["neon_secondary"])
        self._ensure_material(
            "AV_Neon_Primary",
            base_color=p_col,
            metallic=0.1,
            roughness=0.15,
            emission_color=p_col,
            emission_strength=self.neon_boost,
        )
        self._ensure_material(
            "AV_Neon_Secondary",
            base_color=s_col,
            metallic=0.1,
            roughness=0.15,
            emission_color=s_col,
            emission_strength=self.neon_boost * 0.9,
        )
        self._ensure_material(
            "AV_Wet_Street",
            base_color=(0.014, 0.017, 0.024),
            metallic=0.65,
            roughness=max(0.03, 1.0 - self.street_wetness),
        )

        specs = {
            "KeySun": (24.0, w["key_az"], w["key_el"], tuple(w["key_color"])),
            "RimNeon": (22.0, w["rim_az"], w["rim_el"], tuple(w["rim_color"])),
        }
        for lname, (rad, az, el, col) in specs.items():
            lobj = scene.objects.get(lname)
            if lobj is None:
                continue
            lobj.location = _sphere_pos((0.0, 0.0, 2.0), rad, az, el)
            try:
                _look_at(lobj, (0.0, 0.0, 2.0))
            except ImportError:
                pass
            if getattr(lobj, "data", None) is not None:
                lobj.data.color = col

    def _apply_camera_shot(self) -> None:
        scene = self.bpy.context.scene
        cam = getattr(scene, "camera", None)
        if cam is None:
            return
        spec = CAMERA_SHOTS[self.camera_shot_name]
        if getattr(cam, "data", None) is not None and hasattr(cam.data, "lens"):
            cam.data.lens = spec["lens"]
        if hasattr(cam, "animation_data_clear"):
            cam.animation_data_clear()
        target = spec["target"]
        scene_objs = getattr(scene, "objects", None)
        target_obj = scene_objs.get("DirectorCamTarget") if hasattr(scene_objs, "get") else None
        if target_obj is not None:
            target_obj.location = target
            cam.rotation_euler = (0.0, 0.0, 0.0)
        for frame in (1, 31, 61, 91, 121, 151, 181, 211, 240):
            frac = (frame - 1) / 239.0
            if spec["mode"] == "orbit":
                ang = math.radians(-130.0 + frac * 360.0)
                r = spec["radius"]
                z = spec["z_start"] + (spec["z_end"] - spec["z_start"]) * math.sin(frac * math.pi)
                cam.location = (r * math.cos(ang), r * math.sin(ang), z)
            else:
                s, e = spec["start"], spec["end"]
                cam.location = (
                    s[0] + (e[0] - s[0]) * frac,
                    s[1] + (e[1] - s[1]) * frac,
                    s[2] + (e[2] - s[2]) * frac,
                )
            if target_obj is None:
                try:
                    _look_at(cam, target)
                except ImportError:
                    pass
            if hasattr(cam, "keyframe_insert"):
                cam.keyframe_insert(data_path="location", frame=frame)
                if target_obj is None:
                    cam.keyframe_insert(data_path="rotation_euler", frame=frame)

    def _configure_viewports(self) -> None:
        wm = getattr(self.bpy.context, "window_manager", None)
        if wm is None or not getattr(wm, "windows", None):
            return
        for window in wm.windows:
            for area in window.screen.areas:
                if area.type != "VIEW_3D":
                    continue
                for space in area.spaces:
                    if space.type != "VIEW_3D":
                        continue
                    space.shading.type = "RENDERED"
                    if hasattr(space, "overlay"):
                        space.overlay.show_overlays = False
                    if hasattr(space, "show_gizmo"):
                        space.show_gizmo = False
                    if hasattr(space, "region_3d"):
                        space.region_3d.view_perspective = "CAMERA"

    def bootstrap_scene(self) -> dict[str, Any]:
        require_main_thread()
        bpy = self.bpy
        scene = bpy.context.scene
        if self._stage_ready:
            self._configure_viewports()
            return self.get_state()

        if hasattr(bpy, "ops") and hasattr(bpy.data, "objects"):
            for obj in list(scene.objects):
                if obj.name in {"Cube", "Light", "Camera"}:
                    bpy.data.objects.remove(obj, do_unlink=True)

            scene.render.engine = "BLENDER_EEVEE"
            scene.render.resolution_x = 1920
            scene.render.resolution_y = 1080
            scene.frame_start = 1
            scene.frame_end = 240
            scene.frame_set(1)
            eevee = getattr(scene, "eevee", None)
            if eevee is not None and hasattr(eevee, "use_raytracing"):
                eevee.use_raytracing = True
            view_settings = getattr(scene, "view_settings", None)
            if view_settings is not None:
                try:
                    view_settings.view_transform = "AgX"
                    view_settings.exposure = 0.25
                except TypeError:
                    view_settings.view_transform = "Standard"

            world = bpy.data.worlds.get("World") or bpy.data.worlds.new("NeoGridWorld")
            scene.world = world
            world.use_nodes = True
            bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
            if bg is not None:
                _set_socket(bg, "Color", (0.008, 0.014, 0.03, 1.0))
                _set_socket(bg, "Strength", 0.45)

            # Mirror wet street plane + arterial grid ribbons
            bpy.ops.mesh.primitive_plane_add(size=34.0, location=(0.0, 0.0, -0.01))
            street = bpy.context.active_object
            street.name = "WetStreetDeck"
            mat_street = self._ensure_material(
                "AV_Wet_Street", base_color=(0.014, 0.017, 0.024), metallic=0.65, roughness=0.07
            )
            street.data.materials.append(mat_street)

            # Holographic rotating crown rings over peak spire
            for rname, rad, tilt in (
                ("NexusCrownRing_Outer", 1.85, (0.45, 0.25, 0.0)),
                ("NexusCrownRing_Inner", 1.25, (-0.55, 0.40, 0.3)),
            ):
                bpy.ops.mesh.primitive_torus_add(
                    major_radius=rad,
                    minor_radius=0.04,
                    major_segments=48,
                    minor_segments=12,
                    location=(0.0, 0.0, 8.5),
                )
                ring = bpy.context.active_object
                ring.name = rname
                ring.rotation_euler = tilt
                m_idx = "AV_Neon_Primary" if "Outer" in rname else "AV_Neon_Secondary"
                mat_ring = self._ensure_material(
                    m_idx,
                    base_color=(0.0, 0.9, 1.0),
                    metallic=0.2,
                    roughness=0.1,
                    emission_color=(0.0, 0.9, 1.0),
                    emission_strength=10.0,
                )
                ring.data.materials.append(mat_ring)
                for f, _dz in ((1, 0.0), (120, 0.35), (240, 0.0)):
                    ring.rotation_euler[2] = (
                        (f - 1) / 240.0 * 6.28318 * (-1 if "Inner" in rname else 1)
                    )
                    ring.keyframe_insert(data_path="rotation_euler", frame=f)

            # Avenue transit light-streaks along X & Y avenues
            for sname, sx, sy, pos0, pos1 in (
                ("TransitStreak_NS", 0.16, 2.8, (-1.55, -13.0, 0.12), (-1.55, 13.0, 0.12)),
                ("TransitStreak_EW", 2.8, 0.16, (-13.0, -1.55, 0.14), (13.0, -1.55, 0.14)),
            ):
                bpy.ops.mesh.primitive_cube_add(size=1.0, location=pos0)
                st = bpy.context.active_object
                st.name = sname
                st.scale = (sx, sy, 0.06)
                mat_st = bpy.data.materials.get(
                    "AV_Neon_Secondary" if "NS" in sname else "AV_Neon_Primary"
                )
                if mat_st:
                    st.data.materials.append(mat_st)
                st.location = pos0
                st.keyframe_insert(data_path="location", frame=1)
                st.location = pos1
                st.keyframe_insert(data_path="location", frame=120)
                st.location = pos0
                st.keyframe_insert(data_path="location", frame=240)

            for lname, energy, size in (("KeySun", 900.0, 6.5), ("RimNeon", 650.0, 5.5)):
                bpy.ops.object.light_add(type="AREA", location=(8.0, -8.0, 12.0))
                light = bpy.context.active_object
                light.name = lname
                light.data.energy = energy
                light.data.size = size

            bpy.ops.object.camera_add(location=(12.0, -12.0, 11.0))
            cam = bpy.context.active_object
            cam.name = "DirectorCam"
            cam.data.clip_end = 250.0
            scene.camera = cam

            bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 4.6))
            cam_target = bpy.context.active_object
            cam_target.name = "DirectorCamTarget"
            track = cam.constraints.new(type="TRACK_TO")
            track.target = cam_target
            track.track_axis = "TRACK_NEGATIVE_Z"
            track.up_axis = "UP_Y"

        self._rebuild_city_geometry()
        self._apply_weather_to_scene()
        self._apply_camera_shot()
        self._configure_viewports()
        self._stage_ready = True
        self.revision += 1
        self._record(
            "system",
            "scene.bootstrap",
            f"NeoGrid {BLUEPRINTS[self.blueprint]['name']} ({self.metrics['buildings']} towers)",
        )
        return self.get_state()

    def get_state(self) -> dict[str, Any]:
        require_main_thread()
        scene = self.bpy.context.scene
        w = WEATHERS[self.weather]
        return {
            "scene": scene.name,
            "blender": self.bpy.app.version_string,
            "engine": scene.render.engine,
            "frame": int(scene.frame_current),
            "playing": bool(self.playing),
            "revision": self.revision,
            "blueprint": self.blueprint,
            "blueprint_name": BLUEPRINTS[self.blueprint]["name"],
            "weather": self.weather,
            "weather_name": w["name"],
            "camera_shot": self.camera_shot_name,
            "camera_shot_name": CAMERA_SHOTS[self.camera_shot_name]["name"],
            "height_scale": round(self.height_scale, 2),
            "density": round(self.density, 2),
            "skybridge_count": self.skybridge_count,
            "neon_boost": round(self.neon_boost, 1),
            "street_wetness": round(self.street_wetness, 2),
            "neon_primary": list(w["neon_primary"]),
            "neon_secondary": list(w["neon_secondary"]),
            "grid": [[dict(c) for c in row] for row in self.grid],
            "metrics": dict(self.metrics),
            "render_previews": self.render_previews,
            "graph_edits": self.graph_edits,
            "agent_turns": self.agent_turns,
            "floating_core_verified": self.floating_core_verified,
            "activity": list(self._activity),
        }

    def apply_blueprint(
        self,
        *,
        blueprint: str,
        height_scale: float | None = None,
        density: float | None = None,
        source: str = "web_graph",
    ) -> dict[str, Any]:
        require_main_thread()
        if blueprint not in BLUEPRINTS:
            raise ValueError(f"Unsupported blueprint: {blueprint}")
        preset = BLUEPRINTS[blueprint]
        self.blueprint = blueprint
        self.grid = _blueprint_grid(blueprint)
        self.height_scale = (
            max(0.6, min(2.2, float(height_scale)))
            if height_scale is not None
            else float(preset["height_scale"])
        )
        if density is not None:
            self.density = max(0.65, min(1.25, float(density)))
        self.skybridge_count = int(preset["skybridges"])
        self._rebuild_city_geometry()
        self.graph_edits += 1
        self.revision += 1
        self._record(
            source,
            "city.apply_blueprint",
            f"{preset['name']} ({self.metrics['buildings']} towers, peak={self.metrics['peak_floors']}F)",  # noqa: E501
        )
        state = self.get_state()
        self.emit("showcase.scene_changed", state)
        return state

    def sculpt_cell(
        self,
        *,
        row: int,
        col: int,
        zone: str | None = None,
        floors: int | None = None,
        source: str = "web_painter",
    ) -> dict[str, Any]:
        require_main_thread()
        if not (0 <= int(row) < 6 and 0 <= int(col) < 6):
            raise ValueError("Grid parcel row and col must fall within 0..5")
        cell = self.grid[int(row)][int(col)]
        if zone is not None:
            if zone not in ZONES:
                raise ValueError(f"Unsupported zone: {zone}")
            cell["zone"] = zone
        if floors is not None:
            f_val = max(0, min(120, int(floors)))
            cell["floors"] = f_val
            if f_val == 0:
                cell["zone"] = "avenue"
            elif cell["zone"] == "avenue":
                cell["zone"] = "spire" if f_val >= 70 else "megatower"
        else:
            # Toggle / step up on parcel click
            cur = cell["floors"]
            if cell["zone"] == "avenue":
                cell["zone"] = "megatower"
                cell["floors"] = 64
            elif cur < 80:
                cell["zone"] = "spire"
                cell["floors"] = 88
            else:
                cell["zone"] = "avenue"
                cell["floors"] = 0
        self._rebuild_city_geometry()
        self.graph_edits += 1
        self.revision += 1
        self._record(
            source,
            "city.sculpt_cell",
            f"[{row},{col}] -> {cell['zone']} ({cell['floors']}F)",
        )
        state = self.get_state()
        self.emit("showcase.scene_changed", state)
        return state

    def update_graph(
        self,
        *,
        height_scale: float | None = None,
        density: float | None = None,
        skybridge_count: int | None = None,
        neon_boost: float | None = None,
        street_wetness: float | None = None,
        source: str = "web_graph",
    ) -> dict[str, Any]:
        require_main_thread()
        changed = []
        if height_scale is not None:
            self.height_scale = max(0.6, min(2.2, float(height_scale)))
            changed.append(f"h={self.height_scale:.2f}x")
        if density is not None:
            self.density = max(0.65, min(1.25, float(density)))
            changed.append(f"dens={self.density:.2f}")
        if skybridge_count is not None:
            self.skybridge_count = max(0, min(8, int(skybridge_count)))
            changed.append(f"bridges={self.skybridge_count}")
        if neon_boost is not None:
            self.neon_boost = max(2.0, min(25.0, float(neon_boost)))
            changed.append(f"neon={self.neon_boost:.0f}")
        if street_wetness is not None:
            self.street_wetness = max(0.1, min(0.98, float(street_wetness)))
            changed.append(f"wet={self.street_wetness:.2f}")
        self._rebuild_city_geometry()
        self._apply_weather_to_scene()
        self.graph_edits += 1
        self.revision += 1
        self._record(source, "city.update_graph", ", ".join(changed) or "sync")
        state = self.get_state()
        self.emit("showcase.scene_changed", state)
        return state

    def set_weather(
        self,
        *,
        weather: str,
        street_wetness: float | None = None,
        neon_boost: float | None = None,
        source: str = "web_graph",
    ) -> dict[str, Any]:
        require_main_thread()
        if weather not in WEATHERS:
            raise ValueError(f"Unsupported weather preset: {weather}")
        self.weather = weather
        self.street_wetness = (
            max(0.1, min(0.98, float(street_wetness)))
            if street_wetness is not None
            else float(WEATHERS[weather]["wetness"])
        )
        if neon_boost is not None:
            self.neon_boost = max(2.0, min(25.0, float(neon_boost)))
        self._apply_weather_to_scene()
        self.graph_edits += 1
        self.revision += 1
        self._record(source, "city.set_weather", f"{WEATHERS[weather]['name']}")
        state = self.get_state()
        self.emit("showcase.scene_changed", state)
        return state

    def set_camera_shot(self, *, shot: str, source: str = "web_ui") -> dict[str, Any]:
        require_main_thread()
        if shot not in CAMERA_SHOTS:
            raise ValueError(f"Unsupported camera shot: {shot}")
        self.camera_shot_name = shot
        self._apply_camera_shot()
        self.revision += 1
        self._record(source, "city.camera_shot", CAMERA_SHOTS[shot]["name"])
        state = self.get_state()
        self.emit("showcase.scene_changed", state)
        return state

    def director_command(
        self,
        *,
        prompt: str,
        blueprint: str | None = None,
        weather: str | None = None,
        camera_shot: str | None = None,
        height_scale: float | None = None,
        skybridge_count: int | None = None,
        target: str = "SectorGrid",
        source: str = "agent_ui",
    ) -> dict[str, Any]:
        require_main_thread()
        prev_bp = self.blueprint
        prev_weather = self.weather
        prev_shot = self.camera_shot_name
        prev_h = self.height_scale
        prev_br = self.skybridge_count

        if blueprint is not None:
            if blueprint not in BLUEPRINTS:
                raise ValueError(f"Unsupported blueprint: {blueprint}")
            self.blueprint = blueprint
            self.grid = _blueprint_grid(blueprint)
        if weather is not None:
            if weather not in WEATHERS:
                raise ValueError(f"Unsupported weather preset: {weather}")
            self.weather = weather
            self.street_wetness = float(WEATHERS[weather]["wetness"])
        if camera_shot is not None:
            if camera_shot not in CAMERA_SHOTS:
                raise ValueError(f"Unsupported camera shot: {camera_shot}")
            self.camera_shot_name = camera_shot
        if height_scale is not None:
            self.height_scale = max(0.6, min(2.2, float(height_scale)))
        if skybridge_count is not None:
            self.skybridge_count = max(0, min(8, int(skybridge_count)))

        self._rebuild_city_geometry()
        self._apply_weather_to_scene()
        self._apply_camera_shot()
        self.agent_turns += 1
        self.revision += 1

        diff_lines = [
            "--- a/neogrid_sector09.yaml",
            "+++ b/neogrid_sector09.yaml",
            "@@ -1,5 +1,5 @@",
        ]
        for key, old_v, new_v in (
            ("blueprint", prev_bp, self.blueprint),
            ("weather", prev_weather, self.weather),
            ("camera_shot", prev_shot, self.camera_shot_name),
            ("height_scale", f"{prev_h:.2f}", f"{self.height_scale:.2f}"),
            ("skybridges", str(prev_br), str(self.skybridge_count)),
        ):
            if old_v != new_v:
                diff_lines.append(f"-{key}: {old_v}")
                diff_lines.append(f"+{key}: {new_v}")
        if len(diff_lines) == 3:
            diff_lines.append(f" target: {target}")
            diff_lines.append(f" peak_floors: {self.metrics['peak_floors']}")

        summary = (
            f"Applied @{target} directive (`{prompt[:48]}`): "
            f"**{BLUEPRINTS[self.blueprint]['name']}** under **{WEATHERS[self.weather]['name']}** "
            f"({self.metrics['buildings']} towers, peak **{self.metrics['peak_floors']}F**, "
            f"cam **{CAMERA_SHOTS[self.camera_shot_name]['name']}**)."
        )
        self._record(
            source, "city.director_command", f"@{target} -> {self.weather}/{self.camera_shot_name}"
        )
        state = self.get_state()
        self.emit("showcase.scene_changed", state)
        result = {"summary": summary, "diff_patch": "\n".join(diff_lines), "state": state}
        self.emit("showcase.director_turn", result)
        return result

    def render_preview_still(
        self, *, width: int = 800, height: int = 450, source: str = "web_ui"
    ) -> dict[str, Any]:
        require_main_thread()
        if (
            type(width) is not int
            or type(height) is not int
            or not (160 <= width <= 1280 and 90 <= height <= 720)
        ):
            raise ValueError("Render preview dimensions must fit within 160x90..1280x720")
        scene = self.bpy.context.scene
        render = scene.render
        old_w = getattr(render, "resolution_x", 1920)
        old_h = getattr(render, "resolution_y", 1080)
        old_path = getattr(render, "filepath", "")
        img_settings = getattr(render, "image_settings", None)
        old_fmt = getattr(img_settings, "file_format", "PNG") if img_settings else "PNG"
        old_qual = getattr(img_settings, "quality", 90) if img_settings else 90
        out_path = (
            self.output_dir / "latest_render_preview.jpg"
            if self.output_dir is not None
            else Path(tempfile.gettempdir()) / "av_neogrid_preview.jpg"
        )
        try:
            render.resolution_x = width
            render.resolution_y = height
            render.filepath = str(out_path)
            if img_settings is not None:
                img_settings.file_format = "JPEG"
                img_settings.quality = 86
            if hasattr(self.bpy, "ops") and hasattr(self.bpy.ops, "render"):
                self.bpy.ops.render.render(write_still=True)
            raw = out_path.read_bytes() if out_path.exists() else b"\xff\xd8\xff\xe0"
        finally:
            render.resolution_x = old_w
            render.resolution_y = old_h
            render.filepath = old_path
            if img_settings is not None:
                img_settings.file_format = old_fmt
                img_settings.quality = old_qual
            if self.output_dir is None:
                out_path.unlink(missing_ok=True)
        if len(raw) > 550_000:
            raise ValueError("Render preview exceeded 550 KB bridge threshold")
        self.render_previews += 1
        self.revision += 1
        payload = {
            "data_url": f"data:image/jpeg;base64,{base64.b64encode(raw).decode('ascii')}",
            "width": width,
            "height": height,
            "frame": int(scene.frame_current),
            "bytes": len(raw),
            "blueprint": BLUEPRINTS[self.blueprint]["name"],
            "weather": WEATHERS[self.weather]["name"],
        }
        self._record(source, "render.preview_still", f"EEVEE AgX {width}x{height} ({len(raw)} B)")
        self.emit("showcase.render_ready", payload)
        return payload

    def choreograph_step(self, *, step: str, source: str = "mcp_agent") -> dict[str, Any]:
        require_main_thread()
        if step not in _CHOREO_STEPS:
            raise ValueError(f"Unsupported choreography step: {step}")
        self.emit("showcase.demo_action", {"step": step, "source": source})
        return {"dispatched": True, "step": step, "revision": self.revision}

    def capture_evidence(
        self, *, name: str = "neogrid", render_camera: bool = True
    ) -> dict[str, Any]:
        require_main_thread()
        if self.output_dir is None:
            raise RuntimeError("Configure output_dir before capturing showcase evidence")
        if not isinstance(name, str) or not _SLUG_RE.fullmatch(name):
            raise ValueError("Capture name must match [A-Za-z0-9_-]{1,48}")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        bpy = self.bpy
        window_path = self.output_dir / f"window_{name}.png"
        render_path = self.output_dir / f"render_{name}.png"
        window = bpy.context.window_manager.windows[0]
        with bpy.context.temp_override(window=window):
            bpy.ops.screen.screenshot(filepath=str(window_path))
        render_bytes = 0
        if render_camera:
            prev_path = bpy.context.scene.render.filepath
            bpy.context.scene.render.filepath = str(render_path)
            try:
                bpy.ops.render.render(write_still=True)
            finally:
                bpy.context.scene.render.filepath = prev_path
            render_bytes = render_path.stat().st_size if render_path.exists() else 0
        window_bytes = window_path.stat().st_size if window_path.exists() else 0
        self._record(
            "system", "showcase.capture_evidence", f"{window_path.name} ({window_bytes} B)"
        )
        return {
            "window_screenshot": str(window_path),
            "window_bytes": window_bytes,
            "render_image": str(render_path) if render_camera else None,
            "render_bytes": render_bytes,
            "state": self.get_state(),
        }

    def _capture_recording_frame(self) -> bool:
        if not self.recording_active or self.recording_dir is None:
            return False
        if self.recording_frames >= self._recording_max:
            self.recording_active = False
            return False
        bpy = self.bpy
        scene = bpy.context.scene
        if self._recording_step > 0:
            scene.frame_set(((int(scene.frame_current) - 1 + self._recording_step) % 240) + 1)
        frame_path = self.recording_dir / f"frame_{self.recording_frames:04d}.png"
        wm = getattr(bpy.context, "window_manager", None)
        if wm is not None and getattr(wm, "windows", None):
            with bpy.context.temp_override(window=wm.windows[0]):
                bpy.ops.screen.screenshot(filepath=str(frame_path))
        elif hasattr(bpy, "ops") and hasattr(bpy.ops, "screen"):
            bpy.ops.screen.screenshot(filepath=str(frame_path))
        self.recording_frames += 1
        return self.recording_active

    def start_recording(
        self,
        *,
        name: str = "neogrid",
        interval_sec: float = 0.07,
        max_frames: int = 360,
        step_timeline: int = 2,
    ) -> dict[str, Any]:
        require_main_thread()
        if self.output_dir is None:
            raise RuntimeError("Configure output_dir before starting frame recording")
        if not isinstance(name, str) or not _SLUG_RE.fullmatch(name):
            raise ValueError("Recording name must match [A-Za-z0-9_-]{1,48}")
        dt = max(0.05, min(0.5, float(interval_sec)))
        limit = max(10, min(400, int(max_frames)))
        step = max(0, min(6, int(step_timeline)))
        rec_dir = self.output_dir / f"frames_{name}"
        if rec_dir.exists():
            for stale in rec_dir.glob("frame_*"):
                stale.unlink(missing_ok=True)
        rec_dir.mkdir(parents=True, exist_ok=True)
        self.recording_dir = rec_dir
        self.recording_frames = 0
        self._recording_max = limit
        self._recording_step = step
        self.recording_active = True
        self._capture_recording_frame()
        app = getattr(self.bpy, "app", None)
        timers = getattr(app, "timers", None) if app is not None else None
        if timers is not None and hasattr(timers, "register"):

            def _tick_capture() -> float | None:
                if not self.recording_active or not self._capture_recording_frame():
                    return None
                return dt

            timers.register(_tick_capture, first_interval=dt)
        self._record("system", "recording.start", f"{name} @ {dt:.2f}s (max={limit})")
        return {"recording": self.recording_active, "frames_dir": str(rec_dir), "interval_sec": dt}

    def stop_recording(self) -> dict[str, Any]:
        require_main_thread()
        was_active = self.recording_active
        self.recording_active = False
        if was_active:
            self._record("system", "recording.stop", f"{self.recording_frames} frames")
        return {
            "recording": False,
            "frames": self.recording_frames,
            "frames_dir": str(self.recording_dir) if self.recording_dir else None,
        }


def build_showcase_toolset(controller: ShowcaseController):
    """Build an auroraview_mcp.ToolSet exposing NeoGrid City procedural + Agent tools."""
    from auroraview_mcp import Tool, ToolSet

    bp_enum = sorted(BLUEPRINTS)
    w_enum = sorted(WEATHERS)
    shot_enum = sorted(CAMERA_SHOTS)

    tools = [
        Tool(
            "scene.bootstrap",
            "Initialize the NeoGrid Sector-09 procedural cyberpunk skyline & AgX EEVEE stage",
            {"type": "object", "properties": {}, "additionalProperties": False},
            lambda: controller.bootstrap_scene(),
            read_only=False,
            destructive=False,
            idempotent=True,
        ),
        Tool(
            "scene.state",
            "Read NeoGrid 6x6 parcels, metrics, weather atmosphere, and camera shot state",
            {"type": "object", "properties": {}, "additionalProperties": False},
            lambda: controller.get_state(),
            read_only=True,
            destructive=False,
            idempotent=True,
        ),
        Tool(
            "city.apply_blueprint",
            "Regenerate the 3D Blender city skyline from a procedural district blueprint preset",
            {
                "type": "object",
                "properties": {
                    "blueprint": {"type": "string", "enum": bp_enum},
                    "height_scale": {"type": "number", "minimum": 0.6, "maximum": 2.2},
                    "density": {"type": "number", "minimum": 0.65, "maximum": 1.25},
                    "source": {"type": "string", "maxLength": 32},
                },
                "required": ["blueprint"],
                "additionalProperties": False,
            },
            lambda **kw: controller.apply_blueprint(**kw),
            read_only=False,
            destructive=False,
            idempotent=True,
        ),
        Tool(
            "city.sculpt_cell",
            "Sculpt or toggle an individual 6x6 city parcel's tower floors and zoning in Blender",
            {
                "type": "object",
                "properties": {
                    "row": {"type": "integer", "minimum": 0, "maximum": 5},
                    "col": {"type": "integer", "minimum": 0, "maximum": 5},
                    "zone": {"type": "string", "enum": list(ZONES)},
                    "floors": {"type": "integer", "minimum": 0, "maximum": 120},
                    "source": {"type": "string", "maxLength": 32},
                },
                "required": ["row", "col"],
                "additionalProperties": False,
            },
            lambda **kw: controller.sculpt_cell(**kw),
            read_only=False,
            destructive=False,
            idempotent=False,
        ),
        Tool(
            "city.update_graph",
            "Adjust procedural height scale, density, skybridge spans, neon, or wetness",
            {
                "type": "object",
                "properties": {
                    "height_scale": {"type": "number", "minimum": 0.6, "maximum": 2.2},
                    "density": {"type": "number", "minimum": 0.65, "maximum": 1.25},
                    "skybridge_count": {"type": "integer", "minimum": 0, "maximum": 8},
                    "neon_boost": {"type": "number", "minimum": 2.0, "maximum": 25.0},
                    "street_wetness": {"type": "number", "minimum": 0.1, "maximum": 0.98},
                    "source": {"type": "string", "maxLength": 32},
                },
                "additionalProperties": False,
            },
            lambda **kw: controller.update_graph(**kw),
            read_only=False,
            destructive=False,
            idempotent=True,
        ),
        Tool(
            "city.set_weather",
            "Switch cyberpunk weather atmosphere, neon light rig, and mirror street wetness",
            {
                "type": "object",
                "properties": {
                    "weather": {"type": "string", "enum": w_enum},
                    "street_wetness": {"type": "number", "minimum": 0.1, "maximum": 0.98},
                    "neon_boost": {"type": "number", "minimum": 2.0, "maximum": 25.0},
                    "source": {"type": "string", "maxLength": 32},
                },
                "required": ["weather"],
                "additionalProperties": False,
            },
            lambda **kw: controller.set_weather(**kw),
            read_only=False,
            destructive=False,
            idempotent=True,
        ),
        Tool(
            "city.camera_shot",
            "Switch animated Blender director camera preset (orbit, canyon, crown, grid)",
            {
                "type": "object",
                "properties": {
                    "shot": {"type": "string", "enum": shot_enum},
                    "source": {"type": "string", "maxLength": 32},
                },
                "required": ["shot"],
                "additionalProperties": False,
            },
            lambda **kw: controller.set_camera_shot(**kw),
            read_only=False,
            destructive=False,
            idempotent=True,
        ),
        Tool(
            "city.director_command",
            "Execute a targeted Copilot directive across NeoGrid blueprint, weather, and camera",
            {
                "type": "object",
                "properties": {
                    "prompt": {"type": "string", "minLength": 1, "maxLength": 240},
                    "blueprint": {"type": "string", "enum": bp_enum},
                    "weather": {"type": "string", "enum": w_enum},
                    "camera_shot": {"type": "string", "enum": shot_enum},
                    "height_scale": {"type": "number", "minimum": 0.6, "maximum": 2.2},
                    "skybridge_count": {"type": "integer", "minimum": 0, "maximum": 8},
                    "target": {"type": "string", "maxLength": 32},
                    "source": {"type": "string", "maxLength": 32},
                },
                "required": ["prompt"],
                "additionalProperties": False,
            },
            lambda **kw: controller.director_command(**kw),
            read_only=False,
            destructive=False,
            idempotent=False,
        ),
        Tool(
            "render.preview_still",
            "Render a live EEVEE AgX JPEG frame into the React Flow Web Lightbox",
            {
                "type": "object",
                "properties": {
                    "width": {"type": "integer", "minimum": 160, "maximum": 1280},
                    "height": {"type": "integer", "minimum": 90, "maximum": 720},
                    "source": {"type": "string", "maxLength": 32},
                },
                "additionalProperties": False,
            },
            lambda **kw: controller.render_preview_still(**kw),
            read_only=False,
            destructive=False,
            idempotent=False,
        ),
        Tool(
            "showcase.choreograph_step",
            "Dispatch a live choreography cue across @xyflow/react and @auroraview/agent-ui panels",
            {
                "type": "object",
                "properties": {
                    "step": {"type": "string", "enum": sorted(_CHOREO_STEPS)},
                    "source": {"type": "string", "maxLength": 32},
                },
                "required": ["step"],
                "additionalProperties": False,
            },
            lambda **kw: controller.choreograph_step(**kw),
            read_only=False,
            destructive=False,
            idempotent=False,
        ),
        Tool(
            "showcase.capture_evidence",
            "Capture a full Blender window screenshot and EEVEE camera render into output_dir",
            {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "pattern": r"^[A-Za-z0-9_-]{1,48}$"},
                    "render_camera": {"type": "boolean"},
                },
                "additionalProperties": False,
            },
            lambda **kw: controller.capture_evidence(**kw),
            read_only=False,
            destructive=False,
            idempotent=False,
        ),
        Tool(
            "recording.start",
            "Start main-thread window frame capture for showcase MP4 export",
            {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "pattern": r"^[A-Za-z0-9_-]{1,48}$"},
                    "interval_sec": {"type": "number", "minimum": 0.05, "maximum": 0.5},
                    "max_frames": {"type": "integer", "minimum": 10, "maximum": 400},
                    "step_timeline": {"type": "integer", "minimum": 0, "maximum": 6},
                },
                "additionalProperties": False,
            },
            lambda **kw: controller.start_recording(**kw),
            read_only=False,
            destructive=False,
            idempotent=False,
        ),
        Tool(
            "recording.stop",
            "Stop main-thread window frame capture and return captured count",
            {"type": "object", "properties": {}, "additionalProperties": False},
            lambda: controller.stop_recording(),
            read_only=False,
            destructive=False,
            idempotent=True,
        ),
    ]
    return ToolSet(
        "av_showcase",
        tools,
        description="AuroraView NeoGrid City (@xyflow/react + @auroraview/agent-ui + Blender)",
        dcc="blender",
        subscribe=controller.subscribe,
    )
