import bpy


class BlenderUSDPreferences(bpy.types.AddonPreferences):
    bl_idname = "blender_usd"

    auto_materialize: bpy.props.BoolProperty(
        name="Auto-Materialize on Load",
        description="Automatically create Blender objects when a USD stage is loaded",
        default=True,
    )

    materialize_limit: bpy.props.IntProperty(
        name="Materialize Prim Limit",
        description="Maximum number of prims to materialize at once (0 = unlimited)",
        default=10000,
        min=0,
    )

    sync_transforms: bpy.props.BoolProperty(
        name="Sync Transforms to USD",
        description="Write Blender transform changes back to the USD session layer",
        default=True,
    )

    update_on_frame_change: bpy.props.BoolProperty(
        name="Update on Frame Change",
        description="Update time-varying USD attributes when the frame changes",
        default=True,
    )

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "auto_materialize")
        layout.prop(self, "materialize_limit")
        layout.prop(self, "sync_transforms")
        layout.prop(self, "update_on_frame_change")


def register():
    bpy.utils.register_class(BlenderUSDPreferences)


def unregister():
    bpy.utils.unregister_class(BlenderUSDPreferences)
