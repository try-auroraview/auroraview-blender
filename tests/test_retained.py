"""Retained host contracts; fake Blender callbacks never create a native view."""

import subprocess
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from auroraview_blender.retained import BlenderRetainedHost, get_retained_host


class RetainedHostTests(unittest.TestCase):
    def setUp(self):
        self.timers = {}
        self.handlers = SimpleNamespace(exit_pre=[], persistent=lambda callback: callback)
        timers = SimpleNamespace(
            register=lambda callback, **options: self.timers.update({callback: options}),
            is_registered=lambda callback: callback in self.timers,
            unregister=lambda callback: self.timers.pop(callback),
        )
        self.bpy = SimpleNamespace(app=SimpleNamespace(handlers=self.handlers, timers=timers))
        self.host = BlenderRetainedHost(self.bpy)

    def test_provider_is_shared_and_imports_remain_lazy(self):
        self.assertIs(get_retained_host(), get_retained_host())
        code = (
            "import sys, auroraview_blender.retained; "
            "assert 'bpy' not in sys.modules; assert 'auroraview' not in sys.modules"
        )
        code = (
            "import sys; sys.path.insert(0, {!r}); ".format(
                str(Path(__file__).resolve().parents[1] / "src")
            )
            + code
        )
        subprocess.run([sys.executable, "-c", code], check=True, timeout=10)

    def test_repeated_installation_preserves_unrelated_callbacks(self):
        calls = []

        def unrelated():
            pass

        self.handlers.exit_pre.append(unrelated)
        self.host.install_exit_hook(lambda: calls.append("first"))
        self.host.install_exit_hook(lambda: calls.append("second"))
        self.assertEqual(len(self.handlers.exit_pre), 2)
        self.handlers.exit_pre[-1](True)
        self.assertEqual(calls, ["second"])
        self.host.release_exit_hook()
        self.host.release_exit_hook()
        self.assertEqual(self.handlers.exit_pre, [unrelated])

    def test_cleanup_during_exit_does_not_skip_the_next_handler(self):
        calls = []
        self.host.install_exit_hook(self.host.release_exit_hook)
        self.handlers.exit_pre.append(lambda _: calls.append("other addon"))
        for callback in self.handlers.exit_pre:
            callback(True)
        self.assertEqual(calls, ["other addon"])

    def test_timers_repeat_until_completion_and_cancel_idempotently(self):
        finished = False
        timer = self.host.start_poll(lambda: finished)
        self.assertEqual(self.timers[timer], {"first_interval": 0.02, "persistent": True})
        self.assertEqual(timer(), 0.02)
        finished = True
        self.assertIsNone(timer())
        self.host.stop_poll(timer)
        self.host.stop_poll(timer)
        self.assertEqual(self.timers, {})

    def test_missing_exit_api_is_reported_before_registration(self):
        del self.handlers.exit_pre
        with self.assertRaisesRegex(RuntimeError, "exit_pre"):
            self.host.install_exit_hook(lambda: None)
        self.assertIsNone(self.host._on_exit)

    def test_worker_cannot_register_host_timers(self):
        errors = []

        def worker():
            try:
                self.host.start_poll(lambda: False)
            except RuntimeError as error:
                errors.append(str(error))

        thread = threading.Thread(target=worker)
        thread.start()
        thread.join(timeout=5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertEqual(self.timers, {})


if __name__ == "__main__":
    unittest.main()
