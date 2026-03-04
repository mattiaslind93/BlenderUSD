"""
Utility functions for USD <-> Blender conversions.

Handles matrix conversion, coordinate system differences, type mapping,
and common USD operations.
"""

import math

import mathutils
from pxr import Gf, Usd, UsdGeom, UsdLux, Sdf, Vt


# USD prim type -> Blender object type mapping
PRIM_TYPE_MESH = {"Mesh"}
PRIM_TYPE_CURVE = {"BasisCurves", "NurbsCurves"}
PRIM_TYPE_CAMERA = {"Camera"}
PRIM_TYPE_LIGHT = {
    "DistantLight", "SphereLight", "RectLight", "DiskLight",
    "DomeLight", "CylinderLight",
}
PRIM_TYPE_XFORM = {"Xform", "Scope", "SkelRoot"}

# All geometry types that should be materialized as objects
PRIM_TYPE_GEOMETRY = PRIM_TYPE_MESH | PRIM_TYPE_CURVE

# All types that can be materialized
PRIM_TYPE_ALL = PRIM_TYPE_GEOMETRY | PRIM_TYPE_CAMERA | PRIM_TYPE_LIGHT | PRIM_TYPE_XFORM

# USD light type -> Blender light type
LIGHT_TYPE_MAP = {
    "DistantLight": "SUN",
    "SphereLight": "POINT",
    "RectLight": "AREA",
    "DiskLight": "AREA",
    "DomeLight": None,  # Handled as world shader, not a light object
    "CylinderLight": "AREA",
}


def gf_matrix_to_mathutils(gf_mat: Gf.Matrix4d) -> mathutils.Matrix:
    """Convert a USD Gf.Matrix4d to a Blender mathutils.Matrix.

    USD uses row-major matrices, Blender uses column-major.
    """
    return mathutils.Matrix((
        (gf_mat[0][0], gf_mat[1][0], gf_mat[2][0], gf_mat[3][0]),
        (gf_mat[0][1], gf_mat[1][1], gf_mat[2][1], gf_mat[3][1]),
        (gf_mat[0][2], gf_mat[1][2], gf_mat[2][2], gf_mat[3][2]),
        (gf_mat[0][3], gf_mat[1][3], gf_mat[2][3], gf_mat[3][3]),
    ))


def mathutils_to_gf_matrix(bl_mat: mathutils.Matrix) -> Gf.Matrix4d:
    """Convert a Blender mathutils.Matrix to a USD Gf.Matrix4d."""
    return Gf.Matrix4d(
        bl_mat[0][0], bl_mat[1][0], bl_mat[2][0], bl_mat[3][0],
        bl_mat[0][1], bl_mat[1][1], bl_mat[2][1], bl_mat[3][1],
        bl_mat[0][2], bl_mat[1][2], bl_mat[2][2], bl_mat[3][2],
        bl_mat[0][3], bl_mat[1][3], bl_mat[2][3], bl_mat[3][3],
    )


def get_stage_up_axis_rotation(stage: Usd.Stage) -> mathutils.Matrix:
    """Get rotation matrix to convert from stage up-axis to Blender's Z-up.

    Blender always uses Z-up. If the USD stage uses Y-up, we need a
    90-degree rotation around X.
    """
    up_axis = UsdGeom.GetStageUpAxis(stage)
    if up_axis == UsdGeom.Tokens.y:
        return mathutils.Matrix.Rotation(math.radians(90), 4, "X")
    return mathutils.Matrix.Identity(4)


def get_prim_local_transform(prim: Usd.Prim, time_code: Usd.TimeCode = Usd.TimeCode.Default()) -> mathutils.Matrix:
    """Get the local transform of a USD prim as a Blender matrix."""
    xformable = UsdGeom.Xformable(prim)
    if not xformable:
        return mathutils.Matrix.Identity(4)

    local_xform = xformable.GetLocalTransformation(time_code)
    return gf_matrix_to_mathutils(local_xform)


def get_prim_world_transform(prim: Usd.Prim, time_code: Usd.TimeCode = Usd.TimeCode.Default()) -> mathutils.Matrix:
    """Get the world transform of a USD prim as a Blender matrix."""
    xformable = UsdGeom.Xformable(prim)
    if not xformable:
        return mathutils.Matrix.Identity(4)

    world_xform = xformable.ComputeLocalToWorldTransform(time_code)
    return gf_matrix_to_mathutils(world_xform)


