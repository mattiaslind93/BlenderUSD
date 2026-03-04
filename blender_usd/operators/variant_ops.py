"""Operators for USD variant selection."""

import bpy
from ..core.stage_cache import StageCache
from ..core import composition


class USD_OT_set_variant(bpy.types.Operator):
    """Set the active variant for a prim's variant set"""
    bl_idname = "usd.set_variant"
    bl_label = "Set Variant"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()
    prim_path: bpy.props.StringProperty()
    variant_set_name: bpy.props.StringProperty()
    variant_name: bpy.props.StringProperty()

    def execute(self, context):
        cache = StageCache.get()
        stage = cache.get_stage(self.stage_id)
        if stage is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        composition.set_variant_selection(
            stage, self.prim_path,
            self.variant_set_name, self.variant_name,
        )
        cache.get_entry(self.stage_id).dirty = True

        self.report({'INFO'},
                    f"Set variant {self.variant_set_name}={self.variant_name} on {self.prim_path}")
        return {'FINISHED'}


classes = (
    USD_OT_set_variant,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
