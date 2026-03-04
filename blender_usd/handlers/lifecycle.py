"""
Lifecycle handlers - save/load persistence for USD stage state.
"""

import json
import bpy
from ..core.stage_cache import StageCache


@bpy.app.handlers.persistent
def on_save_pre(filepath):
    """Serialize stage configuration before saving the .blend file."""
    cache = StageCache.get()
    data = cache.serialize()
    if data:
        bpy.context.scene["_usd_stage_cache"] = json.dumps(data)
    elif "_usd_stage_cache" in bpy.context.scene:
        del bpy.context.scene["_usd_stage_cache"]


@bpy.app.handlers.persistent
def on_load_post(filepath):
    """Restore USD stages after loading a .blend file."""
    cache = StageCache.get()
    cache._stages.clear()

    scene = bpy.context.scene
    raw = scene.get("_usd_stage_cache")
    if not raw:
        return

    try:
        data = json.loads(raw)
        cache.restore(data)

        # Sync with scene properties
        usd_props = scene.usd
        for stage_id, entry in cache.all_entries():
            found = False
            for item in usd_props.stages:
                if item.stage_id == stage_id:
                    found = True
                    break
            if not found:
                item = usd_props.stages.add()
                item.stage_id = stage_id
                item.filepath = entry.root_layer_path
                item.display_name = entry.display_name
                item.collection_name = entry.collection_name

    except Exception as e:
        print(f"[BlenderUSD] Failed to restore stages: {e}")


def register():
    bpy.app.handlers.save_pre.append(on_save_pre)
    bpy.app.handlers.load_post.append(on_load_post)


def unregister():
    if on_load_post in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(on_load_post)
    if on_save_pre in bpy.app.handlers.save_pre:
        bpy.app.handlers.save_pre.remove(on_save_pre)
