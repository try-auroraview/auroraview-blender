"""Real Blender installed-wheel checks, with a separate native-timer GUI phase."""

import argparse
import json
import sys
import threading
import time
import unittest
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    wheel = args.wheel.resolve(strict=True)
    sys.path.insert(0, str(args.core.resolve(strict=True) / "python"))
    sys.path.insert(0, str(wheel))

    import bpy

    import auroraview_blender
    from auroraview_blender.runtime import BlenderScheduler
    from auroraview_blender.scene_tools import BlenderSceneAdapter

    if not str(auroraview_blender.__file__).startswith(str(wheel)):
        raise RuntimeError("Native checks must import the candidate wheel")
    if not bpy.app.version_string.startswith(args.version):
        raise RuntimeError("Unexpected Blender version: " + bpy.app.version_string)
    if args.gui == bpy.app.background:
        raise RuntimeError("Requested host mode does not match Blender")
    suite = unittest.defaultTestLoader.discover(
        str(Path(__file__).resolve().parents[1] / "tests/native"), pattern="*_checks.py"
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {
        "accepted": result.wasSuccessful() and result.testsRun == 4 and not result.skipped,
        "blender": bpy.app.version_string,
        "python": sys.version.split()[0],
        "background": bpy.app.background,
        "real_blender": True,
        "installed_adapter": True,
        "core_source": True,
        "native_webview": False,
        "native_timer_delivery": False,
        "tests": result.testsRun,
        "skips": len(result.skipped),
    }

    def save():
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print("RESULT_JSON=" + json.dumps(report, sort_keys=True), flush=True)

    if not args.gui:
        save()
        if not report["accepted"]:
            raise RuntimeError("Native Blender contracts failed")
        return
    scheduler = BlenderScheduler(bpy)
    scheduler.start()
    dispatcher = scheduler.dispatcher()
    adapter = BlenderSceneAdapter(bpy)
    seen, cancelled = [], []
    owner = threading.get_ident()
    worker = threading.Thread(
        target=lambda: dispatcher(
            lambda: seen.append((adapter.get_context(), threading.get_ident()))
        )
    )
    worker.start()
    worker.join(timeout=2)
    if worker.is_alive() or seen:
        raise RuntimeError("Worker must return before the native timer delivers its call")
    deadline = time.monotonic() + 15

    def finish():
        if not seen and time.monotonic() < deadline:
            return 0.01
        try:
            if not seen:
                raise TimeoutError("Native Blender timer did not deliver the worker callback")
            if len(seen) != 1 or seen[0][1] != owner:
                raise RuntimeError("Callback escaped Blender's owner thread")
            scheduler.submit(lambda: cancelled.append(True))
            scheduler.stop()
            if scheduler.pending or bpy.app.timers.is_registered(scheduler._callback):
                raise RuntimeError("Stopping the scheduler retained callbacks or the timer")
            scheduler.start()
            try:
                dispatcher(lambda: cancelled.append(True))
            except RuntimeError:
                pass
            else:
                raise RuntimeError("An expired dispatcher accepted a new callback")
            if cancelled:
                raise RuntimeError("A cancelled callback executed")
            report["native_timer_delivery"] = True
        except Exception as error:
            report["accepted"] = False
            report["error"] = repr(error)
        finally:
            scheduler.stop()
        save()
        bpy.ops.wm.quit_blender()
        return None

    bpy.app.timers.register(finish, first_interval=0.02)


if __name__ == "__main__":
    main()
