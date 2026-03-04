"""
USDPrimBinding - PropertyGroup attached to objects and collections
to track their relationship to USD prims.
"""

import bpy


class USDSceneStageItem(bpy.types.PropertyGroup):
    """Represents a loaded USD stage in the scene."""
    stage_id: bpy.props.StringProperty(name="Stage UUID")
    filepath: bpy.props.StringProperty(name="File Path", subtype='FILE_PATH')
    display_name: bpy.props.StringProperty(name="Display Name")
    collection_name: bpy.props.StringProperty(name="Root Collection")


class USDSceneProperties(bpy.types.PropertyGroup):
    """Scene-level USD properties."""
    stages: bpy.props.CollectionProperty(type=USDSceneStageItem)
    active_stage_index: bpy.props.IntProperty(name="Active Stage", default=0)

    @property
    def active_stage(self):
        if 0 <= self.active_stage_index < len(self.stages):
            return self.stages[self.active_stage_index]
        return None


classes = (
    USDSceneStageItem,
    USDSceneProperties,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.usd = bpy.props.PointerProperty(type=USDSceneProperties)


def unregister():
    del bpy.types.Scene.usd
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
