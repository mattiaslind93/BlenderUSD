"""
PrimSync - Bidirectional transform synchronization between Blender and USD.
"""


def sync_blender_to_usd(obj, stage, session_layer):
    """Write a Blender object's transform back to the USD session layer."""
    from pxr import Usd, UsdGeom, Sdf
    from . import usd_utils

    prim_path = obj.get("usd_prim_path", "")
    if not prim_path:
        return

    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return

    xformable = UsdGeom.Xformable(prim)
    if not xformable:
        return

    # Write to session layer
    stage.SetEditTarget(Usd.EditTarget(session_layer))

    gf_matrix = usd_utils.mathutils_to_gf_matrix(obj.matrix_local)
    xformable.MakeMatrixXform().Set(gf_matrix)

    # Restore edit target to root layer
    stage.SetEditTarget(stage.GetRootLayer())
