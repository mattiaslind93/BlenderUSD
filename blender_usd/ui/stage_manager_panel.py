"""
Stage Manager Panel - Main N-panel for USD stage management.

Provides controls to load, browse, and manage USD stages.
"""

import bpy
from ..core.stage_cache import StageCache


class USD_UL_stages(bpy.types.UIList):
    """UIList for displaying loaded USD stages."""
    bl_idname = "USD_UL_stages"

    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            row = layout.row(align=True)
            row.label(text=item.display_name, icon='FILE_3D')
            cache = StageCache.get()
            entry = cache.get_entry(item.stage_id)
            if entry and entry.dirty:
                row.label(text="", icon='FUND')  # Modified indicator
        elif self.layout_type == 'GRID':
            layout.alignment = 'CENTER'
            layout.label(text=item.display_name, icon='FILE_3D')


class USD_PT_stage_manager(bpy.types.Panel):
    """Main panel for USD stage management."""
    bl_label = "USD Stage Manager"
    bl_idname = "USD_PT_stage_manager"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "USD"

    def draw(self, context):
        layout = self.layout
        usd_props = context.scene.usd

        # Stage list
        row = layout.row()
        row.template_list(
            "USD_UL_stages", "",
            usd_props, "stages",
            usd_props, "active_stage_index",
            rows=3,
        )

        # Stage list buttons
        col = row.column(align=True)
        col.operator("usd.stage_load", text="", icon='ADD')
        if usd_props.active_stage:
            col.operator("usd.stage_close", text="", icon='REMOVE').stage_id = usd_props.active_stage.stage_id

        # Active stage info
        active = usd_props.active_stage
        if active:
            cache = StageCache.get()
            entry = cache.get_entry(active.stage_id)

            if entry:
                box = layout.box()
                box.label(text="Stage Info", icon='INFO')

                col = box.column(align=True)
                col.label(text=f"File: {entry.display_name}")
                col.label(text=f"Up Axis: {entry.up_axis}")
                col.label(text=f"Meters/Unit: {entry.meters_per_unit:.4f}")

                if entry.start_time_code != 0 or entry.end_time_code != 0:
                    col.label(text=f"Frames: {entry.start_time_code:.0f} - {entry.end_time_code:.0f}")
                    col.label(text=f"FPS: {entry.time_codes_per_second:.0f}")

                prim_count = len(list(entry.stage.Traverse()))
                col.label(text=f"Prims: {prim_count}")

                # Action buttons
                row = layout.row(align=True)
                op = row.operator("usd.materialize_all", text="Re-Materialize", icon='MESH_DATA')
                op.stage_id = active.stage_id

                op = row.operator("usd.stage_reload", text="Reload", icon='FILE_REFRESH')
                op.stage_id = active.stage_id

                row = layout.row(align=True)
                op = row.operator("usd.force_sync", text="Force Sync", icon='UV_SYNC_SELECT')
                op.stage_id = active.stage_id

                op = row.operator("usd.export_stage", text="Export", icon='EXPORT')
                op.stage_id = active.stage_id


class USD_PT_stage_composition(bpy.types.Panel):
    """Panel for composition operations on the active stage."""
    bl_label = "Composition"
    bl_idname = "USD_PT_stage_composition"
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

        row = layout.row(align=True)
        op = row.operator("usd.add_sublayer", text="Add Sublayer", icon='APPEND_BLEND')
        op.stage_id = active.stage_id

        row = layout.row(align=True)
        op = row.operator("usd.add_reference", text="Add Reference", icon='LINKED')
        op.stage_id = active.stage_id

        row = layout.row(align=True)
        op = row.operator("usd.add_payload", text="Add Payload", icon='PACKAGE')
        op.stage_id = active.stage_id


classes = (
    USD_UL_stages,
    USD_PT_stage_manager,
    USD_PT_stage_composition,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
