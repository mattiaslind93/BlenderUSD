"""
Operators for loading, creating, closing, and saving USD stages.
"""

import bpy
from bpy_extras.io_utils import ImportHelper

from ..core.stage_cache import StageCache
from ..core.prim_materializer import PrimMaterializer


class USD_OT_stage_load(bpy.types.Operator, ImportHelper):
    """Load a USD file as a live stage"""
    bl_idname = "usd.stage_load"
    bl_label = "Load USD Stage"
    bl_options = {'REGISTER', 'UNDO'}

    filter_glob: bpy.props.StringProperty(
        default="*.usd;*.usda;*.usdc;*.usdz",
        options={'HIDDEN'},
    )

    load_all_payloads: bpy.props.BoolProperty(
        name="Load All Payloads",
        description="Load all payloads immediately (uncheck for large scenes)",
        default=True,
    )

    auto_materialize: bpy.props.BoolProperty(
        name="Auto-Materialize",
        description="Create Blender objects for all prims",
        default=True,
    )

    def execute(self, context):
        cache = StageCache.get()

        try:
            stage_id = cache.open_stage(self.filepath, self.load_all_payloads)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        entry = cache.get_entry(stage_id)

        # Register in scene properties
        usd_props = context.scene.usd
        item = usd_props.stages.add()
        item.stage_id = stage_id
        item.filepath = self.filepath
        item.display_name = entry.display_name
        usd_props.active_stage_index = len(usd_props.stages) - 1

        # Materialize if requested
        if self.auto_materialize:
            materializer = PrimMaterializer(stage_id)
            root_col = materializer.materialize_all(context)
            item.collection_name = root_col.name

        prim_count = len(list(entry.stage.Traverse()))
        self.report({'INFO'}, f"Loaded USD stage: {entry.display_name} ({prim_count} prims)")
        return {'FINISHED'}


class USD_OT_stage_close(bpy.types.Operator):
    """Close a USD stage and remove its objects"""
    bl_idname = "usd.stage_close"
    bl_label = "Close USD Stage"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()

    def execute(self, context):
        cache = StageCache.get()
        entry = cache.get_entry(self.stage_id)

        if entry is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        # Clean up Blender objects
        materializer = PrimMaterializer(self.stage_id)
        materializer.cleanup(context)

        # Remove from scene properties
        usd_props = context.scene.usd
        for i, item in enumerate(usd_props.stages):
            if item.stage_id == self.stage_id:
                usd_props.stages.remove(i)
                usd_props.active_stage_index = max(0, min(
                    usd_props.active_stage_index, len(usd_props.stages) - 1
                ))
                break

        # Close the stage
        display_name = entry.display_name
        cache.close_stage(self.stage_id)

        self.report({'INFO'}, f"Closed USD stage: {display_name}")
        return {'FINISHED'}


class USD_OT_stage_reload(bpy.types.Operator):
    """Reload a USD stage from disk"""
    bl_idname = "usd.stage_reload"
    bl_label = "Reload USD Stage"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()

    def execute(self, context):
        cache = StageCache.get()
        entry = cache.get_entry(self.stage_id)

        if entry is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        try:
            cache.reload_stage(self.stage_id)
        except RuntimeError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}

        # Re-materialize
        materializer = PrimMaterializer(self.stage_id)
        materializer.cleanup(context)
        root_col = materializer.materialize_all(context)

        # Update scene properties
        usd_props = context.scene.usd
        for item in usd_props.stages:
            if item.stage_id == self.stage_id:
                item.collection_name = root_col.name
                break

        self.report({'INFO'}, f"Reloaded USD stage: {entry.display_name}")
        return {'FINISHED'}


classes = (
    USD_OT_stage_load,
    USD_OT_stage_close,
    USD_OT_stage_reload,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
