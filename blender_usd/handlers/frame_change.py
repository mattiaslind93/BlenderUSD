"""
Frame change handler - updates time-varying USD data when the frame changes.
"""

import bpy
from ..core.stage_cache import StageCache
from ..core.prim_materializer import PrimMaterializer
from ..core.time_sync import frame_to_time_code


@bpy.app.handlers.persistent
def on_frame_change(scene, depsgraph):
    """Update all USD-managed objects for the current frame."""
    prefs = bpy.context.preferences.addons.get("blender_usd")
    if prefs and not prefs.preferences.update_on_frame_change:
        return

    cache = StageCache.get()
    time_code = frame_to_time_code(scene.frame_current)

    for stage_id, entry in cache.all_entries():
        if entry.last_frame == scene.frame_current:
            continue

        materializer = PrimMaterializer(stage_id)
        materializer.update_time(bpy.context, time_code)
        entry.last_frame = scene.frame_current


def register():
    bpy.app.handlers.frame_change_post.append(on_frame_change)


def unregister():
    if on_frame_change in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(on_frame_change)
