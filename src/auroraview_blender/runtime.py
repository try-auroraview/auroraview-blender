"""Blender-owned scheduling and session resources, with no private WebView engine."""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import Callable
from typing import Any

from .scene_events import BlenderSceneEvents
from .scheduler import BlenderScheduler, require_main_thread

logger = logging.getLogger(__name__)


def capabilities(platform: str | None = None) -> dict[str, Any]:
    """Report implemented routes without claiming platform GUI certification."""
    platform = sys.platform if platform is None else platform
    supported = platform == "win32"
    return {
        "host": "blender",
        "platform": platform,
        "main_thread_dispatch": True,
        "native_tools_panel": True,
        "native_tools_require_core": False,
        "native_panel_embedding": False,
        "window_mode": "floating",
        "window_route_available": supported,
        "window_route_verified": False,
        "reason": (
            "Windows owner-thread route requires the patched AuroraView Core"
            if supported
            else "A nonblocking native WebView route is not validated on this platform"
        ),
    }


_DEFAULT_HTML = """<!doctype html><html><meta charset="utf-8">
<title>AuroraView Blender</title><body><h1>AuroraView Blender</h1>
<button id="inspect">Read Blender context</button><pre id="result">Bridge waiting</pre>
<script>
document.getElementById('inspect').onclick = async () => {
  try {
    const value = await window.auroraview.call('blender.context');
    document.getElementById('result').textContent = JSON.stringify(value, null, 2);
  } catch (error) { document.getElementById('result').textContent = String(error); }
};
</script></body></html>"""


class BlenderSession:
    """Own Blender callbacks and view references; Core owns transport/lifecycle."""

    def __init__(self, bpy: Any, view_factory: Callable[..., Any] | None = None):
        self.bpy = bpy
        self.scheduler = BlenderScheduler(bpy)
        self.events = BlenderSceneEvents(bpy)
        self.views: dict[str, Any] = {}
        self._view_factory = view_factory

    def start(self) -> None:
        require_main_thread()
        if not self.scheduler.running and self.views:
            # A failed close may retain a live view bound to the old generation.
            # Complete that cleanup before any new host work can be accepted.
            self.stop()
        self.scheduler.start()
        if self.events.is_disposed:
            self.events = BlenderSceneEvents(self.bpy)

    def context(self) -> dict[str, Any]:
        require_main_thread()
        return {
            "host": "blender",
            "version": self.bpy.app.version_string,
            "main_thread": True,
            "selected_objects": [obj.name for obj in self.bpy.context.selected_objects],
        }

    def open(
        self,
        view_id: str = "main",
        *,
        configure: Callable[[Any], None] | None = None,
        **options: Any,
    ) -> Any:
        """Open a view, configuring its public Core API before native show.

        ``configure(view)`` runs synchronously on Blender's main thread after
        the call/event dispatchers and default binding are installed, before
        ``show(wait=False)``. Use it to bind commands and events; do not show
        or close the view in this callback.

        A live ``view_id`` is returned unchanged: neither ``configure`` nor
        new options are applied. After close (or a dead view), a fresh view is
        created; supply ``configure`` again to register its bindings. The
        callback is not stored by the session. On failure the new view is
        closed; if close itself fails, it is retained for ``close``/``stop``
        to retry. The already-started session and other views remain owned.
        """
        require_main_thread()
        if configure is not None and not callable(configure):
            raise TypeError("configure must be callable or None")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", view_id):
            raise ValueError(
                "view_id must contain 1–64 letters, digits, dots, dashes or underscores"
            )
        report = capabilities()
        if not report["window_route_available"]:
            raise RuntimeError(report["reason"])
        if not self.scheduler.running:
            raise RuntimeError("Register the Blender session before opening a view")
        existing = self.views.get(view_id)
        if existing is not None and existing.is_alive():
            return existing
        if existing is not None:
            self.close(view_id)
        factory = self._view_factory
        if factory is None:
            from auroraview import WebView

            if not all(
                callable(getattr(WebView, method, None))
                for method in ("set_call_dispatcher", "set_event_dispatcher", "request_close")
            ):
                raise RuntimeError(
                    "Install an AuroraView Core build with the host lifecycle contract"
                )
            factory = WebView
        options.setdefault("title", "AuroraView Blender · " + view_id)
        if "html" not in options and "url" not in options:
            options["html"] = _DEFAULT_HTML
        options["dcc_mode"] = True
        view = factory(**options)
        try:
            # Require the shared contract explicitly rather than monkeypatching
            # private Core fields or creating a second bridge in this package.
            dispatcher = self.scheduler.dispatcher()
            view.set_call_dispatcher(dispatcher)
            view.set_event_dispatcher(dispatcher)
            view.bind_call("blender.context", self.context)
            if configure is not None:
                configure(view)
            view.show(wait=False)
        except BaseException:
            try:
                view.request_close()
            except BaseException:
                # Keep ownership when Core reports incomplete close delivery.
                self.views[view_id] = view
                raise
            raise
        self.views[view_id] = view
        return view

    def close(self, view_id: str) -> None:
        require_main_thread()
        view = self.views.get(view_id)
        if view is not None:
            view.request_close()
            self.views.pop(view_id, None)

    def stop(self) -> None:
        require_main_thread()
        errors = []
        try:
            for view_id in list(self.views):
                try:
                    self.close(view_id)
                except Exception as exc:
                    errors.append(exc)
        finally:
            try:
                self.events.dispose()
            finally:
                self.scheduler.stop()
        if errors:
            raise RuntimeError("Could not close all AuroraView windows") from errors[0]
