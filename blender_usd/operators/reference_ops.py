"""Operators for adding/removing USD references and payloads."""

import bpy
from bpy_extras.io_utils import ImportHelper
from ..core.stage_cache import StageCache
from ..core import composition


class USD_OT_add_reference(bpy.types.Operator, ImportHelper):
    """Add a USD reference to a prim"""
    bl_idname = "usd.add_reference"
    bl_label = "Add Reference"
    bl_options = {'REGISTER', 'UNDO'}

    filter_glob: bpy.props.StringProperty(
        default="*.usd;*.usda;*.usdc;*.usdz",
        options={'HIDDEN'},
    )

    stage_id: bpy.props.StringProperty()
    prim_path: bpy.props.StringProperty(name="Target Prim Path", default="/")

    def execute(self, context):
        cache = StageCache.get()
        stage = cache.get_stage(self.stage_id)
        if stage is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        composition.add_reference(stage, self.prim_path, self.filepath)
        cache.get_entry(self.stage_id).dirty = True

        self.report({'INFO'}, f"Added reference at {self.prim_path}")
        return {'FINISHED'}


class USD_OT_add_payload(bpy.types.Operator, ImportHelper):
    """Add a USD payload to a prim"""
    bl_idname = "usd.add_payload"
    bl_label = "Add Payload"
    bl_options = {'REGISTER', 'UNDO'}

    filter_glob: bpy.props.StringProperty(
        default="*.usd;*.usda;*.usdc;*.usdz",
        options={'HIDDEN'},
    )

    stage_id: bpy.props.StringProperty()
    prim_path: bpy.props.StringProperty(name="Target Prim Path", default="/")

    def execute(self, context):
        cache = StageCache.get()
        stage = cache.get_stage(self.stage_id)
        if stage is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        composition.add_payload(stage, self.prim_path, self.filepath)
        cache.get_entry(self.stage_id).dirty = True

        self.report({'INFO'}, f"Added payload at {self.prim_path}")
        return {'FINISHED'}


classes = (
    USD_OT_add_reference,
    USD_OT_add_payload,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
