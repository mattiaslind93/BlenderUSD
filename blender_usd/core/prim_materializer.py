"""
PrimMaterializer - Converts USD prims to real Blender objects.

This is the core bridge between USD scene data and Blender's scene graph.
USD Meshes become bpy.data.meshes, Lights become bpy.data.lights, etc.
Xform/Scope prims become nested Collections for outliner hierarchy.
"""

import bmesh
import bpy
import math
from pxr import Usd, UsdGeom, UsdLux, Sdf, Gf, Vt

from . import usd_utils
from .stage_cache import StageCache


class PrimMaterializer:
    """Converts USD prims into Blender objects organized in collections."""

    def __init__(self, stage_id: str):
        self.stage_id = stage_id
        self.cache = StageCache.get()
        self._entry = self.cache.get_entry(stage_id)
        if self._entry is None:
            raise ValueError(f"Stage not found: {stage_id}")
        self.stage = self._entry.stage
        self.up_axis_rotation = usd_utils.get_stage_up_axis_rotation(self.stage)

    def materialize_all(self, context: bpy.types.Context,
                        time_code: Usd.TimeCode = Usd.TimeCode.Default()) -> bpy.types.Collection:
        """Materialize all prims in the stage into a Blender collection hierarchy."""
        root_collection = self._get_or_create_root_collection(context)
        self._entry.collection_name = root_collection.name

        # Track existing objects for cleanup
        existing_paths = set()
        for obj in root_collection.all_objects:
            binding = obj.get("usd_stage_id")
            if binding:
                existing_paths.add(obj.get("usd_prim_path", ""))

        # Walk the stage and materialize
        materialized_paths = set()
        self._materialize_subtree(
            context, root_collection,
            self.stage.GetPseudoRoot(), time_code,
            materialized_paths,
        )

        return root_collection

    def materialize_prim(self, context: bpy.types.Context,
                         prim_path: str,
                         parent_collection: bpy.types.Collection,
                         time_code: Usd.TimeCode = Usd.TimeCode.Default()):
        """Materialize a single prim and its children."""
        prim = self.stage.GetPrimAtPath(prim_path)
        if not prim.IsValid():
            return

        materialized = set()
        self._materialize_subtree(context, parent_collection, prim, time_code, materialized)

    def update_time(self, context: bpy.types.Context,
                    time_code: Usd.TimeCode):
        """Update all materialized objects for a new time code."""
        root_col_name = self._entry.collection_name
        if not root_col_name:
            return

        root_col = bpy.data.collections.get(root_col_name)
        if root_col is None:
            return

        for obj in root_col.all_objects:
            stage_id = obj.get("usd_stage_id")
            if stage_id != self.stage_id:
                continue

            prim_path = obj.get("usd_prim_path", "")
            if not prim_path:
                continue

            prim = self.stage.GetPrimAtPath(prim_path)
            if not prim.IsValid():
                continue

            # Update transform
            xformable = UsdGeom.Xformable(prim)
            if xformable:
                local_xform = usd_utils.get_prim_local_transform(prim, time_code)
                obj.matrix_local = local_xform

            # Update mesh vertices if animated
            if obj.type == 'MESH' and prim.IsA(UsdGeom.Mesh):
                mesh_schema = UsdGeom.Mesh(prim)
                points_attr = mesh_schema.GetPointsAttr()
                if points_attr.GetNumTimeSamples() > 1:
                    self._update_mesh_points(obj, mesh_schema, time_code)

    def cleanup(self, context: bpy.types.Context):
        """Remove all Blender objects/collections created for this stage."""
        root_col_name = self._entry.collection_name
        if not root_col_name:
            return

        root_col = bpy.data.collections.get(root_col_name)
        if root_col is None:
            return

        self._remove_collection_recursive(root_col)
        self._entry.collection_name = ""

    # ---- Private methods ----

    def _get_or_create_root_collection(self, context: bpy.types.Context) -> bpy.types.Collection:
        """Get or create the root collection for this stage."""
        existing_name = self._entry.collection_name
        if existing_name:
            col = bpy.data.collections.get(existing_name)
            if col is not None:
                return col

        name = usd_utils.make_collection_name("/", self._entry.display_name)
        col = bpy.data.collections.new(name)
        context.scene.collection.children.link(col)

        # Tag the collection
        col["usd_stage_id"] = self.stage_id
        col["usd_prim_path"] = "/"

        return col

    def _materialize_subtree(self, context, parent_collection, prim, time_code, materialized):
        """Recursively materialize a prim and its children."""
        for child in prim.GetChildren():
            if not child.IsActive():
                continue

            prim_path = str(child.GetPath())
            if prim_path in materialized:
                continue

            category = usd_utils.get_prim_type_category(child)

            if category == "xform":
                # Create a sub-collection for hierarchy
                sub_col = self._get_or_create_subcollection(
                    parent_collection, child
                )
                materialized.add(prim_path)
                self._materialize_subtree(context, sub_col, child, time_code, materialized)

            elif category == "mesh":
                obj = self._materialize_mesh(child, time_code)
                if obj:
                    self._link_object(parent_collection, obj)
                    self._apply_transform(obj, child, time_code)
                    materialized.add(prim_path)
                # Meshes may have children too (materials, etc.)
                self._materialize_subtree(context, parent_collection, child, time_code, materialized)

            elif category == "camera":
                obj = self._materialize_camera(child, time_code)
                if obj:
                    self._link_object(parent_collection, obj)
                    self._apply_transform(obj, child, time_code)
                    materialized.add(prim_path)

            elif category == "light":
                obj = self._materialize_light(child, time_code)
                if obj:
                    self._link_object(parent_collection, obj)
                    self._apply_transform(obj, child, time_code)
                    materialized.add(prim_path)

            else:
                # Unknown type - still traverse children
                self._materialize_subtree(context, parent_collection, child, time_code, materialized)

    def _get_or_create_subcollection(self, parent_collection, prim):
        """Get or create a sub-collection for an Xform/Scope prim."""
        prim_path = str(prim.GetPath())
        col_name = usd_utils.make_collection_name(prim_path)

        # Check if already exists in parent
        for child_col in parent_collection.children:
            if child_col.get("usd_prim_path") == prim_path and \
               child_col.get("usd_stage_id") == self.stage_id:
                return child_col

        col = bpy.data.collections.new(col_name)
        parent_collection.children.link(col)

        col["usd_stage_id"] = self.stage_id
        col["usd_prim_path"] = prim_path

        return col

    def _materialize_mesh(self, prim, time_code):
        """Convert a UsdGeom.Mesh to a Blender Mesh object."""
        mesh_schema = UsdGeom.Mesh(prim)

        points = mesh_schema.GetPointsAttr().Get(time_code)
        face_vertex_counts = mesh_schema.GetFaceVertexCountsAttr().Get(time_code)
        face_vertex_indices = mesh_schema.GetFaceVertexIndicesAttr().Get(time_code)

        if points is None or face_vertex_counts is None or face_vertex_indices is None:
            return None

        prim_name = usd_utils.make_blender_name(str(prim.GetPath()))
        bl_mesh = bpy.data.meshes.new(prim_name)

        # Use from_pydata for efficiency
        vertices = [(p[0], p[1], p[2]) for p in points]

        faces = []
        offset = 0
        for count in face_vertex_counts:
            face = [face_vertex_indices[offset + i] for i in range(count)]
            faces.append(face)
            offset += count

        bl_mesh.from_pydata(vertices, [], faces)

        # Normals
        normals = mesh_schema.GetNormalsAttr().Get(time_code)
        if normals and len(normals) > 0:
            interp = mesh_schema.GetNormalsInterpolation()
            if interp == UsdGeom.Tokens.vertex and len(normals) == len(points):
                bl_mesh.normals_split_custom_set_from_vertices(
                    [(n[0], n[1], n[2]) for n in normals]
                )

        # UVs via primvars
        self._import_uvs(bl_mesh, mesh_schema, time_code)

        # Vertex colors via displayColor primvar
        self._import_display_color(bl_mesh, mesh_schema, time_code)

        bl_mesh.update()
        bl_mesh.validate()

        # Subdivision
        subdiv_scheme = mesh_schema.GetSubdivisionSchemeAttr().Get()
        obj = bpy.data.objects.new(prim_name, bl_mesh)

        if subdiv_scheme and subdiv_scheme != "none":
            mod = obj.modifiers.new("Subdivision", 'SUBSURF')
            if subdiv_scheme == "catmullClark":
                mod.subdivision_type = 'CATMULL_CLARK'
            elif subdiv_scheme == "loop":
                mod.subdivision_type = 'SIMPLE'

        self._tag_object(obj, prim)
        return obj

    def _materialize_camera(self, prim, time_code):
        """Convert a UsdGeom.Camera to a Blender Camera object."""
        cam_schema = UsdGeom.Camera(prim)
        prim_name = usd_utils.make_blender_name(str(prim.GetPath()))

        bl_camera = bpy.data.cameras.new(prim_name)

        # Projection type
        projection = cam_schema.GetProjectionAttr().Get(time_code)
        if projection == UsdGeom.Tokens.orthographic:
            bl_camera.type = 'ORTHO'
        else:
            bl_camera.type = 'PERSP'

        # Focal length
        focal_length = cam_schema.GetFocalLengthAttr().Get(time_code)
        if focal_length is not None:
            bl_camera.lens = focal_length

        # Clipping planes
        clipping_range = cam_schema.GetClippingRangeAttr().Get(time_code)
        if clipping_range is not None:
            bl_camera.clip_start = clipping_range[0]
            bl_camera.clip_end = clipping_range[1]

        obj = bpy.data.objects.new(prim_name, bl_camera)
        self._tag_object(obj, prim)
        return obj

    def _materialize_light(self, prim, time_code):
        """Convert a UsdLux light to a Blender Light object."""
        light_type = usd_utils.get_usd_light_type(prim)
        if light_type is None:
            return None  # DomeLight handled separately

        prim_name = usd_utils.make_blender_name(str(prim.GetPath()))
        bl_light = bpy.data.lights.new(prim_name, light_type)

        # Apply properties
        props = usd_utils.get_usd_light_properties(prim, time_code)
        for key, value in props.items():
            if hasattr(bl_light, key):
                setattr(bl_light, key, value)

        obj = bpy.data.objects.new(prim_name, bl_light)
        self._tag_object(obj, prim)
        return obj

    def _import_uvs(self, bl_mesh, mesh_schema, time_code):
        """Import UV coordinates from USD primvars."""
        for primvar in mesh_schema.GetAuthoredPrimvars():
            type_name = str(primvar.GetTypeName())
            if "texCoord" not in type_name and "float2" not in type_name:
                continue

            uv_data = primvar.Get(time_code)
            if uv_data is None or len(uv_data) == 0:
                continue

            uv_name = primvar.GetPrimvarName()
            if uv_name == "st":
                uv_name = "UVMap"

            uv_layer = bl_mesh.uv_layers.new(name=uv_name)
            if uv_layer is None:
                continue

            interp = primvar.GetInterpolation()
            indices = primvar.GetIndices(time_code)

            if interp == UsdGeom.Tokens.faceVarying:
                # Per-loop UV data
                for i, loop in enumerate(bl_mesh.loops):
                    if indices and i < len(indices):
                        idx = indices[i]
                    else:
                        idx = i
                    if idx < len(uv_data):
                        uv_layer.data[i].uv = (uv_data[idx][0], uv_data[idx][1])
            elif interp == UsdGeom.Tokens.vertex:
                # Per-vertex UV data mapped to loops
                for i, loop in enumerate(bl_mesh.loops):
                    vi = loop.vertex_index
                    if vi < len(uv_data):
                        uv_layer.data[i].uv = (uv_data[vi][0], uv_data[vi][1])

    def _import_display_color(self, bl_mesh, mesh_schema, time_code):
        """Import displayColor primvar as vertex colors."""
        color_primvar = mesh_schema.GetDisplayColorPrimvar()
        if not color_primvar or not color_primvar.IsDefined():
            return

        colors = color_primvar.Get(time_code)
        if colors is None or len(colors) == 0:
            return

        color_layer = bl_mesh.color_attributes.new(
            name="displayColor",
            type='FLOAT_COLOR',
            domain='POINT' if color_primvar.GetInterpolation() == UsdGeom.Tokens.vertex else 'CORNER'
        )
        if color_layer is None:
            return

        interp = color_primvar.GetInterpolation()
        if interp == UsdGeom.Tokens.vertex:
            for i in range(min(len(colors), len(bl_mesh.vertices))):
                color_layer.data[i].color = (colors[i][0], colors[i][1], colors[i][2], 1.0)
        elif interp == UsdGeom.Tokens.constant and len(colors) >= 1:
            c = colors[0]
            for i in range(len(color_layer.data)):
                color_layer.data[i].color = (c[0], c[1], c[2], 1.0)

    def _apply_transform(self, obj, prim, time_code):
        """Apply the USD prim's local transform to the Blender object."""
        local_xform = usd_utils.get_prim_local_transform(prim, time_code)
        obj.matrix_local = local_xform

    def _tag_object(self, obj, prim):
        """Tag a Blender object with USD metadata via custom properties."""
        obj["usd_stage_id"] = self.stage_id
        obj["usd_prim_path"] = str(prim.GetPath())
        obj["usd_prim_type"] = prim.GetTypeName()
        obj["usd_is_managed"] = True

    def _link_object(self, collection, obj):
        """Link an object to a collection, avoiding duplicates."""
        if obj.name not in collection.objects:
            collection.objects.link(obj)

    def _update_mesh_points(self, obj, mesh_schema, time_code):
        """Update vertex positions for an animated mesh."""
        points = mesh_schema.GetPointsAttr().Get(time_code)
        if points is None:
            return

        mesh = obj.data
        if len(points) != len(mesh.vertices):
            # Topology changed - full rebuild needed
            return

        # Fast path: use foreach_set for bulk vertex update
        flat_coords = []
        for p in points:
            flat_coords.extend([p[0], p[1], p[2]])

        mesh.vertices.foreach_set("co", flat_coords)
        mesh.update()

    def _remove_collection_recursive(self, collection):
        """Remove a collection and all its contents recursively."""
        # Remove child collections first
        for child_col in list(collection.children):
            self._remove_collection_recursive(child_col)

        # Remove objects
        for obj in list(collection.objects):
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            # Clean up orphan data
            if data and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)

        # Remove collection itself
        bpy.data.collections.remove(collection)
