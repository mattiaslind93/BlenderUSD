"""
ProxyGuard - Prevents edit mode and destructive operations on USD proxy objects.

USD proxies are read-only display caches of data from the USD stage.
Their geometry is not editable in Blender - it comes from the USD file on disk.
"""

import bpy


def is_usd_proxy(obj):
    """Check if an object is a USD proxy."""
    if obj is None:
        return False
    return obj.get("usd_is_proxy", False)


def draw_edit_mode_warning(self, context):
    """Draw a warning in the header when trying to edit a USD proxy."""
    obj = context.active_object
    if is_usd_proxy(obj):
        self.layout.label(
            text="USD Proxy - Read Only (data from USD stage)",
            icon='LOCKED',
        )


# Store reference to the original operator
_original_editmode_toggle = None


class USD_OT_block_edit_mode(bpy.types.Operator):
    """Block edit mode on USD proxy objects"""
    bl_idname = "usd.block_edit_mode"
    bl_label = "USD: Edit Mode Blocked"

    @classmethod
    def poll(cls, context):
        return True

    def execute(self, context):
        obj = context.active_object
        if is_usd_proxy(obj):
            prim_path = obj.get("usd_prim_path", "?")
            self.report({'WARNING'},
                        f"Cannot enter Edit Mode on USD proxy '{obj.name}' "
                        f"(prim: {prim_path}). Data is read from USD stage.")
            return {'CANCELLED'}

        # Not a USD proxy - run the normal edit mode toggle
        return bpy.ops.object.editmode_toggle('INVOKE_DEFAULT')


# We use a depsgraph handler to kick objects out of edit mode if they're USD proxies.
# This is more robust than trying to override the operator.
@bpy.app.handlers.persistent
def _guard_edit_mode(scene, depsgraph):
    """Kick USD proxy objects out of edit mode."""
    obj = bpy.context.active_object
    if obj is None:
        return

    if not is_usd_proxy(obj):
        return

    if obj.mode == 'EDIT':
        # Force back to object mode
        bpy.ops.object.mode_set(mode='OBJECT')

        # Show warning
        def show_warning():
            prim_path = obj.get("usd_prim_path", "?")

            def draw(self, context):
                self.layout.label(
                    text=f"USD proxy objects are read-only.",
                    icon='ERROR',
                )
                self.layout.label(
                    text=f"Geometry is sourced from: {prim_path}",
                )
                self.layout.label(
                    text="Use 'Reload Stage' to refresh from disk.",
                )

            bpy.context.window_manager.popup_menu(draw, title="Edit Mode Blocked", icon='LOCKED')
            return None  # Don't repeat

        bpy.app.timers.register(show_warning, first_interval=0.01)


classes = (
    USD_OT_block_edit_mode,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)

    # Register the edit mode guard
    if _guard_edit_mode not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_guard_edit_mode)


def unregister():
    if _guard_edit_mode in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_guard_edit_mode)

    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
