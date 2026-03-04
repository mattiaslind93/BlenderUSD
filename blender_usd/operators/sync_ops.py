"""Operators for synchronization between Blender and USD."""

import bpy
from ..core.stage_cache import StageCache
from ..core.prim_materializer import PrimMaterializer


class USD_OT_force_sync(bpy.types.Operator):
    """Force-sync all USD-managed objects with their stage data"""
    bl_idname = "usd.force_sync"
    bl_label = "Force Sync"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()

    def execute(self, context):
        cache = StageCache.get()
        sid = self.stage_id or self._get_active_stage_id(context)
        if not sid:
            self.report({'WARNING'}, "No active USD stage")
            return {'CANCELLED'}

        from pxr import Usd
        from ..core.time_sync import frame_to_time_code

        materializer = PrimMaterializer(sid)
        time_code = frame_to_time_code(context.scene.frame_current)
        materializer.update_time(context, time_code)

        self.report({'INFO'}, "Synced USD data")
        return {'FINISHED'}

    def _get_active_stage_id(self, context):
        active = context.scene.usd.active_stage
        return active.stage_id if active else ""


classes = (
    USD_OT_force_sync,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
