"""Blender-owned timers and exit hooks for Core's retained window contract.

Importing this module does not load Blender or AuroraView. Core discovers the
process-wide provider only when a caller explicitly constructs a retained view.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

from .runtime import require_main_thread


class BlenderRetainedHost:
    """Implement Core's retained host protocol using Blender's public API."""

    name = "blender"
    requires_main_interpreter = False
    polls_on_host_timer = True

    def __init__(self, bpy: Any = None):
        self._bpy = bpy
        self._on_exit: Callable[[], None] | None = None
        self._exit_handler: Callable[..., None] | None = None
        self._exiting = False

    def _module(self) -> Any:
        if self._bpy is None:
            self._bpy = importlib.import_module("bpy")
        return self._bpy

    def detect(self) -> bool:
        """Probe Blender only when Core asks to resolve an active host."""
        try:
            self._module()
        except ImportError:
            return False
        return True

    def install_exit_hook(self, on_exit: Callable[[], None]) -> None:
        """Install one owned exit callback; repeated installations replace its target."""
        require_main_thread()
        handlers = self._module().app.handlers
        if not hasattr(handlers, "exit_pre"):
            raise RuntimeError("Blender exit_pre is required for retained windows")
        self._on_exit = on_exit
        if self._exit_handler is None:

            def exit_handler(_user_exit: bool) -> None:
                self._exiting = True
                try:
                    callback = self._on_exit
                    if callback is not None:
                        callback()
                finally:
                    self._exiting = False

            self._exit_handler = handlers.persistent(exit_handler)
        if self._exit_handler not in handlers.exit_pre:
            handlers.exit_pre.append(self._exit_handler)

    def release_exit_hook(self) -> None:
        """Release only this provider's callback without disrupting exit iteration."""
        require_main_thread()
        self._on_exit = None
        handler = self._exit_handler
        if handler is None:
            return
        handlers = getattr(self._module().app.handlers, "exit_pre", ())
        if not self._exiting and handler in handlers:
            handlers.remove(handler)
        self._exit_handler = None

    def start_poll(self, poll: Callable[[], bool]) -> Callable[[], float | None]:
        """Run completion checks on Blender's main-thread timer until finished."""
        require_main_thread()

        def timer() -> float | None:
            return None if poll() else 0.02

        self._module().app.timers.register(timer, first_interval=0.02, persistent=True)
        return timer

    def stop_poll(self, handle: Callable[[], float | None]) -> None:
        """Cancel an owned timer, including repeated cleanup after completion."""
        require_main_thread()
        timers = self._module().app.timers
        if timers.is_registered(handle):
            timers.unregister(handle)


_host = BlenderRetainedHost()


def get_retained_host() -> BlenderRetainedHost:
    """Return one provider so multiple retained windows share exit ownership."""
    return _host
