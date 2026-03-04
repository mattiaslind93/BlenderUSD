"""
Layer Stack Panel - Displays and manages the USD sublayer stack.
"""

import bpy
from ..core.stage_cache import StageCache
from ..core import composition


class USD_PT_layer_stack(bpy.types.Panel):
    """Panel showing the layer stack of the active USD stage."""
    bl_label = "Layer Stack"
    bl_idname = "USD_PT_layer_stack"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "USD"
    bl_parent_id = "USD_PT_stage_manager"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        return context.scene.usd.active_stage is not None

    def draw(self, context):
        layout = self.layout
        active = context.scene.usd.active_stage
        cache = StageCache.get()
        stage = cache.get_stage(active.stage_id)

        if stage is None:
            layout.label(text="Stage not loaded", icon='ERROR')
            return

        # Root layer
        root = stage.GetRootLayer()
        box = layout.box()
        row = box.row()
        row.label(text="Root Layer", icon='FILE_BLANK')
        row.label(text=root.GetDisplayName() or "anonymous")

        # Session layer
        session = stage.GetSessionLayer()
        if not session.empty:
            row = box.row()
            row.label(text="Session Layer", icon='GREASEPENCIL')
            row.label(text="(overrides)")

        # Sublayers
        sublayer_info = composition.get_sublayer_info(stage)
        if sublayer_info:
            box = layout.box()
            box.label(text="Sublayers", icon='RENDERLAYERS')
            for info in sublayer_info:
                row = box.row(align=True)

                # Mute toggle
                icon = 'HIDE_ON' if info["muted"] else 'HIDE_OFF'
                op = row.operator("usd.mute_layer", text="", icon=icon, emboss=False)
                op.stage_id = active.stage_id
                op.layer_identifier = info["identifier"]
                op.mute = not info["muted"]

                # Layer name
                import os
                display = os.path.basename(info["path"])
                row.label(text=display)

                # Status
                if not info["resolved"]:
                    row.label(text="", icon='ERROR')

                # Remove button
                op = row.operator("usd.remove_sublayer", text="", icon='X', emboss=False)
                op.stage_id = active.stage_id
                op.layer_path = info["path"]
        else:
            layout.label(text="No sublayers", icon='INFO')


classes = (
    USD_PT_layer_stack,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
