import threading
import unittest
from types import SimpleNamespace

from auroraview_blender.scene_events import BlenderSceneEvents


class SceneEventTests(unittest.TestCase):
    def setUp(self):
        self.handlers = SimpleNamespace(frame_change_post=[], depsgraph_update_post=[])
        self.bpy = SimpleNamespace(app=SimpleNamespace(handlers=self.handlers))
        self.events = BlenderSceneEvents(self.bpy)
        self.addCleanup(self.events.dispose)
        self.scene = SimpleNamespace(name="Scene", frame_current=42)

    def test_multiple_receivers_share_one_native_hook_and_detach_independently(self):
        first, second = [], []
        remove = self.events.watch("frame_change_post", first.append)
        remove_second = self.events.watch("frame_change_post", second.append)
        self.assertEqual(len(self.handlers.frame_change_post), 1)
        self.handlers.frame_change_post[0](self.scene)
        self.assertEqual(first, [{"scene": "Scene", "frame": 42}])
        self.assertEqual(second, first)
        remove()
        self.handlers.frame_change_post[0](self.scene)
        self.assertEqual(len(first), 1)
        self.assertEqual(len(second), 2)
        remove_second()
        self.assertEqual(self.handlers.frame_change_post, [])

    def test_disposal_preserves_foreign_hooks_and_rejects_stale_callbacks(self):
        def foreign(*_):
            pass

        self.handlers.frame_change_post.append(foreign)
        seen = []
        self.events.watch("frame_change_post", seen.append)
        stale = self.handlers.frame_change_post[-1]
        self.events.dispose()
        self.events.dispose()
        stale(self.scene)
        self.assertEqual(seen, [])
        self.assertEqual(self.handlers.frame_change_post, [foreign])
        with self.assertRaisesRegex(RuntimeError, "disposed"):
            self.events.watch("frame_change_post", seen.append)

    def test_failed_receiver_does_not_block_other_receivers(self):
        def fail(_):
            raise ValueError("receiver failed")

        seen = []
        self.events.watch("depsgraph_update_post", fail)
        self.events.watch("depsgraph_update_post", seen.append)
        with self.assertLogs("auroraview_blender.scene_events", level="ERROR"):
            self.handlers.depsgraph_update_post[0](self.scene, None)
        self.assertEqual(len(seen), 1)

    def test_worker_cannot_register_or_dispose_native_hooks(self):
        errors = []

        def worker():
            for operation in (
                lambda: self.events.watch("frame_change_post", errors.append),
                self.events.dispose,
            ):
                try:
                    operation()
                except RuntimeError as error:
                    errors.append(str(error))

        thread = threading.Thread(target=worker)
        thread.start()
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(errors), 2)
        self.assertEqual(self.handlers.frame_change_post, [])
