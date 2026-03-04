"""
PrimMaterializer - Creates read-only Blender proxy objects that display USD stage data.

Objects created by this module are NOT editable Blender objects. They are
lightweight display proxies that read geometry/light/camera data directly
from the USD stage. The USD file on disk is the single source of truth.

Key principles:
- Blender mesh data is a DISPLAY CACHE, regenerated from USD on demand
- Edit mode is blocked on USD proxy objects
- Transforms can be modified (written to USD session layer)
- Materials are created from UsdPreviewSurface -> Principled BSDF
"""

import bpy
import math
from pxr import Usd, UsdGeom, UsdLux, UsdShade, Sdf, Gf, Vt

from . import usd_utils
from .stage_cache import StageCache

# Custom property key that marks objects as USD proxies
USD_PROXY_TAG = "usd_is_proxy"


class PrimMaterializer:
    """Creates read-only Blender proxy objects from USD stage data."""

    def __init__(self, stage_id: str):
        self.stage_id = stage_id
        self.cache = StageCache.get()
        self._entry = self.cache.get_entry(stage_id)
        if self._entry is None:
            raise ValueError(f"Stage not found: {stage_id}")
        self.stage = self._entry.stage
        self.up_axis_rotation = usd_utils.get_stage_up_axis_rotation(self.stage)
        self._material_cache = {}  # USD material path -> Blender material

    def materialize_all(self, context: bpy.types.Context,
                        time_code: Usd.TimeCode = Usd.TimeCode.Default()) -> bpy.types.Collection:
        """Create proxy objects for all prims in the stage."""
        root_collection = self._get_or_create_root_collection(context)
        self._entry.collection_name = root_collection.name
        self._material_cache.clear()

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
        """Create proxy objects for a single prim and its children."""
        prim = self.stage.GetPrimAtPath(prim_path)
        if not prim.IsValid():
            return

        materialized = set()
        self._materialize_subtree(context, parent_collection, prim, time_code, materialized)

    def refresh_from_stage(self, context: bpy.types.Context,
                           time_code: Usd.TimeCode = Usd.TimeCode.Default()):
        """Re-read all proxy object data from the USD stage.

        This is the core "live stage" operation - it regenerates all
        display cache data from the USD file on disk.
        """
        root_col_name = self._entry.collection_name
        if not root_col_name:
            return

        root_col = bpy.data.collections.get(root_col_name)
        if root_col is None:
            return

        for obj in root_col.all_objects:
            if obj.get("usd_stage_id") != self.stage_id:
                continue

            prim_path = obj.get("usd_prim_path", "")
            if not prim_path:
                continue

            prim = self.stage.GetPrimAtPath(prim_path)
            if not prim.IsValid():
                continue

            # Re-read transform from USD
            xformable = UsdGeom.Xformable(prim)
            if xformable:
                obj.matrix_local = usd_utils.get_prim_local_transform(prim, time_code)

            # Re-read mesh geometry from USD
            if obj.type == 'MESH' and prim.IsA(UsdGeom.Mesh):
                self._rebuild_mesh_from_usd(obj, UsdGeom.Mesh(prim), time_code)

    def update_time(self, context: bpy.types.Context, time_code: Usd.TimeCode):
        """Update proxy objects for a new time code (frame change)."""
        root_col_name = self._entry.collection_name
        if not root_col_name:
            return

        root_col = bpy.data.collections.get(root_col_name)
        if root_col is None:
            return

        for obj in root_col.all_objects:
            if obj.get("usd_stage_id") != self.stage_id:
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
                obj.matrix_local = usd_utils.get_prim_local_transform(prim, time_code)

            # Update mesh vertices if animated
            if obj.type == 'MESH' and prim.IsA(UsdGeom.Mesh):
                mesh_schema = UsdGeom.Mesh(prim)
                points_attr = mesh_schema.GetPointsAttr()
                if points_attr.GetNumTimeSamples() > 1:
                    self._update_mesh_points(obj, mesh_schema, time_code)

    def cleanup(self, context: bpy.types.Context):
        """Remove all proxy objects/collections for this stage."""
        root_col_name = self._entry.collection_name
        if not root_col_name:
            return

        root_col = bpy.data.collections.get(root_col_name)
        if root_col is None:
            return

        self._remove_collection_recursive(root_col)
        self._entry.collection_name = ""
        self._material_cache.clear()

    # ---- Private: subtree traversal ----

    def _get_or_create_root_collection(self, context):
        existing_name = self._entry.collection_name
        if existing_name:
            col = bpy.data.collections.get(existing_name)
            if col is not None:
                return col

        name = usd_utils.make_collection_name("/", self._entry.display_name)
        col = bpy.data.collections.new(name)
        context.scene.collection.children.link(col)
        col["usd_stage_id"] = self.stage_id
        col["usd_prim_path"] = "/"
        return col

    def _materialize_subtree(self, context, parent_collection, prim, time_code, materialized):
        for child in prim.GetChildren():
            if not child.IsActive():
                continue

            prim_path = str(child.GetPath())
            if prim_path in materialized:
                continue

            category = usd_utils.get_prim_type_category(child)

            if category == "xform":
                sub_col = self._get_or_create_subcollection(parent_collection, child)
                materialized.add(prim_path)
                self._materialize_subtree(context, sub_col, child, time_code, materialized)

            elif category == "mesh":
                try:
                    obj = self._create_mesh_proxy(child, time_code)
                    if obj:
                        self._link_object(parent_collection, obj)
                        self._apply_transform(obj, child, time_code)
                        self._apply_material(obj, child)
                        materialized.add(prim_path)
                except Exception as e:
                    print(f"[BlenderUSD] Failed to create mesh proxy {prim_path}: {e}")
                self._materialize_subtree(context, parent_collection, child, time_code, materialized)

            elif category == "camera":
                try:
                    obj = self._create_camera_proxy(child, time_code)
                    if obj:
                        self._link_object(parent_collection, obj)
                        self._apply_transform(obj, child, time_code)
                        materialized.add(prim_path)
                except Exception as e:
                    print(f"[BlenderUSD] Failed to create camera proxy {prim_path}: {e}")

            elif category == "light":
                try:
                    obj = self._create_light_proxy(child, time_code)
                    if obj:
                        self._link_object(parent_collection, obj)
                        self._apply_transform(obj, child, time_code)
                        materialized.add(prim_path)
                except Exception as e:
                    print(f"[BlenderUSD] Failed to create light proxy {prim_path}: {e}")

            else:
                self._materialize_subtree(context, parent_collection, child, time_code, materialized)

    def _get_or_create_subcollection(self, parent_collection, prim):
        prim_path = str(prim.GetPath())
        col_name = usd_utils.make_collection_name(prim_path)

        for child_col in parent_collection.children:
            if child_col.get("usd_prim_path") == prim_path and \
               child_col.get("usd_stage_id") == self.stage_id:
                return child_col

        col = bpy.data.collections.new(col_name)
        parent_collection.children.link(col)
        col["usd_stage_id"] = self.stage_id
        col["usd_prim_path"] = prim_path
        return col

    # ---- Private: proxy object creation ----

    def _create_mesh_proxy(self, prim, time_code):
        """Create a read-only mesh proxy that displays USD mesh data."""
        mesh_schema = UsdGeom.Mesh(prim)

        points = mesh_schema.GetPointsAttr().Get(time_code)
        face_vertex_counts = mesh_schema.GetFaceVertexCountsAttr().Get(time_code)
        face_vertex_indices = mesh_schema.GetFaceVertexIndicesAttr().Get(time_code)

        if points is None or face_vertex_counts is None or face_vertex_indices is None:
            return None

        prim_name = usd_utils.make_blender_name(str(prim.GetPath()))
        bl_mesh = bpy.data.meshes.new(prim_name)

        # Build mesh from USD data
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

        # UVs
        self._import_uvs(bl_mesh, mesh_schema, time_code)

        # Display colors
        self._import_display_color(bl_mesh, mesh_schema, time_code)

        bl_mesh.update()
        bl_mesh.validate()

        # Create object
        obj = bpy.data.objects.new(prim_name, bl_mesh)

        # Subdivision
        subdiv_scheme = mesh_schema.GetSubdivisionSchemeAttr().Get()
        if subdiv_scheme and subdiv_scheme != "none":
            mod = obj.modifiers.new("Subdivision", 'SUBSURF')
            if subdiv_scheme == "catmullClark":
                mod.subdivision_type = 'CATMULL_CLARK'
            elif subdiv_scheme == "loop":
                mod.subdivision_type = 'SIMPLE'

        self._make_proxy(obj, prim)
        return obj

    def _create_camera_proxy(self, prim, time_code):
        """Create a read-only camera proxy."""
        cam_schema = UsdGeom.Camera(prim)
        prim_name = usd_utils.make_blender_name(str(prim.GetPath()))

        bl_camera = bpy.data.cameras.new(prim_name)

        projection = cam_schema.GetProjectionAttr().Get(time_code)
        if projection == UsdGeom.Tokens.orthographic:
            bl_camera.type = 'ORTHO'
        else:
            bl_camera.type = 'PERSP'

        focal_length = cam_schema.GetFocalLengthAttr().Get(time_code)
        if focal_length is not None:
            bl_camera.lens = focal_length

        clipping_range = cam_schema.GetClippingRangeAttr().Get(time_code)
        if clipping_range is not None:
            bl_camera.clip_start = clipping_range[0]
            bl_camera.clip_end = clipping_range[1]

        obj = bpy.data.objects.new(prim_name, bl_camera)
        self._make_proxy(obj, prim)
        return obj

    def _create_light_proxy(self, prim, time_code):
        """Create a read-only light proxy."""
        light_type = usd_utils.get_usd_light_type(prim)
        if light_type is None:
            return None

        prim_name = usd_utils.make_blender_name(str(prim.GetPath()))
        bl_light = bpy.data.lights.new(prim_name, light_type)

        props = usd_utils.get_usd_light_properties(prim, time_code)
        for key, value in props.items():
            if hasattr(bl_light, key):
                setattr(bl_light, key, value)

        obj = bpy.data.objects.new(prim_name, bl_light)
        self._make_proxy(obj, prim)
        return obj

    # ---- Private: proxy protection ----

    def _make_proxy(self, obj, prim):
        """Tag and lock an object as a USD proxy.

        USD proxies are read-only display objects. Their geometry comes
        from the USD stage on disk, not from Blender's data. Users can
        transform them (overrides go to the session layer) but cannot
        enter edit mode or modify the mesh/camera/light data directly.
        """
        # Tag as USD proxy
        obj[USD_PROXY_TAG] = True
        obj["usd_stage_id"] = self.stage_id
        obj["usd_prim_path"] = str(prim.GetPath())
        obj["usd_prim_type"] = prim.GetTypeName()
        obj["usd_is_managed"] = True

        # Display as proxy in viewport (wireframe overlay hint)
        obj.display_type = 'SOLID'

        # Set a custom color to distinguish USD proxies visually
        obj.color = (0.4, 0.7, 1.0, 1.0)  # Light blue tint

    # ---- Private: material handling ----

    def _apply_material(self, obj, prim):
        """Apply USD material to the Blender object."""
        material_binding = UsdShade.MaterialBindingAPI(prim)
        bound_material, _ = material_binding.ComputeBoundMaterial()

        if not bound_material:
            return

        mat_path = str(bound_material.GetPath())
        bl_mat = self._get_or_create_material(bound_material, mat_path)

        if bl_mat:
            obj.data.materials.append(bl_mat)

    def _get_or_create_material(self, usd_material, mat_path):
        """Convert a UsdShade.Material to a Blender material with Principled BSDF."""
        if mat_path in self._material_cache:
            return self._material_cache[mat_path]

        mat_name = Sdf.Path(mat_path).name
        bl_mat = bpy.data.materials.get(f"[USD] {mat_name}")
        if bl_mat is None:
            bl_mat = bpy.data.materials.new(f"[USD] {mat_name}")

        bl_mat.use_nodes = True
        bl_mat["usd_material_path"] = mat_path
        bl_mat["usd_stage_id"] = self.stage_id

        # Find the surface shader
        surface_output = usd_material.GetSurfaceOutput()
        if not surface_output:
            self._material_cache[mat_path] = bl_mat
            return bl_mat

        connected_sources = surface_output.GetConnectedSources()
        if not connected_sources or not connected_sources[0]:
            self._material_cache[mat_path] = bl_mat
            return bl_mat

        shader_prim = None
        for source_info in connected_sources[0]:
            shader_prim = source_info.source.GetPrim()
            break

        if shader_prim is None:
            self._material_cache[mat_path] = bl_mat
            return bl_mat

        shader = UsdShade.Shader(shader_prim)
        shader_id = shader.GetIdAttr().Get()

        if shader_id == "UsdPreviewSurface":
            self._convert_preview_surface(bl_mat, shader)

        self._material_cache[mat_path] = bl_mat
        return bl_mat

    def _convert_preview_surface(self, bl_mat, usd_shader):
        """Convert UsdPreviewSurface parameters to Principled BSDF."""
        nodes = bl_mat.node_tree.nodes
        links = bl_mat.node_tree.links

        # Clear default nodes
        nodes.clear()

        # Create Principled BSDF and Output
        principled = nodes.new('ShaderNodeBsdfPrincipled')
        principled.location = (0, 0)
        output = nodes.new('ShaderNodeOutputMaterial')
        output.location = (300, 0)
        links.new(principled.outputs['BSDF'], output.inputs['Surface'])

        # Map UsdPreviewSurface inputs to Principled BSDF
        input_map = {
            "diffuseColor": "Base Color",
            "metallic": "Metallic",
            "roughness": "Roughness",
            "ior": "IOR",
            "opacity": "Alpha",
            "emissiveColor": "Emission Color",
        }

        for usd_input_name, bsdf_input_name in input_map.items():
            usd_input = usd_shader.GetInput(usd_input_name)
            if not usd_input or not usd_input.Get():
                continue

            value = usd_input.Get()

            # Check if connected to a texture
            connected = usd_input.GetConnectedSources()
            if connected and connected[0]:
                for source_info in connected[0]:
                    tex_shader = UsdShade.Shader(source_info.source.GetPrim())
                    tex_id = tex_shader.GetIdAttr().Get()
                    if tex_id == "UsdUVTexture":
                        self._add_texture_node(
                            bl_mat, principled, bsdf_input_name, tex_shader
                        )
                        break
                continue

            # Set constant value
            if bsdf_input_name in principled.inputs:
                input_socket = principled.inputs[bsdf_input_name]
                if hasattr(value, '__len__') and len(value) == 3:
                    input_socket.default_value = (value[0], value[1], value[2], 1.0)
                elif isinstance(value, (int, float)):
                    input_socket.default_value = float(value)

        # Handle opacity -> blend mode
        opacity_input = usd_shader.GetInput("opacity")
        if opacity_input:
            opacity_val = opacity_input.Get()
            if opacity_val is not None and isinstance(opacity_val, (int, float)) and opacity_val < 1.0:
                bl_mat.blend_method = 'BLEND' if hasattr(bl_mat, 'blend_method') else None

    def _add_texture_node(self, bl_mat, principled, input_name, usd_tex_shader):
        """Add an image texture node connected to the Principled BSDF."""
        nodes = bl_mat.node_tree.nodes
        links = bl_mat.node_tree.links

        file_input = usd_tex_shader.GetInput("file")
        if not file_input:
            return

        file_value = file_input.Get()
        if not file_value:
            return

        # Get the resolved file path
        file_path = str(file_value.resolvedPath) if hasattr(file_value, 'resolvedPath') else str(file_value)
        if not file_path:
            file_path = str(file_value.path) if hasattr(file_value, 'path') else str(file_value)

        if not file_path:
            return

        # Create Image Texture node
        tex_node = nodes.new('ShaderNodeTexImage')
        tex_node.location = (-400, principled.location.y)

        # Try to load the image
        try:
            image = bpy.data.images.load(file_path, check_existing=True)
            tex_node.image = image

            # Set colorspace
            if input_name in ("Metallic", "Roughness", "Alpha", "Normal"):
                image.colorspace_settings.name = 'Non-Color'
        except Exception as e:
            print(f"[BlenderUSD] Failed to load texture {file_path}: {e}")

        # Connect to principled
        if input_name in principled.inputs:
            links.new(tex_node.outputs['Color'], principled.inputs[input_name])

    # ---- Private: mesh rebuild from USD ----

    def _rebuild_mesh_from_usd(self, obj, mesh_schema, time_code):
        """Completely rebuild mesh data from USD stage (the 'live' operation)."""
        points = mesh_schema.GetPointsAttr().Get(time_code)
        face_vertex_counts = mesh_schema.GetFaceVertexCountsAttr().Get(time_code)
        face_vertex_indices = mesh_schema.GetFaceVertexIndicesAttr().Get(time_code)

        if points is None or face_vertex_counts is None or face_vertex_indices is None:
            return

        old_mesh = obj.data
        prim_name = old_mesh.name

        # Create new mesh from USD data
        new_mesh = bpy.data.meshes.new(prim_name + "_tmp")

        vertices = [(p[0], p[1], p[2]) for p in points]
        faces = []
        offset = 0
        for count in face_vertex_counts:
            face = [face_vertex_indices[offset + i] for i in range(count)]
            faces.append(face)
            offset += count

        new_mesh.from_pydata(vertices, [], faces)

        # UVs and display colors
        self._import_uvs(new_mesh, mesh_schema, time_code)
        self._import_display_color(new_mesh, mesh_schema, time_code)

        new_mesh.update()
        new_mesh.validate()

        # Swap mesh data
        obj.data = new_mesh
        new_mesh.name = prim_name

        # Remove old mesh
        if old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    def _update_mesh_points(self, obj, mesh_schema, time_code):
        """Fast path: update only vertex positions from USD."""
        points = mesh_schema.GetPointsAttr().Get(time_code)
        if points is None:
            return

        mesh = obj.data
        if len(points) != len(mesh.vertices):
            # Topology changed - full rebuild
            self._rebuild_mesh_from_usd(obj, mesh_schema, time_code)
            return

        flat_coords = []
        for p in points:
            flat_coords.extend([p[0], p[1], p[2]])

        mesh.vertices.foreach_set("co", flat_coords)
        mesh.update()

    # ---- Private: UV and color import ----

    def _import_uvs(self, bl_mesh, mesh_schema, time_code):
        primvars_api = UsdGeom.PrimvarsAPI(mesh_schema.GetPrim())
        for primvar in primvars_api.GetAuthoredPrimvars():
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
                for i, loop in enumerate(bl_mesh.loops):
                    if indices and i < len(indices):
                        idx = indices[i]
                    else:
                        idx = i
                    if idx < len(uv_data):
                        uv_layer.data[i].uv = (uv_data[idx][0], uv_data[idx][1])
            elif interp == UsdGeom.Tokens.vertex:
                for i, loop in enumerate(bl_mesh.loops):
                    vi = loop.vertex_index
                    if vi < len(uv_data):
                        uv_layer.data[i].uv = (uv_data[vi][0], uv_data[vi][1])

    def _import_display_color(self, bl_mesh, mesh_schema, time_code):
        primvars_api = UsdGeom.PrimvarsAPI(mesh_schema.GetPrim())
        color_primvar = primvars_api.GetPrimvar("displayColor")
        if not color_primvar or not color_primvar.IsDefined():
            return

        colors = color_primvar.Get(time_code)
        if colors is None or len(colors) == 0:
            return

        color_layer = bl_mesh.color_attributes.new(
            name="displayColor", type='FLOAT_COLOR',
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

    # ---- Private: helpers ----

    def _apply_transform(self, obj, prim, time_code):
        obj.matrix_local = usd_utils.get_prim_local_transform(prim, time_code)

    def _link_object(self, collection, obj):
        if obj.name not in collection.objects:
            collection.objects.link(obj)

    def _remove_collection_recursive(self, collection):
        for child_col in list(collection.children):
            self._remove_collection_recursive(child_col)

        for obj in list(collection.objects):
            data = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if data and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Camera):
                    bpy.data.cameras.remove(data)
                elif isinstance(data, bpy.types.Light):
                    bpy.data.lights.remove(data)
                elif isinstance(data, bpy.types.Material):
                    bpy.data.materials.remove(data)

        bpy.data.collections.remove(collection)
