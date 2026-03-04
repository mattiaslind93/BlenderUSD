"""
Depsgraph handler - syncs Blender transforms back to USD edit/session layers.

When a USD-managed object is moved in Blender, the transform change is
written to the stage's edit layer (pipeline file on disk) or session layer.
"""

import bpy
from ..core.stage_cache import StageCache
from ..core import prim_sync

# Guard against recursive calls
_updating = False


@bpy.app.handlers.persistent
def on_depsgraph_update(scene, depsgraph):
    """Write transform changes from Blender objects back to USD layers."""
    global _updating
    if _updating:
        return

    prefs = bpy.context.preferences.addons.get("blender_usd")
    if prefs and not prefs.preferences.sync_transforms:
        return

    cache = StageCache.get()
    if not cache.all_stage_ids():
        return

    _updating = True
    try:
        for update in depsgraph.updates:
            if not isinstance(update.id, bpy.types.Object):
                continue

            obj = update.id
            if not obj.get("usd_is_managed", False):
                continue

            if not update.is_updated_transform:
                continue

            stage_id = obj.get("usd_stage_id", "")
            entry = cache.get_entry(stage_id)
            if entry is None:
                continue

            # Write to edit layer (or session layer if no edit layer)
            prim_sync.sync_blender_to_usd(
                obj, entry.stage, stage_id
            )
            entry.dirty = True
    finally:
        _updating = False


def register():
    bpy.app.handlers.depsgraph_update_post.append(on_depsgraph_update)


def unregister():
    if on_depsgraph_update in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(on_depsgraph_update)
