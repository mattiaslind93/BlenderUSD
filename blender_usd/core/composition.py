"""
Composition helpers for USD layer/reference/payload/variant operations.
"""

from pxr import Usd, Sdf, UsdGeom


def add_sublayer(stage: Usd.Stage, layer_path: str):
    """Add a sublayer to the stage's root layer."""
    root_layer = stage.GetRootLayer()
    if layer_path not in root_layer.subLayerPaths:
        root_layer.subLayerPaths.append(layer_path)


def remove_sublayer(stage: Usd.Stage, layer_path: str):
    """Remove a sublayer from the stage's root layer."""
    root_layer = stage.GetRootLayer()
    paths = list(root_layer.subLayerPaths)
    if layer_path in paths:
        paths.remove(layer_path)
        root_layer.subLayerPaths = paths


def reorder_sublayer(stage: Usd.Stage, layer_path: str, new_index: int):
    """Move a sublayer to a new position in the sublayer list."""
    root_layer = stage.GetRootLayer()
    paths = list(root_layer.subLayerPaths)
    if layer_path in paths:
        paths.remove(layer_path)
        paths.insert(new_index, layer_path)
        root_layer.subLayerPaths = paths


def add_reference(stage: Usd.Stage, prim_path: str, reference_path: str,
                  target_prim_path: str = ""):
    """Add a reference to a prim."""
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        prim = stage.DefinePrim(prim_path)

    ref = Sdf.Reference(reference_path, Sdf.Path(target_prim_path) if target_prim_path else Sdf.Path())
    prim.GetReferences().AddReference(ref)


def remove_reference(stage: Usd.Stage, prim_path: str, reference_path: str):
    """Remove a reference from a prim."""
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return
    ref = Sdf.Reference(reference_path)
    prim.GetReferences().RemoveReference(ref)


def add_payload(stage: Usd.Stage, prim_path: str, payload_path: str,
                target_prim_path: str = ""):
    """Add a payload to a prim."""
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        prim = stage.DefinePrim(prim_path)

    payload = Sdf.Payload(payload_path, Sdf.Path(target_prim_path) if target_prim_path else Sdf.Path())
    prim.GetPayloads().AddPayload(payload)


def remove_payload(stage: Usd.Stage, prim_path: str, payload_path: str):
    """Remove a payload from a prim."""
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return
    payload = Sdf.Payload(payload_path)
    prim.GetPayloads().RemovePayload(payload)


def get_variant_sets(stage: Usd.Stage, prim_path: str) -> list[str]:
    """Get all variant set names for a prim."""
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return []
    vsets = prim.GetVariantSets()
    return vsets.GetNames()


def get_variant_selections(stage: Usd.Stage, prim_path: str, variant_set_name: str) -> list[str]:
    """Get all variant names in a variant set."""
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return []
    vset = prim.GetVariantSets().GetVariantSet(variant_set_name)
    return vset.GetVariantNames()


def set_variant_selection(stage: Usd.Stage, prim_path: str,
                          variant_set_name: str, variant_name: str):
    """Set the active variant for a variant set."""
    prim = stage.GetPrimAtPath(prim_path)
    if not prim.IsValid():
        return
    vset = prim.GetVariantSets().GetVariantSet(variant_set_name)
    vset.SetVariantSelection(variant_name)


def mute_layer(stage: Usd.Stage, layer_identifier: str):
    """Mute a layer in the stage."""
    stage.MuteLayer(layer_identifier)


def unmute_layer(stage: Usd.Stage, layer_identifier: str):
    """Unmute a layer in the stage."""
    stage.UnmuteLayer(layer_identifier)


def get_sublayer_info(stage: Usd.Stage) -> list[dict]:
    """Get information about all sublayers in the root layer stack."""
    root_layer = stage.GetRootLayer()
    info = []
    for path in root_layer.subLayerPaths:
        layer = Sdf.Layer.Find(path)
        muted = path in stage.GetMutedLayers()
        info.append({
            "path": path,
            "identifier": layer.identifier if layer else path,
            "resolved": layer is not None,
            "muted": muted,
        })
    return info
