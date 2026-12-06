# BlenderUSD

A Blender add-on for working with live USD stages inside Blender: composition, layers, references, payloads, variants, and materializing prims as Blender objects. The UI lives in the 3D Viewport sidebar, under the **USD** tab.

## Requirements

- Blender 4.4 or later (the add-on uses Blender's bundled USD Python modules)
- No extra Python packages

## Install

1. Clone this repository, or zip the `blender_usd` folder.
2. In Blender, open **Edit → Preferences → Add-ons**.
3. Use **Install from Disk** and choose the `blender_usd` folder or the zip.
4. Enable **BlenderUSD - USD Stage Integration**.

## Use

1. Open the 3D Viewport sidebar (N) and select the **USD** tab.
2. Add a USD file as a live stage.
3. Prims can be materialized as Blender objects. Use the composition, layer stack, and variant panels to work with the stage.

## License

This add-on imports Blender's Python API (`bpy`), so it is licensed under the GNU General Public License v3.0. See [LICENSE](LICENSE).
