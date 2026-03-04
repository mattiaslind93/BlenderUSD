"""
Variant Panel - Shows variant sets for selected USD-managed objects.
"""

import bpy
from ..core.stage_cache import StageCache
from ..core import composition


class USD_PT_variants(bpy.types.Panel):
    """Panel for selecting variants on USD-managed objects."""
    bl_label = "USD Variants"
    bl_idname = "USD_PT_variants"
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

        if not stage_id or not prim_path:
            layout.label(text="No USD binding", icon='INFO')
            return

        cache = StageCache.get()
        stage = cache.get_stage(stage_id)
        if stage is None:
            layout.label(text="Stage not loaded", icon='ERROR')
            return

        prim = stage.GetPrimAtPath(prim_path)
        if not prim.IsValid():
            layout.label(text="Prim not found", icon='ERROR')
            return

        variant_sets = composition.get_variant_sets(stage, prim_path)
        if not variant_sets:
            layout.label(text="No variant sets", icon='INFO')
            return

        for vset_name in variant_sets:
            box = layout.box()
            row = box.row()
            row.label(text=vset_name, icon='PRESET')

            variants = composition.get_variant_selections(stage, prim_path, vset_name)
            current = prim.GetVariantSets().GetVariantSet(vset_name).GetVariantSelection()

            for variant in variants:
                row = box.row(align=True)
                is_active = (variant == current)
                icon = 'RADIOBUT_ON' if is_active else 'RADIOBUT_OFF'

                op = row.operator("usd.set_variant", text=variant, icon=icon, emboss=not is_active)
                op.stage_id = stage_id
                op.prim_path = prim_path
                op.variant_set_name = vset_name
                op.variant_name = variant


classes = (
    USD_PT_variants,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
