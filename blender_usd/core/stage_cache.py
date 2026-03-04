"""
StageCache - Singleton that manages all USD Stage instances.

Each stage is identified by a UUID string. The cache maps UUIDs to StageEntry
objects containing the Usd.Stage plus metadata about the stage's state.
"""

import os
import uuid
from dataclasses import dataclass, field
from typing import Optional

from pxr import Usd, Sdf, UsdGeom


@dataclass
class StageEntry:
    """Metadata and state for a cached USD stage."""
    stage: Usd.Stage
    root_layer_path: str  # Empty string for in-memory stages
    session_layer: Sdf.Layer
    dirty: bool = False
    last_frame: float = -1.0
    collection_name: str = ""  # Root Blender collection name for this stage
    muted_layers: list = field(default_factory=list)

    # Pipeline features
    edit_layer_path: str = ""  # Path to the edit layer file on disk
    auto_reload: bool = False  # Auto-reload when files change on disk
    is_synced: bool = True  # True if disk files match our cache

    @property
    def display_name(self) -> str:
        if self.root_layer_path:
            return os.path.basename(self.root_layer_path)
        return "In-Memory Stage"

    @property
    def up_axis(self) -> str:
        return UsdGeom.GetStageUpAxis(self.stage)

    @property
    def meters_per_unit(self) -> float:
        return UsdGeom.GetStageMetersPerUnit(self.stage)

    @property
    def time_codes_per_second(self) -> float:
        return self.stage.GetTimeCodesPerSecond()

    @property
    def start_time_code(self) -> float:
        return self.stage.GetStartTimeCode()

    @property
    def end_time_code(self) -> float:
        return self.stage.GetEndTimeCode()


