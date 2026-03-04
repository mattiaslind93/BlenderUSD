"""Operators for exporting composed USD stages."""

import bpy
from bpy_extras.io_utils import ExportHelper
from ..core.stage_cache import StageCache


class USD_OT_export_stage(bpy.types.Operator, ExportHelper):
    """Export the composed USD stage to a file"""
    bl_idname = "usd.export_stage"
    bl_label = "Export Composed Stage"
    bl_options = {'REGISTER'}

    filename_ext = ".usda"

    filter_glob: bpy.props.StringProperty(
        default="*.usd;*.usda;*.usdc",
        options={'HIDDEN'},
    )

    stage_id: bpy.props.StringProperty()

    flatten: bpy.props.BoolProperty(
        name="Flatten",
        description="Export a flattened (single-layer) version of the stage",
        default=False,
    )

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

        try:
            if self.flatten:
                entry.stage.Export(self.filepath)
            else:
                cache.save_stage(sid, self.filepath)
            self.report({'INFO'}, f"Exported stage to: {self.filepath}")
        except Exception as e:
            self.report({'ERROR'}, f"Export failed: {e}")
            return {'CANCELLED'}

        return {'FINISHED'}

    def _get_active_stage_id(self, context):
        active = context.scene.usd.active_stage
        return active.stage_id if active else ""


classes = (
    USD_OT_export_stage,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
