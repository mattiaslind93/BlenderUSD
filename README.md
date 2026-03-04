# BlenderUSD - USD Stage Integration for Blender

Deep USD (Universal Scene Description) stage integration addon for Blender 4.4+. Provides live stage loading, composition, and scene assembly - bringing Maya/Houdini-level USD workflows to Blender.

## Features

- **Live USD Stages** - Load USD files as live stages, not static imports
- **Real Scene Objects** - USD prims appear as actual Blender meshes, lights, and cameras (not empties)
- **Composition** - Sublayers, references, payloads, and variant sets
- **Layer Stack Management** - Visual sublayer ordering with mute/unmute
- **Variant Selection** - Switch variants directly in the viewport
- **Transform Sync** - Bidirectional: move objects in Blender, overrides write to USD session layer
- **Animation** - Time-varying USD data updates on frame change
- **Persistence** - Stage configuration saves with your .blend file

## Requirements

- Blender 4.4 or newer (for bundled USD Python modules)
- No external dependencies - uses Blender's bundled OpenUSD

## Installation

1. Download or clone this repository
2. In Blender: Edit > Preferences > Add-ons > Install
3. Select the `blender_usd` folder
4. Enable "BlenderUSD - USD Stage Integration"

## Usage

1. Open the 3D Viewport sidebar (N) and find the "USD" tab
2. Click the **+** button to load a USD file
3. Prims are automatically materialized as Blender objects
4. Use the **Composition** sub-panel to add sublayers, references, or payloads
5. Select a USD-managed object to see its variants and prim properties

## Architecture

```
blender_usd/
  core/           # StageCache, PrimMaterializer, composition, sync
  operators/      # Stage load/close, materialize, layer/reference/variant ops
  ui/             # N-panels: Stage Manager, Layer Stack, Variants, Prim Info
  handlers/       # Frame change, depsgraph, save/load lifecycle
  hooks/          # USDHook extensions for Blender's built-in USD I/O
  properties/     # Scene-level USD stage tracking
```

## Roadmap

- **Phase 1** (current): Operator-based UI with core materialization
- **Phase 2**: Custom USD Composition node tree for visual stage assembly
- **Phase 3**: PointInstancer, UsdSkel, UsdShade support
- **Phase 4**: Hydra viewport rendering, asset browser integration

## License

Apache 2.0
