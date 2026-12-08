"""Owned Blender scene notifications, independent of Core's signal transport."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from .scheduler import require_main_thread

logger = logging.getLogger(__name__)
_EVENTS = frozenset(("frame_change_post", "depsgraph_update_post"))


class BlenderSceneEvents:
    """Attach only owned native callbacks and detach them on session teardown.

    Handlers run synchronously on Blender's owner thread. Consumers may forward
    their small payloads through Core signals or a view's public ``emit`` API.
    """

    def __init__(self, bpy: Any):
        self._bpy = bpy
        self._handlers: dict[str, Callable] = {}
        self._callbacks: dict[str, list[Callable]] = {}
        self._disposed = False

    @property
    def is_disposed(self) -> bool:
        return self._disposed

    def watch(self, event: str, callback: Callable) -> Callable[[], None]:
        require_main_thread()
        if self._disposed:
            raise RuntimeError("Blender scene events are disposed")
        if event not in _EVENTS or not callable(callback):
            raise ValueError("Use a supported Blender scene event and callable")
        callbacks = self._callbacks.get(event, [])
        if event not in self._handlers:

            def handler(scene, *_args):
                require_main_thread()
                if self._disposed:
                    return
                payload = {"scene": scene.name, "frame": scene.frame_current}
                for receiver in tuple(self._callbacks.get(event, ())):
                    try:
                        receiver(dict(payload))
                    except Exception:
                        logger.exception("Blender scene callback failed for %s", event)

            getattr(self._bpy.app.handlers, event).append(handler)
            self._handlers[event] = handler
        if callback not in callbacks:
            callbacks.append(callback)
        self._callbacks[event] = callbacks

        def disconnect():
            require_main_thread()
            receivers = self._callbacks.get(event, [])
            if callback in receivers:
                receivers.remove(callback)
            if not receivers:
                self._detach(event)

        return disconnect

    def _detach(self, event: str) -> None:
        handler = self._handlers.get(event)
        if handler is not None:
            native = getattr(self._bpy.app.handlers, event)
            if handler in native:
                native.remove(handler)
            self._handlers.pop(event, None)
        self._callbacks.pop(event, None)

    def dispose(self) -> None:
        require_main_thread()
        self._disposed = True
        for event in tuple(self._handlers):
            self._detach(event)
