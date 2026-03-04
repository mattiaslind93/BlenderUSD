"""
EditLayerManager - Manages edit layers for pipeline workflows.

An edit layer is a USD sublayer file on disk where Blender writes its changes.
Other artists (Maya/Houdini) can see these changes by referencing the same stage.
This is analogous to Maya's "Edit Target" concept.

Workflow:
1. Artist opens a shared USD stage
2. Creates or selects an edit layer (.usd file)
3. Edit layer is inserted as the strongest sublayer (highest opinion)
4. All Blender edits (transforms, overrides) write to this layer
5. "Save Edit Layer" writes the layer to disk
6. Other artists see the changes when they reload their stage
"""

import os
from typing import Optional

from pxr import Sdf, Usd


class EditLayerManager:
    """Manages edit layers for all stages in the cache."""

    _instance: Optional["EditLayerManager"] = None

    def __init__(self):
        # stage_id -> Sdf.Layer
        self._edit_layers: dict[str, Sdf.Layer] = {}
        # stage_id -> filepath on disk
        self._edit_layer_paths: dict[str, str] = {}

    @classmethod
    def get(cls) -> "EditLayerManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def clear_all(cls):
        if cls._instance is not None:
            cls._instance._edit_layers.clear()
            cls._instance._edit_layer_paths.clear()
            cls._instance = None

    def create_edit_layer(self, stage: Usd.Stage, stage_id: str,
                          filepath: str) -> Sdf.Layer:
        """Create a new edit layer file and attach it to the stage.

        The edit layer is inserted as the strongest sublayer (index 0)
        in the stage's root layer, giving it highest opinion.

        Args:
            stage: The USD stage to attach the edit layer to.
            stage_id: UUID of the stage in StageCache.
            filepath: Path where the .usd edit layer will be saved.

        Returns:
            The created Sdf.Layer.
        """
        # Create the layer file
        layer = Sdf.Layer.CreateNew(filepath)
        if layer is None:
            raise RuntimeError(f"Failed to create edit layer: {filepath}")

        # Add a comment identifying this as a Blender edit layer
        layer.comment = "BlenderUSD edit layer - pipeline overrides from Blender"

        # Save the empty layer to disk
        layer.Save()

        # Insert as strongest sublayer in the root layer
        root_layer = stage.GetRootLayer()
        sub_paths = root_layer.subLayerPaths

        # Check if already added
        if filepath not in sub_paths:
            root_layer.subLayerPaths.insert(0, filepath)

        # Track it
        self._edit_layers[stage_id] = layer
        self._edit_layer_paths[stage_id] = filepath

        # Set as edit target
        stage.SetEditTarget(Usd.EditTarget(layer))

        return layer

    def open_edit_layer(self, stage: Usd.Stage, stage_id: str,
                        filepath: str) -> Sdf.Layer:
        """Open an existing edit layer file and attach it to the stage.

        Args:
            stage: The USD stage to attach the edit layer to.
            stage_id: UUID of the stage in StageCache.
            filepath: Path to the existing .usd edit layer file.

        Returns:
            The opened Sdf.Layer.
        """
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Edit layer not found: {filepath}")

        layer = Sdf.Layer.FindOrOpen(filepath)
        if layer is None:
            raise RuntimeError(f"Failed to open edit layer: {filepath}")

        # Insert as strongest sublayer if not already there
        root_layer = stage.GetRootLayer()
        if filepath not in root_layer.subLayerPaths:
            root_layer.subLayerPaths.insert(0, filepath)

        # Track it
        self._edit_layers[stage_id] = layer
        self._edit_layer_paths[stage_id] = filepath

        # Set as edit target
        stage.SetEditTarget(Usd.EditTarget(layer))

        return layer

    def get_edit_layer(self, stage_id: str) -> Optional[Sdf.Layer]:
        """Get the edit layer for a stage, or None if none is set."""
        return self._edit_layers.get(stage_id)

    def get_edit_layer_path(self, stage_id: str) -> str:
        """Get the file path of the edit layer, or empty string."""
        return self._edit_layer_paths.get(stage_id, "")

    def has_edit_layer(self, stage_id: str) -> bool:
        """Check if a stage has an edit layer attached."""
        return stage_id in self._edit_layers

    def save_edit_layer(self, stage_id: str) -> bool:
        """Save the edit layer to disk.

        Returns:
            True if saved successfully, False otherwise.
        """
        layer = self._edit_layers.get(stage_id)
        if layer is None:
            return False

        try:
            layer.Save()
            return True
        except Exception as e:
            print(f"[BlenderUSD] Failed to save edit layer: {e}")
            return False

    def has_unsaved_changes(self, stage_id: str) -> bool:
        """Check if the edit layer has unsaved modifications."""
        layer = self._edit_layers.get(stage_id)
        if layer is None:
            return False
        return layer.dirty

    def remove_edit_layer(self, stage: Usd.Stage, stage_id: str):
        """Detach and remove the edit layer from a stage.

        Note: Does NOT delete the file from disk.
        """
        filepath = self._edit_layer_paths.get(stage_id, "")
        if filepath:
            root_layer = stage.GetRootLayer()
            sub_paths = list(root_layer.subLayerPaths)
            if filepath in sub_paths:
                sub_paths.remove(filepath)
                root_layer.subLayerPaths = sub_paths

        # Reset edit target to root layer
        stage.SetEditTarget(stage.GetRootLayer())

        # Clean up tracking
        self._edit_layers.pop(stage_id, None)
        self._edit_layer_paths.pop(stage_id, None)

    def get_edit_target_layer(self, stage: Usd.Stage,
                              stage_id: str) -> Sdf.Layer:
        """Get the layer that edits should be written to.

        Returns the edit layer if one is set, otherwise the session layer.
        This is the primary API for other modules to determine where
        to write overrides.
        """
        edit_layer = self._edit_layers.get(stage_id)
        if edit_layer is not None:
            return edit_layer
        return stage.GetSessionLayer()

    def serialize(self) -> dict:
        """Serialize edit layer state for persistence."""
        data = {}
        for stage_id, filepath in self._edit_layer_paths.items():
            data[stage_id] = filepath
        return data

    def restore(self, data: dict, stage_cache):
        """Restore edit layers from serialized data.

        Args:
            data: Dict mapping stage_id -> edit_layer_path.
            stage_cache: StageCache instance to look up stages.
        """
        for stage_id, filepath in data.items():
            if not filepath or not os.path.exists(filepath):
                continue

            entry = stage_cache.get_entry(stage_id)
            if entry is None:
                continue

            try:
                self.open_edit_layer(entry.stage, stage_id, filepath)
            except Exception as e:
                print(f"[BlenderUSD] Failed to restore edit layer "
                      f"{filepath}: {e}")
