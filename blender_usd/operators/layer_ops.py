"""Operators for managing USD sublayers."""

import bpy
from bpy_extras.io_utils import ImportHelper
from ..core.stage_cache import StageCache
from ..core import composition


class USD_OT_add_sublayer(bpy.types.Operator, ImportHelper):
    """Add a sublayer to the active USD stage"""
    bl_idname = "usd.add_sublayer"
    bl_label = "Add Sublayer"
    bl_options = {'REGISTER', 'UNDO'}

    filter_glob: bpy.props.StringProperty(
        default="*.usd;*.usda;*.usdc",
        options={'HIDDEN'},
    )

    stage_id: bpy.props.StringProperty()

    def execute(self, context):
        cache = StageCache.get()
        sid = self.stage_id or self._get_active_stage_id(context)
        stage = cache.get_stage(sid)
        if stage is None:
            self.report({'WARNING'}, "No active USD stage")
            return {'CANCELLED'}

        composition.add_sublayer(stage, self.filepath)
        entry = cache.get_entry(sid)
        entry.dirty = True

        self.report({'INFO'}, f"Added sublayer: {self.filepath}")
        return {'FINISHED'}

    def _get_active_stage_id(self, context):
        active = context.scene.usd.active_stage
        return active.stage_id if active else ""


class USD_OT_remove_sublayer(bpy.types.Operator):
    """Remove a sublayer from the active USD stage"""
    bl_idname = "usd.remove_sublayer"
    bl_label = "Remove Sublayer"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()
    layer_path: bpy.props.StringProperty()

    def execute(self, context):
        cache = StageCache.get()
        stage = cache.get_stage(self.stage_id)
        if stage is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        composition.remove_sublayer(stage, self.layer_path)
        cache.get_entry(self.stage_id).dirty = True

        self.report({'INFO'}, f"Removed sublayer: {self.layer_path}")
        return {'FINISHED'}


class USD_OT_mute_layer(bpy.types.Operator):
    """Mute/unmute a sublayer"""
    bl_idname = "usd.mute_layer"
    bl_label = "Toggle Layer Mute"
    bl_options = {'REGISTER', 'UNDO'}

    stage_id: bpy.props.StringProperty()
    layer_identifier: bpy.props.StringProperty()
    mute: bpy.props.BoolProperty(default=True)

    def execute(self, context):
        cache = StageCache.get()
        stage = cache.get_stage(self.stage_id)
        if stage is None:
            self.report({'WARNING'}, "Stage not found")
            return {'CANCELLED'}

        if self.mute:
            composition.mute_layer(stage, self.layer_identifier)
        else:
            composition.unmute_layer(stage, self.layer_identifier)

        return {'FINISHED'}


classes = (
    USD_OT_add_sublayer,
    USD_OT_remove_sublayer,
    USD_OT_mute_layer,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
