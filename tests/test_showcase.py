import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from examples.showcase.backend import ShowcaseController, build_showcase_toolset  # noqa: E402

HAS_MCP = (
    importlib.util.find_spec("auroraview_mcp") is not None
    and importlib.util.find_spec("jsonschema") is not None
)


class _FakeSocket:
    def __init__(self, name, value):
        self.name = name
        self.default_value = value


class _FakeSocketMap:
    def __init__(self, sockets):
        self._map = {s.name: s for s in sockets}

    def get(self, key):
        return self._map.get(key)

    def __contains__(self, key):
        return key in self._map

    def __iter__(self):
        return iter(self._map.values())


class _FakeNode:
    def __init__(self, node_type):
        self.type = node_type
        self.inputs = _FakeSocketMap(
            [
                _FakeSocket("Base Color", [0.8, 0.8, 0.8, 1.0]),
                _FakeSocket("Metallic", 0.0),
                _FakeSocket("Roughness", 0.5),
                _FakeSocket("Coat Weight", 0.0),
                _FakeSocket("Emission Color", [0.0, 0.0, 0.0, 1.0]),
                _FakeSocket("Emission Strength", 0.0),
                _FakeSocket("Color", [0.0, 0.0, 0.0, 1.0]),
                _FakeSocket("Strength", 0.45),
            ]
        )


class _FakeNodes(list):
    def new(self, bl_idname):
        node = _FakeNode("BSDF_PRINCIPLED" if "Bsdf" in bl_idname else bl_idname)
        self.append(node)
        return node


class _FakeMaterial:
    def __init__(self, name):
        self.name = name
        self.use_nodes = True
        self.node_tree = SimpleNamespace(nodes=_FakeNodes([_FakeNode("BSDF_PRINCIPLED")]))


class _FakeMaterials(dict):
    def new(self, name):
        mat = _FakeMaterial(name)
        self[name] = mat
        return mat


class _FakeObj:
    def __init__(self, name):
        self.name = name
        self.location = [0.0, 0.0, 0.0]
        self.rotation_euler = [0.0, 0.0, 0.0]
        self.data = SimpleNamespace(
            materials=[_FakeMaterial(f"{name}_Mat")],
            color=(1.0, 1.0, 1.0),
            lens=36.0,
        )

    def animation_data_clear(self):
        pass

    def keyframe_insert(self, **_kw):
        pass


class _FakeBpy:
    def __init__(self):
        self.objects_map = {
            "KeySun": _FakeObj("KeySun"),
            "RimNeon": _FakeObj("RimNeon"),
            "DirectorCam": _FakeObj("DirectorCam"),
            "WetStreetDeck": _FakeObj("WetStreetDeck"),
        }
        self.scene = SimpleNamespace(
            name="Scene",
            frame_current=1,
            frame_set=lambda f: setattr(self.scene, "frame_current", f),
            objects=self.objects_map,
            camera=self.objects_map["DirectorCam"],
            world=SimpleNamespace(
                use_nodes=True,
                node_tree=SimpleNamespace(nodes=[_FakeNode("BACKGROUND")]),
            ),
            render=SimpleNamespace(
                engine="BLENDER_EEVEE",
                filepath="",
                resolution_x=1920,
                resolution_y=1080,
                image_settings=SimpleNamespace(file_format="PNG", quality=90),
            ),
        )
        self.context = SimpleNamespace(scene=self.scene)
        self.app = SimpleNamespace(version_string="5.1.1")
        self.data = SimpleNamespace(materials=_FakeMaterials())


class ShowcaseTests(unittest.TestCase):
    def test_blueprint_sculpt_weather_and_director_diff_roundtrip(self):
        bpy = _FakeBpy()
        with tempfile.TemporaryDirectory() as tmp:
            ctrl = ShowcaseController(bpy, output_dir=tmp)
            events = []
            unsub = ctrl.subscribe("showcase.scene_changed", events.append)

            state = ctrl.apply_blueprint(blueprint="twin_arcology", height_scale=1.25)
            self.assertEqual(state["blueprint"], "twin_arcology")
            self.assertGreater(state["metrics"]["buildings"], 15)

            state = ctrl.sculpt_cell(row=2, col=3, zone="spire", floors=96)
            self.assertEqual(state["grid"][2][3]["zone"], "spire")
            self.assertEqual(state["grid"][2][3]["floors"], 96)

            state = ctrl.set_weather(weather="blade_amber", neon_boost=15.0)
            self.assertEqual(state["weather"], "blade_amber")
            self.assertAlmostEqual(state["neon_boost"], 15.0)

            res = ctrl.director_command(
                prompt="Switch to Bio-Emerald Citadel",
                blueprint="citadel_ring",
                weather="emerald_matrix",
                camera_shot="canyon_street",
                skybridge_count=7,
                target="SectorGrid",
            )
            self.assertIn("--- a/neogrid_sector09.yaml", res["diff_patch"])
            self.assertIn("+weather: emerald_matrix", res["diff_patch"])
            self.assertEqual(res["state"]["agent_turns"], 1)
            self.assertEqual(res["state"]["camera_shot"], "canyon_street")

            preview = ctrl.render_preview_still(width=640, height=360)
            self.assertTrue(preview["data_url"].startswith("data:image/jpeg;base64,"))
            unsub()
            self.assertEqual(len(events), 4)

    def test_recording_sequence_validation_and_stop(self):
        bpy = _FakeBpy()
        captured = []
        bpy.ops = SimpleNamespace(
            screen=SimpleNamespace(screenshot=lambda filepath: captured.append(filepath))
        )
        with tempfile.TemporaryDirectory() as tmp:
            ctrl = ShowcaseController(bpy, output_dir=tmp)
            started = ctrl.start_recording(
                name="neogrid_clip", interval_sec=0.07, max_frames=20, step_timeline=2
            )
            self.assertTrue(started["recording"])
            self.assertEqual(len(captured), 1)
            self.assertTrue(captured[0].endswith("frame_0000.png"))
            stopped = ctrl.stop_recording()
            self.assertFalse(stopped["recording"])
            self.assertEqual(stopped["frames"], 1)

            with self.assertRaises(ValueError):
                ctrl.start_recording(name="../bad")

    def test_rejects_invalid_inputs(self):
        ctrl = ShowcaseController(_FakeBpy())
        with self.assertRaises(ValueError):
            ctrl.apply_blueprint(blueprint="missing_city")
        with self.assertRaises(ValueError):
            ctrl.sculpt_cell(row=9, col=0)
        with self.assertRaises(ValueError):
            ctrl.set_weather(weather="snowstorm")

    @unittest.skipUnless(HAS_MCP, "auroraview_mcp and jsonschema required")
    def test_mcp_toolset_schema_and_borrow(self):
        ctrl = ShowcaseController(_FakeBpy())
        toolset = build_showcase_toolset(ctrl)
        try:
            with toolset.borrow() as session:
                names = [item["name"] for item in session.list_tools()]
                self.assertIn("city.apply_blueprint", names)
                self.assertIn("city.director_command", names)
                self.assertIn("recording.start", names)
                self.assertTrue(all(len(f"{toolset.name}__{n}") <= 64 for n in names))
                res = session.call(
                    "city.set_weather",
                    {"weather": "crimson_alert", "source": "mcp_agent"},
                )
                self.assertEqual(res["weather"], "crimson_alert")
        finally:
            toolset.close()


if __name__ == "__main__":
    unittest.main()
