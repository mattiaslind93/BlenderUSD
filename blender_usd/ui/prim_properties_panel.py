"""
Prim Properties Panel - Shows USD metadata for selected objects.
"""

import bpy
from ..core.stage_cache import StageCache


class USD_PT_prim_properties(bpy.types.Panel):
    """Panel showing USD prim properties for selected objects."""
    bl_label = "USD Prim Info"
    bl_idname = "USD_PT_prim_properties"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "USD"
    bl_options = {'DEFAULT_CLOSED'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if obj is None:
            return False
        return obj.get("usd_is_managed", False)

    def draw(self, context):
        layout = self.layout
        obj = context.active_object
        stage_id = obj.get("usd_stage_id", "")
        prim_path = obj.get("usd_prim_path", "")
        prim_type = obj.get("usd_prim_type", "")

        col = layout.column(align=True)
        col.label(text=f"Path: {prim_path}")
        col.label(text=f"Type: {prim_type}")

        cache = StageCache.get()
        stage = cache.get_stage(stage_id)
        if stage is None:
            layout.label(text="Stage not loaded", icon='ERROR')
            return

        prim = stage.GetPrimAtPath(prim_path)
        if not prim.IsValid():
            layout.label(text="Prim not found", icon='ERROR')
            return

        # Metadata
        box = layout.box()
        box.label(text="Metadata", icon='PROPERTIES')

        kind = prim.GetMetadata("kind")
        if kind:
            box.label(text=f"Kind: {kind}")

        active = prim.IsActive()
        box.label(text=f"Active: {active}")

        purpose_attr = prim.GetAttribute("purpose")
        if purpose_attr and purpose_attr.IsValid():
            purpose = purpose_attr.Get()
            if purpose:
                box.label(text=f"Purpose: {purpose}")

        # Composition info
        if prim.HasAuthoredReferences():
            box.label(text="Has References", icon='LINKED')
        if prim.HasAuthoredPayloads():
            box.label(text="Has Payloads", icon='PACKAGE')
        if prim.HasVariantSets():
            box.label(text="Has Variant Sets", icon='PRESET')

        # Authored attributes
        attrs = prim.GetAuthoredAttributes()
        if attrs:
            box = layout.box()
            box.label(text=f"Attributes ({len(attrs)})", icon='OUTLINER_DATA_MESH')
            for attr in attrs[:20]:  # Limit display
                row = box.row()
                row.label(text=f"{attr.GetName()}: {attr.GetTypeName()}")
            if len(attrs) > 20:
                box.label(text=f"... and {len(attrs) - 20} more")


classes = (
    USD_PT_prim_properties,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
