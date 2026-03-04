"""
PrimSync - Bidirectional transform synchronization between Blender and USD.

Writes transform changes to the edit layer (if set) or session layer.
This ensures that pipeline edits go to a real .usd file on disk that
other artists can see, rather than just an in-memory session layer.
"""


def sync_blender_to_usd(obj, stage, stage_id):
    """Write a Blender object's transform back to the USD edit/session layer.

    Args:
        obj: The Blender object with transform changes.
        stage: The Usd.Stage instance.
        stage_id: UUID of the stage in StageCache.
    """
    from pxr import Usd, UsdGeom
    from . import usd_utils
    from .edit_layer import EditLayerManager

    prim_path = obj.get("usd_prim_path", "")
    if not prim_path:
        return

    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return

    xformable = UsdGeom.Xformable(prim)
    if not xformable:
        return

    # Get the target layer for edits (edit layer or session layer)
    elm = EditLayerManager.get()
    target_layer = elm.get_edit_target_layer(stage, stage_id)

    # Write to target layer
    stage.SetEditTarget(Usd.EditTarget(target_layer))

    gf_matrix = usd_utils.mathutils_to_gf_matrix(obj.matrix_local)
    xformable.MakeMatrixXform().Set(gf_matrix)

    # Restore edit target to root layer
    stage.SetEditTarget(stage.GetRootLayer())
