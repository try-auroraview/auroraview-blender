"""Run only in real Blender; the source suite does not discover this directory."""

import threading
import unittest

import bpy
from auroraview.core.signals import Signal

from auroraview_blender.scene_events import BlenderSceneEvents
from auroraview_blender.scene_tools import BlenderSceneAdapter


class BlenderHostChecks(unittest.TestCase):
    def test_sync_capability_reads_real_host(self):
        adapter = BlenderSceneAdapter(bpy)
        result = adapter.execute("blender.capabilities")
        self.assertEqual(result["version"], bpy.app.version_string)
        self.assertTrue(result["main_thread"])
        self.assertEqual(adapter.get_context()["frame"], bpy.context.scene.frame_current)

    def test_direct_worker_call_fails_before_accessing_scene(self):
        adapter = BlenderSceneAdapter(bpy)
        errors = []

        def run():
            try:
                adapter.execute("blender.capabilities")
            except RuntimeError as error:
                errors.append(str(error))

        worker = threading.Thread(target=run)
        worker.start()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertIn("main thread", errors[0])

    def test_real_frame_event_reaches_core_signal_and_disconnects(self):
        events = BlenderSceneEvents(bpy)
        signal = Signal("blender.frame")
        seen, once = [], []
        connection = signal.connect(lambda data: seen.append((data, threading.get_ident())))
        signal.connect_once(once.append)
        remove = events.watch("frame_change_post", signal.emit)
        frame = bpy.context.scene.frame_current
        try:
            bpy.context.scene.frame_set(frame + 1)
            bpy.context.scene.frame_set(frame + 2)
            self.assertEqual([data["frame"] for data, _ in seen], [frame + 1, frame + 2])
            self.assertTrue(all(owner == threading.get_ident() for _, owner in seen))
            self.assertEqual(len(once), 1)
            signal.disconnect(connection)
            remove()
            bpy.context.scene.frame_set(frame + 3)
            self.assertEqual(len(seen), 2)
        finally:
            events.dispose()
            bpy.context.scene.frame_set(frame)

    def test_dispose_removes_only_owned_native_hooks(self):
        events = BlenderSceneEvents(bpy)
        seen = []

        def foreign(*_):
            pass

        bpy.app.handlers.frame_change_post.append(foreign)
        try:
            events.watch("frame_change_post", seen.append)
            owned = bpy.app.handlers.frame_change_post[-1]
            events.dispose()
            events.dispose()
            self.assertIn(foreign, bpy.app.handlers.frame_change_post)
            self.assertNotIn(owned, bpy.app.handlers.frame_change_post)
            owned(bpy.context.scene)
            self.assertEqual(seen, [])
        finally:
            events.dispose()
            bpy.app.handlers.frame_change_post.remove(foreign)
