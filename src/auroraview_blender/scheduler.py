"""Blender's bounded owner-thread timer and callback queue."""

from __future__ import annotations

import logging
import queue
import threading
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


def require_main_thread() -> None:
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError("This Blender operation must run on the main thread")


class BlenderScheduler:
    """One Blender timer drains a bounded thread-safe queue.

    start/stop touch bpy only on the main thread. submit never calls bpy, so RPC
    delivery from a WebView thread cannot register a Blender timer off-thread.
    """

    def __init__(self, bpy: Any, interval: float = 0.01, batch_size: int = 32):
        if interval <= 0 or batch_size < 1:
            raise ValueError("interval and batch_size must be positive")
        self._bpy = bpy
        self._interval = interval
        self._batch_size = batch_size
        self._queue: queue.Queue[Callable[[], None]] = queue.Queue(maxsize=1024)
        self._lock = threading.Lock()
        self._running = False
        self._generation = 0
        self._callback = self._tick
        self.last_error: str | None = None
        self._pumps: list[Callable[[], None]] = []

    def add_pump(self, callback: Callable[[], None]) -> None:
        """Attach a host-owned, nonblocking pump to the existing main timer."""
        require_main_thread()
        if not callable(callback):
            raise TypeError("pump must be callable")
        if callback not in self._pumps:
            if len(self._pumps) >= 8:
                raise RuntimeError("Blender host pump limit reached")
            self._pumps.append(callback)

    def remove_pump(self, callback: Callable[[], None]) -> None:
        require_main_thread()
        if callback in self._pumps:
            self._pumps.remove(callback)

    @property
    def running(self) -> bool:
        return self._running

    @property
    def pending(self) -> int:
        return self._queue.qsize()

    def start(self) -> None:
        require_main_thread()
        if self._bpy.app.background:
            raise RuntimeError("AuroraView Blender requires an interactive GUI session")
        with self._lock:
            if self._running:
                return
            self._bpy.app.timers.register(
                self._callback, first_interval=self._interval, persistent=False
            )
            self._generation += 1
            self._running = True

    def submit(self, callback: Callable[[], None]) -> None:
        self._submit(callback)

    def dispatcher(self) -> Callable[[Callable[[], None]], None]:
        """Bind a Core dispatcher to this registration, never a later file/session."""
        require_main_thread()
        with self._lock:
            if not self._running:
                raise RuntimeError("Blender session is closed")
            generation = self._generation

        def dispatch(callback: Callable[[], None]) -> None:
            self._submit(callback, generation)

        return dispatch

    def _submit(self, callback: Callable[[], None], generation: int | None = None) -> None:
        if not callable(callback):
            raise TypeError("callback must be callable")
        with self._lock:
            if not self._running:
                raise RuntimeError("Blender session is closed")
            if generation is not None and generation != self._generation:
                raise RuntimeError("Blender dispatcher belongs to an expired session")
            try:
                self._queue.put_nowait(callback)
            except queue.Full as exc:
                raise RuntimeError("Blender callback queue is full") from exc

    def _tick(self) -> float | None:
        require_main_thread()
        if not self._running:
            return None
        for _ in range(self._batch_size):
            try:
                callback = self._queue.get_nowait()
            except queue.Empty:
                break
            try:
                callback()
            except Exception as exc:
                self.last_error = str(exc)
                logger.exception("Blender callback failed")
            if not self._running:
                return None
        for pump in tuple(self._pumps):
            try:
                pump()
            except Exception as exc:
                self.last_error = str(exc)
                logger.exception("Blender host pump failed")
            if not self._running:
                return None
        return self._interval

    def stop(self) -> None:
        require_main_thread()
        detached = []
        try:
            with self._lock:
                self._running = False
                try:
                    if self._bpy.app.timers.is_registered(self._callback):
                        self._bpy.app.timers.unregister(self._callback)
                finally:
                    while True:
                        try:
                            detached.append(self._queue.get_nowait())
                        except queue.Empty:
                            break
        finally:
            detached.clear()  # Callable finalizers may reenter the scheduler.
