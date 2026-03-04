"""
USDHook for extending Blender's built-in USD export with stage data.
"""

import bpy


class BlenderUSDExportHook(bpy.types.USDHook):
    """Extends Blender's USD export with BlenderUSD stage composition data."""
    bl_idname = "blender_usd_export_hook"
    bl_label = "BlenderUSD Export Hook"

    @staticmethod
    def on_export(export_context):
        # Future: inject composition arcs from active stage into export
        return True


class BlenderUSDImportHook(bpy.types.USDHook):
    """Extends Blender's USD import with BlenderUSD stage tracking."""
    bl_idname = "blender_usd_import_hook"
    bl_label = "BlenderUSD Import Hook"

    @staticmethod
    def on_import(import_context):
        # Future: register imported stage in StageCache
        return True
