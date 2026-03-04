"""Operators for materializing USD prims as Blender objects."""

import bpy
from ..core.stage_cache import StageCache
from ..core.prim_materializer import PrimMaterializer


class USD_OT_materialize_all(bpy.types.Operator):
    """Materialize all prims from the active USD stage"""
    bl_idname = "usd.materialize_all"
    bl_label = "Materialize All Prims"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()

    def execute(self, context):
        cache = StageCache.get()
        sid = self.stage_id or self._get_active_stage_id(context)
        if not sid:
            self.report({'WARNING'}, "No active USD stage")
            return {'CANCELLED'}

        entry = cache.get_entry(sid)
        if entry is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        materializer = PrimMaterializer(sid)
        materializer.cleanup(context)
        root_col = materializer.materialize_all(context)

        # Update scene properties
        for item in context.scene.usd.stages:
            if item.stage_id == sid:
                item.collection_name = root_col.name
                break

        prim_count = len(list(entry.stage.Traverse()))
        self.report({'INFO'}, f"Materialized {prim_count} prims")
        return {'FINISHED'}

    def _get_active_stage_id(self, context):
        active = context.scene.usd.active_stage
        return active.stage_id if active else ""


class USD_OT_materialize_branch(bpy.types.Operator):
    """Materialize a specific prim branch from a USD stage"""
    bl_idname = "usd.materialize_branch"
    bl_label = "Materialize Prim Branch"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()
    prim_path: bpy.props.StringProperty(name="Prim Path")

    def execute(self, context):
        if not self.stage_id or not self.prim_path:
            self.report({'WARNING'}, "Stage ID and prim path required")
            return {'CANCELLED'}

        cache = StageCache.get()
        entry = cache.get_entry(self.stage_id)
        if entry is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        root_col_name = entry.collection_name
        if not root_col_name:
            self.report({'WARNING'}, "Stage has no root collection, materialize all first")
            return {'CANCELLED'}

        root_col = bpy.data.collections.get(root_col_name)
        if root_col is None:
            self.report({'WARNING'}, "Root collection not found")
            return {'CANCELLED'}

        materializer = PrimMaterializer(self.stage_id)
        materializer.materialize_prim(context, self.prim_path, root_col)

        self.report({'INFO'}, f"Materialized branch: {self.prim_path}")
        return {'FINISHED'}


classes = (
    USD_OT_materialize_all,
    USD_OT_materialize_branch,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