class StageCache:
    """Singleton that holds all active Usd.Stage instances."""

    _instance: Optional["StageCache"] = None
    _stages: dict[str, StageEntry]

    def __init__(self):
        self._stages = {}

    @classmethod
    def get(cls) -> "StageCache":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def clear_all(cls):
        if cls._instance is not None:
            cls._instance._stages.clear()
            cls._instance = None

    def open_stage(self, filepath: str, load_all: bool = True) -> str:
        """Open a USD stage from a file path. Returns a stage UUID."""
        load_set = Usd.Stage.LoadAll if load_all else Usd.Stage.LoadNone
        stage = Usd.Stage.Open(filepath, load_set)
        if stage is None:
            raise RuntimeError(f"Failed to open USD stage: {filepath}")

        stage_id = str(uuid.uuid4())
        entry = StageEntry(
            stage=stage,
            root_layer_path=filepath,
            session_layer=stage.GetSessionLayer(),
        )
        self._stages[stage_id] = entry
        return stage_id

    def create_stage(self) -> str:
        """Create a new in-memory USD stage. Returns a stage UUID."""
        stage = Usd.Stage.CreateInMemory()
        stage_id = str(uuid.uuid4())
        entry = StageEntry(
            stage=stage,
            root_layer_path="",
            session_layer=stage.GetSessionLayer(),
        )
        self._stages[stage_id] = entry
        return stage_id

    def get_entry(self, stage_id: str) -> Optional[StageEntry]:
        """Get a StageEntry by UUID, or None if not found."""
        return self._stages.get(stage_id)

    def get_stage(self, stage_id: str) -> Optional[Usd.Stage]:
        """Get a Usd.Stage by UUID, or None if not found."""
        entry = self._stages.get(stage_id)
        return entry.stage if entry else None

    def close_stage(self, stage_id: str):
        """Close and remove a stage from the cache."""
        # Clean up file watcher
        from .file_watcher import FileWatcher
        FileWatcher.get().unwatch_stage(stage_id)

        # Clean up edit layer
        from .edit_layer import EditLayerManager
        elm = EditLayerManager.get()
        if elm.has_edit_layer(stage_id):
            entry = self._stages.get(stage_id)
            if entry:
                elm.remove_edit_layer(entry.stage, stage_id)

        self._stages.pop(stage_id, None)

    def all_stage_ids(self) -> list[str]:
        """Return all registered stage UUIDs."""
        return list(self._stages.keys())

    def all_entries(self) -> list[tuple[str, StageEntry]]:
        """Return all (stage_id, entry) pairs."""
        return list(self._stages.items())

    def save_stage(self, stage_id: str, filepath: Optional[str] = None):
        """Save a stage's root layer to disk."""
        entry = self._stages.get(stage_id)
        if entry is None:
            raise KeyError(f"Stage not found: {stage_id}")

        if filepath:
            entry.stage.GetRootLayer().Export(filepath)
            entry.root_layer_path = filepath
        elif entry.root_layer_path:
            entry.stage.GetRootLayer().Save()
        else:
            raise RuntimeError("No file path specified for in-memory stage")

        entry.dirty = False

    def reload_stage(self, stage_id: str):
        """Reload a stage from its root layer file."""
        entry = self._stages.get(stage_id)
        if entry is None:
            raise KeyError(f"Stage not found: {stage_id}")
        if not entry.root_layer_path:
            raise RuntimeError("Cannot reload an in-memory stage")

        entry.stage.Reload()
        entry.last_frame = -1.0
        entry.is_synced = True

        # Update file watcher mtimes after reload
        from .file_watcher import FileWatcher
        watcher = FileWatcher.get()
        watcher.update_stage_mtimes(stage_id, self.get_referenced_files(stage_id))

    def get_referenced_files(self, stage_id: str) -> list[str]:
        """Get all file paths referenced by a stage (root + sublayers + references).

        Returns:
            List of absolute file paths used by this stage.
        """
        entry = self._stages.get(stage_id)
        if entry is None:
            return []

        files = set()
        stage = entry.stage

        # Root layer
        if entry.root_layer_path:
            files.add(os.path.abspath(entry.root_layer_path))

        # Walk all layers used by the stage
        try:
            used_layers = stage.GetUsedLayers()
            for layer in used_layers:
                if layer.realPath:
                    files.add(os.path.abspath(layer.realPath))
        except Exception:
            pass

        # Exclude the edit layer from watching (we own that file)
        from .edit_layer import EditLayerManager
        edit_path = EditLayerManager.get().get_edit_layer_path(stage_id)
        if edit_path:
            files.discard(os.path.abspath(edit_path))

        return list(files)

    def setup_file_watching(self, stage_id: str, callback):
        """Start watching all files for a stage.

        Args:
            stage_id: Stage UUID.
            callback: Called with (stage_id, changed_filepath) on changes.
        """
        files = self.get_referenced_files(stage_id)
        if files:
            from .file_watcher import FileWatcher
            FileWatcher.get().watch_stage_files(stage_id, files, callback)

    def mark_out_of_date(self, stage_id: str):
        """Mark a stage as having out-of-date files on disk."""
        entry = self._stages.get(stage_id)
        if entry:
            entry.is_synced = False

    def serialize(self) -> list[dict]:
        """Serialize stage configuration for save/load persistence."""
        from .edit_layer import EditLayerManager
        elm = EditLayerManager.get()

        data = []
        for stage_id, entry in self._stages.items():
            data.append({
                "stage_id": stage_id,
                "root_layer_path": entry.root_layer_path,
                "collection_name": entry.collection_name,
                "muted_layers": entry.muted_layers,
                "edit_layer_path": elm.get_edit_layer_path(stage_id),
                "auto_reload": entry.auto_reload,
            })
        return data

    def restore(self, data: list[dict]):
        """Restore stages from serialized configuration."""
        from .edit_layer import EditLayerManager
        elm = EditLayerManager.get()

        for item in data:
            filepath = item.get("root_layer_path", "")
            if not filepath:
                continue

            try:
                stage_id = item["stage_id"]
                stage = Usd.Stage.Open(filepath)
                if stage is None:
                    print(f"[BlenderUSD] Warning: Could not open {filepath} "
                          f"- file may have been moved or deleted")
                    continue

                entry = StageEntry(
                    stage=stage,
                    root_layer_path=filepath,
                    session_layer=stage.GetSessionLayer(),
                    collection_name=item.get("collection_name", ""),
                    muted_layers=item.get("muted_layers", []),
                    auto_reload=item.get("auto_reload", False),
                )

                # Re-apply muted layers
                for layer_id in entry.muted_layers:
                    stage.MuteLayer(layer_id)

                self._stages[stage_id] = entry

                # Restore edit layer if one was set
                edit_layer_path = item.get("edit_layer_path", "")
                if edit_layer_path and os.path.exists(edit_layer_path):
                    try:
                        elm.open_edit_layer(stage, stage_id, edit_layer_path)
                        entry.edit_layer_path = edit_layer_path
                    except Exception as e:
                        print(f"[BlenderUSD] Failed to restore edit layer "
                              f"{edit_layer_path}: {e}")

            except Exception as e:
                print(f"[BlenderUSD] Failed to restore stage {filepath}: {e}")
