"""
FileWatcher - Monitors USD files on disk for external changes.

Uses polling (os.stat mtime) for cross-platform compatibility.
Registers as a bpy.app.timers callback that checks at a configurable interval.
When changes are detected, it can either notify the user or auto-reload.
"""

import os
import time
from typing import Callable, Optional

import bpy


class FileWatcher:
    """Monitors files for external modifications using mtime polling."""

    _instance: Optional["FileWatcher"] = None
    _timer_registered: bool = False

    def __init__(self):
        # filepath -> last known mtime
        self._mtimes: dict[str, float] = {}
        # filepath -> set of (stage_id, callback) tuples
        self._watchers: dict[str, set] = {}
        # Pending changes that haven't been handled yet
        self._pending_changes: list[tuple[str, str]] = []  # (stage_id, filepath)

    @classmethod
    def get(cls) -> "FileWatcher":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def clear_all(cls):
        if cls._instance is not None:
            cls._instance.stop()
            cls._instance._mtimes.clear()
            cls._instance._watchers.clear()
            cls._instance._pending_changes.clear()
            cls._instance = None

    def watch_stage_files(self, stage_id: str, filepaths: list[str],
                          callback: Callable):
        """Start watching a list of files associated with a stage.

        Args:
            stage_id: UUID of the stage these files belong to.
            filepaths: List of file paths to watch (root layer + sublayers).
            callback: Called with (stage_id, changed_filepath) when a change
                      is detected.
        """
        for filepath in filepaths:
            if not filepath or not os.path.exists(filepath):
                continue

            # Record current mtime
            try:
                self._mtimes[filepath] = os.path.getmtime(filepath)
            except OSError:
                continue

            # Register watcher
            if filepath not in self._watchers:
                self._watchers[filepath] = set()
            self._watchers[filepath].add((stage_id, callback))

        # Start the timer if not already running
        self._ensure_timer()

    def unwatch_stage(self, stage_id: str):
        """Stop watching all files for a specific stage."""
        empty_paths = []
        for filepath, watchers in self._watchers.items():
            watchers_to_remove = {w for w in watchers if w[0] == stage_id}
            watchers -= watchers_to_remove
            if not watchers:
                empty_paths.append(filepath)

        for filepath in empty_paths:
            del self._watchers[filepath]
            self._mtimes.pop(filepath, None)

        # Stop timer if nothing to watch
        if not self._watchers:
            self.stop()

    def update_mtime(self, filepath: str):
        """Update the stored mtime for a file (call after reload)."""
        if filepath and os.path.exists(filepath):
            try:
                self._mtimes[filepath] = os.path.getmtime(filepath)
            except OSError:
                pass

    def update_stage_mtimes(self, stage_id: str, filepaths: list[str]):
        """Update mtimes for all files of a stage (call after reload)."""
        for filepath in filepaths:
            self.update_mtime(filepath)

    def get_pending_changes(self) -> list[tuple[str, str]]:
        """Get and clear pending file changes.

        Returns:
            List of (stage_id, filepath) tuples for files that changed.
        """
        changes = self._pending_changes.copy()
        self._pending_changes.clear()
        return changes

    def has_pending_changes(self, stage_id: str = "") -> bool:
        """Check if there are pending changes, optionally for a specific stage."""
        if not stage_id:
            return len(self._pending_changes) > 0
        return any(sid == stage_id for sid, _ in self._pending_changes)

    def check_now(self) -> list[tuple[str, str]]:
        """Manually check all watched files for changes.

        Returns:
            List of (stage_id, filepath) tuples for files that changed.
        """
        changed = []

        for filepath, watchers in list(self._watchers.items()):
            if not os.path.exists(filepath):
                continue

            try:
                current_mtime = os.path.getmtime(filepath)
            except OSError:
                continue

            stored_mtime = self._mtimes.get(filepath, 0)
            if current_mtime > stored_mtime:
                self._mtimes[filepath] = current_mtime

                for stage_id, callback in watchers:
                    changed.append((stage_id, filepath))
                    try:
                        callback(stage_id, filepath)
                    except Exception as e:
                        print(f"[BlenderUSD] File watcher callback error: {e}")

        return changed

    def _timer_callback(self) -> Optional[float]:
        """Timer callback - checks files and returns next interval."""
        if not self._watchers:
            self._timer_registered = False
            return None  # Stop the timer

        changes = self.check_now()
        if changes:
            self._pending_changes.extend(changes)
            # Tag viewport for redraw to show status update
            for window in bpy.context.window_manager.windows:
                for area in window.screen.areas:
                    if area.type == 'VIEW_3D':
                        area.tag_redraw()

        # Return interval in seconds
        prefs = bpy.context.preferences.addons.get("blender_usd")
        interval = 2.0
        if prefs:
            interval = getattr(prefs.preferences, 'file_watch_interval', 2.0)
        return interval

    def _ensure_timer(self):
        """Start the polling timer if not already running."""
        if not self._timer_registered:
            prefs = bpy.context.preferences.addons.get("blender_usd")
            interval = 2.0
            if prefs:
                interval = getattr(prefs.preferences, 'file_watch_interval', 2.0)

            bpy.app.timers.register(
                self._timer_callback,
                first_interval=interval,
                persistent=True,
            )
            self._timer_registered = True

    def stop(self):
        """Stop the file watcher timer."""
        if self._timer_registered:
            try:
                if bpy.app.timers.is_registered(self._timer_callback):
                    bpy.app.timers.unregister(self._timer_callback)
            except Exception:
                pass
            self._timer_registered = False
