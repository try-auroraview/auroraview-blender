"""Launch the live AuroraView x Blender x DCC-MCP NeoGrid City multi-surface showcase."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import bpy


def _parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renderer-bundle", type=Path, required=True)
    parser.add_argument("--offscreen-client", type=Path, required=True)
    parser.add_argument("--mcp-client", type=Path, required=True)
    parser.add_argument("--extra-site-packages", action="append", default=[])
    parser.add_argument("--web-dist", "--web-dir", dest="web_dist", type=Path)
    parser.add_argument("--dev-url", "--external-url", dest="dev_url", default="")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--also-open-floating-core", action="store_true")
    return parser.parse_args(argv)


ARGS = _parse_args()
REPO_ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = (
    ARGS.web_dist.resolve(strict=True)
    if ARGS.web_dist is not None
    else (Path(__file__).resolve().parent / "web" / "dist")
)

for path_entry in [
    REPO_ROOT,
    REPO_ROOT / "src",
    ARGS.offscreen_client.resolve(strict=True),
    ARGS.mcp_client.resolve(strict=True),
    *(Path(item).resolve(strict=True) for item in ARGS.extra_site_packages),
]:
    if str(path_entry) not in sys.path:
        sys.path.insert(0, str(path_entry))

os.environ["AURORAVIEW_RENDERER_BUNDLE"] = str(ARGS.renderer_bundle.resolve(strict=True))

import dcc_mcp_blender  # noqa: E402
from dcc_mcp_blender.dispatcher import create_dispatcher  # noqa: E402

import auroraview_blender as addon  # noqa: E402
from examples.showcase.backend import ShowcaseController, build_showcase_toolset  # noqa: E402

bpy.context.preferences.view.show_splash = False
if os.environ.get("AURORAVIEW_DEMO_TEMP"):
    bpy.context.preferences.filepaths.temporary_directory = os.environ["AURORAVIEW_DEMO_TEMP"]

MCP_DISPATCHER = create_dispatcher(ui_mode=not bpy.app.background)
MCP_DISPATCHER.start()
SERVER = dcc_mcp_blender.start_server(
    register_builtins=False,
    gateway_port=0,
    enable_gateway_failover=False,
    dispatcher=MCP_DISPATCHER,
)
addon.register()
CONTROLLER = ShowcaseController(bpy, output_dir=ARGS.output_dir)
TOOLSET = build_showcase_toolset(CONTROLLER)
AGENT_BINDING = TOOLSET.attach(SERVER)
UI_SESSION = TOOLSET.borrow()

FLOATING_SESSION = None
FLOATING_STATUS: dict[str, object] = {"requested": bool(ARGS.also_open_floating_core)}

STARTED = time.monotonic()
SETUP_STAGE = 0
OPENED = False
SHUTTING_DOWN = False


def _collapse_chrome_for_showcase(context) -> None:
    """Keep a full-bleed 3D Cinema Viewport by closing default side/bottom panels."""
    window = context.window_manager.windows[0]
    screen = window.screen
    if hasattr(screen, "show_statusbar"):
        screen.show_statusbar = False
    for area_type in ("OUTLINER", "PROPERTIES", "DOPESHEET_EDITOR"):
        for area in list(screen.areas):
            if area.type == area_type:
                try:
                    with context.temp_override(window=window, area=area):
                        bpy.ops.screen.area_close()
                except Exception:
                    pass


def _advance_layout_stage(context) -> bool:
    """Split into 3 panes across redraw ticks so Blender populates area rects."""
    global SETUP_STAGE
    window = context.window_manager.windows[0]
    areas = list(window.screen.areas)
    if SETUP_STAGE == 0:
        CONTROLLER.bootstrap_scene()
        _collapse_chrome_for_showcase(context)
        SETUP_STAGE = 1
        return False
    if SETUP_STAGE == 1:
        view3d = next(area for area in areas if area.type == "VIEW_3D")
        with context.temp_override(window=window, area=view3d):
            bpy.ops.screen.area_split(direction="VERTICAL", factor=0.47)
        SETUP_STAGE = 2
        return False
    if SETUP_STAGE == 2:
        left_col = min(areas, key=lambda area: area.x)
        with context.temp_override(window=window, area=left_col):
            bpy.ops.screen.area_split(direction="HORIZONTAL", factor=0.46)
        SETUP_STAGE = 3
        return False
    return True


def _resolve_showcase_areas(context) -> tuple[object, object, object]:
    """Return (right_view3d, top_left_area, bottom_left_area) with valid rects."""
    areas = list(context.window_manager.windows[0].screen.areas)
    if len(areas) < 3 or any(area.width <= 0 or area.height <= 0 for area in areas):
        raise RuntimeError(
            "Expected 3 laid-out showcase areas, got "
            f"{[(area.type, area.x, area.y, area.width, area.height) for area in areas]}"
        )
    by_x = sorted(areas, key=lambda area: area.x)
    right_view = by_x[-1]
    bottom_area, top_area = sorted(by_x[:-1], key=lambda area: area.y)
    return right_view, top_area, bottom_area


def _surface_url(surface: str) -> str:
    dev_url = ARGS.dev_url.strip()
    if dev_url:
        return f"{dev_url.rstrip('/')}/?surface={surface}"
    index_html = WEB_ROOT / "index.html"
    if not index_html.is_file():
        raise FileNotFoundError(
            f"Missing Vite Web build at {index_html}; "
            "run: npm --prefix examples/showcase/web run build"
        )
    return f"{index_html.resolve().as_uri()}?surface={surface}"


def _open_showcase_surfaces() -> None:
    global FLOATING_SESSION
    context = bpy.context
    window = context.window_manager.windows[0]
    _right_view, top_area, bottom_area = _resolve_showcase_areas(context)

    architect_url = _surface_url("architect")
    copilot_url = _surface_url("copilot")
    events = (
        "showcase.scene_changed",
        "showcase.activity",
        "showcase.director_turn",
        "showcase.render_ready",
        "showcase.demo_action",
    )

    with context.temp_override(window=window, area=top_area):
        addon.open_editor(
            context, split=False, url=architect_url, backend=UI_SESSION, events=events
        )

    with context.temp_override(window=window, area=bottom_area):
        addon.open_editor(context, split=False, url=copilot_url)

    # Hide redundant IMAGE_EDITOR header bars for a cleaner dock frame when supported.
    for area in (top_area, bottom_area):
        for space in area.spaces:
            if hasattr(space, "show_region_header"):
                space.show_region_header = False

    CONTROLLER._configure_viewports()

    if ARGS.also_open_floating_core:
        try:
            FLOATING_SESSION = addon.BlenderSession(bpy)
            FLOATING_SESSION.start()
            dev_url = ARGS.dev_url.strip()
            if dev_url:
                core_kwargs = {"url": _surface_url("combined")}
            else:
                scheme_url = (
                    "https://auroraview.localhost/index.html?surface=combined"
                    if sys.platform == "win32"
                    else "auroraview://index.html?surface=combined"
                )
                core_kwargs = {"url": scheme_url, "asset_root": str(WEB_ROOT.resolve())}
            view = FLOATING_SESSION.open(
                "av_showcase_core",
                title="AuroraView Core · NeoGrid City Studio",
                width=720,
                height=780,
                configure=lambda wv: (
                    TOOLSET.bind(wv),
                    setattr(CONTROLLER, "floating_core_verified", True),
                ),
                **core_kwargs,
            )
            FLOATING_STATUS.update(
                opened=True,
                alive=bool(view.is_alive()) if hasattr(view, "is_alive") else None,
            )
        except Exception as exc:
            FLOATING_STATUS.update(opened=False, error=f"{type(exc).__name__}: {exc}")


def _teardown() -> float | None:
    global FLOATING_SESSION, SHUTTING_DOWN
    SHUTTING_DOWN = True
    report = {
        "pid": os.getpid(),
        "elapsed": time.monotonic() - STARTED,
        "mcp_port": getattr(SERVER, "port", None),
    }
    try:
        if CONTROLLER.recording_active:
            CONTROLLER.stop_recording()
        if CONTROLLER.playing:
            CONTROLLER.set_playback(playing=False, source="system")
        if addon._docking is not None and addon._docking.manager is not None:
            if bpy.ops.auroraview.close_editors() != {"FINISHED"}:
                raise RuntimeError("Native editor cleanup needs retry")
        if not UI_SESSION.closed:
            UI_SESSION.close()
        if not AGENT_BINDING.closed:
            AGENT_BINDING.close()
        if not TOOLSET.closed:
            TOOLSET.close()
        if FLOATING_SESSION is not None:
            FLOATING_SESSION.stop()
            FLOATING_SESSION = None
        addon.unregister()
        dcc_mcp_blender.stop_server()
        MCP_DISPATCHER.stop()
    except Exception as exc:
        report.update(cleanup_complete=False, cleanup_error=f"{type(exc).__name__}: {exc}")
        ARGS.evidence.parent.mkdir(parents=True, exist_ok=True)
        ARGS.evidence.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return 0.25
    report["cleanup_complete"] = True
    ARGS.evidence.parent.mkdir(parents=True, exist_ok=True)
    ARGS.evidence.write_text(json.dumps(report, indent=2), encoding="utf-8")
    bpy.ops.wm.quit_blender()
    return None


def _tick():
    global OPENED
    if ARGS.evidence.with_suffix(".stop").exists() or SHUTTING_DOWN:
        return _teardown()
    if not OPENED:
        if not _advance_layout_stage(bpy.context):
            return 0.08
        OPENED = True
        _open_showcase_surfaces()
    docking = addon._docking
    manager = docking.manager if docking else None
    report = {
        "pid": os.getpid(),
        "blender": bpy.app.version_string,
        "python": sys.version,
        "elapsed": round(time.monotonic() - STARTED, 3),
        "mcp_server_running": bool(getattr(SERVER, "is_running", False)),
        "mcp_port": getattr(SERVER, "port", None),
        "attached_tools": list(AGENT_BINDING.tool_names),
        "surfaces": [manager.get_info(key) for key in manager.surfaces] if manager else [],
        "renderer_pid": manager.renderer.pid if manager and manager.renderer else None,
        "renderer_ready": bool(manager and manager.renderer and manager.renderer.ready),
        "last_error": docking.last_error if docking else None,
        "floating_core": FLOATING_STATUS,
        "state": CONTROLLER.get_state(),
    }
    ARGS.evidence.parent.mkdir(parents=True, exist_ok=True)
    ARGS.evidence.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0.25


bpy.app.timers.register(_tick, first_interval=0.75)
