"""
Lightweight thread-safe Event Bus so all sections (Updater, VxKex, Mods Store,
Video Game Patches) stay synchronized whenever a fix or install finishes.
"""

import threading


class EventBus:
    def __init__(self, tk_root=None):
        self._root = tk_root
        self._lock = threading.Lock()
        self._listeners = {}

    def attach_root(self, tk_root):
        self._root = tk_root

    def subscribe(self, event_name, callback):
        with self._lock:
            self._listeners.setdefault(event_name, [])
            if callback not in self._listeners[event_name]:
                self._listeners[event_name].append(callback)

    def unsubscribe(self, event_name, callback):
        with self._lock:
            cbs = self._listeners.get(event_name, [])
            if callback in cbs:
                cbs.remove(callback)

    def emit(self, event_name, payload=None):
        """Dispatch event safely on the Tk main thread when available."""
        with self._lock:
            callbacks = list(self._listeners.get(event_name, []))
        if not callbacks:
            return

        def _dispatch():
            for cb in callbacks:
                try:
                    cb(payload)
                except Exception:
                    pass

        if self._root is not None:
            try:
                self._root.after(0, _dispatch)
                return
            except Exception:
                pass
        _dispatch()
