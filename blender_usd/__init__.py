bl_info = {
    "name": "BlenderUSD - USD Stage Integration",
    "author": "BlenderUSD Contributors",
    "version": (0, 1, 0),
    "blender": (4, 4, 0),
    "location": "View3D > Sidebar > USD",
    "description": "Deep USD stage integration with composition, layers, and scene assembly",
    "category": "Import-Export",
}

import bpy

# Expose bundled USD modules (required for Blender 4.4+)
bpy.utils.expose_bundled_modules()

from . import preferences
from .core import stage_cache
from .core import usd_utils
from .core import prim_materializer
from .core import prim_sync
from .core import composition
from .properties import prim_binding
from .operators import stage_ops
from .operators import materialize_ops
from .operators import layer_ops
from .operators import reference_ops
from .operators import variant_ops
from .operators import sync_ops
from .operators import export_ops
from .ui import stage_manager_panel
from .ui import layer_stack_panel
from .ui import variant_panel
from .ui import prim_properties_panel
from .handlers import lifecycle
from .handlers import frame_change
from .handlers import depsgraph

modules = [
    preferences,
    prim_binding,
    stage_ops,
    materialize_ops,
    layer_ops,
    reference_ops,
    variant_ops,
    sync_ops,
    export_ops,
    stage_manager_panel,
    layer_stack_panel,
    variant_panel,
    prim_properties_panel,
]


def register():
    for mod in modules:
        mod.register()

    lifecycle.register()
    frame_change.register()
    depsgraph.register()

    stage_cache.StageCache.get()  # Initialize singleton


def unregister():
    depsgraph.unregister()
    frame_change.unregister()
    lifecycle.unregister()

    for mod in reversed(modules):
        mod.unregister()

    stage_cache.StageCache.clear_all()