def get_prim_type_category(prim: Usd.Prim) -> str:
    """Categorize a prim type for materialization.

    Returns one of: 'mesh', 'curve', 'camera', 'light', 'xform', 'skip'
    """
    type_name = prim.GetTypeName()
    if type_name in PRIM_TYPE_MESH:
        return "mesh"
    elif type_name in PRIM_TYPE_CURVE:
        return "curve"
    elif type_name in PRIM_TYPE_CAMERA:
        return "camera"
    elif type_name in PRIM_TYPE_LIGHT:
        return "light"
    elif type_name in PRIM_TYPE_XFORM:
        return "xform"
    else:
        return "skip"


def is_materializable(prim: Usd.Prim) -> bool:
    """Check if a prim can be materialized as a Blender object."""
    return prim.GetTypeName() in PRIM_TYPE_ALL and prim.IsActive()


def get_materializable_prims(stage: Usd.Stage) -> list[Usd.Prim]:
    """Get all prims from a stage that should be materialized."""
    prims = []
    for prim in stage.Traverse():
        if is_materializable(prim):
            prims.append(prim)
    return prims


def sanitize_name(name: str) -> str:
    """Sanitize a USD prim name for use as a Blender object/collection name."""
    # Blender names can contain most characters, but we prefix with [USD]
    # to make managed objects identifiable
    return name


def make_blender_name(prim_path: str) -> str:
    """Create a Blender-friendly display name from a USD prim path.

    '/World/Props/Table' -> 'Table'
    """
    return Sdf.Path(prim_path).name


def make_collection_name(prim_path: str, stage_name: str = "") -> str:
    """Create a collection name for a stage or prim."""
    if prim_path == "/":
        return f"[USD] {stage_name}" if stage_name else "[USD] Stage"
    return f"[USD] {Sdf.Path(prim_path).name}"


def get_usd_light_type(prim: Usd.Prim) -> str:
    """Map a USD light prim type to a Blender light type string."""
    return LIGHT_TYPE_MAP.get(prim.GetTypeName(), "POINT")


def get_usd_light_properties(prim: Usd.Prim, time_code: Usd.TimeCode = Usd.TimeCode.Default()) -> dict:
    """Extract light properties from a USD light prim."""
    props = {}

    # Try to get common light attributes
    if prim.IsA(UsdLux.DistantLight):
        light = UsdLux.DistantLight(prim)
        angle = light.GetAngleAttr().Get(time_code)
        if angle is not None:
            props["angle"] = math.radians(angle)
    elif prim.IsA(UsdLux.SphereLight):
        light = UsdLux.SphereLight(prim)
        radius = light.GetRadiusAttr().Get(time_code)
        if radius is not None:
            props["shadow_soft_size"] = radius
    elif prim.IsA(UsdLux.RectLight):
        light = UsdLux.RectLight(prim)
        width = light.GetWidthAttr().Get(time_code)
        height = light.GetHeightAttr().Get(time_code)
        if width is not None:
            props["size"] = width
        if height is not None:
            props["size_y"] = height
        props["shape"] = "RECTANGLE"
    elif prim.IsA(UsdLux.DiskLight):
        light = UsdLux.DiskLight(prim)
        radius = light.GetRadiusAttr().Get(time_code)
        if radius is not None:
            props["size"] = radius
        props["shape"] = "DISK"

    # Common properties for all lights
    for schema_type in [UsdLux.DistantLight, UsdLux.SphereLight,
                        UsdLux.RectLight, UsdLux.DiskLight]:
        if prim.IsA(schema_type):
            light = schema_type(prim)
            intensity = light.GetIntensityAttr().Get(time_code)
            if intensity is not None:
                props["energy"] = intensity
            color = light.GetColorAttr().Get(time_code)
            if color is not None:
                props["color"] = (color[0], color[1], color[2])
            break

    return props


def prim_has_time_samples(prim: Usd.Prim, attr_name: str) -> bool:
    """Check if a prim attribute has time samples (is animated)."""
    attr = prim.GetAttribute(attr_name)
    if attr and attr.IsValid():
        return attr.GetNumTimeSamples() > 1
    return False
