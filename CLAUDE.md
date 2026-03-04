# BlenderUSD - Claude Development Notes

## Vad projektet är

En Blender-addon (4.4+) för riktig USD stage-integration, tänkt för pipeline-arbete tillsammans med Maya- och Houdini-artister som kör USD stages (Solaris, Maya USD).

**Målet**: Öppna samma USD stage som kollegorna, se senaste ändringarna, editera i Blender, och skriva tillbaka ändringar som alla kan se.

**Viktig arkitekturbegränsning**: Blender kan INTE rendera USD stages direkt via Hydra från Python (BlenderSceneDelegate är hårdkodad i C++). Vi skapar proxy-objekt i Blender MEN med live-koppling till stagen. Skillnaden mot en importer: objekten uppdateras från disk, edits skrivs tillbaka till en edit layer (.usd-fil), och stagen hålls öppen.

## Arkitektur

```
USD-filer på disk (delade med Maya/Houdini)
        │
    StageCache (håller Usd.Stage öppen)
        │
    FileWatcher (detekterar ändringar på disk)
        │
    PrimMaterializer (skapar Blender proxy-objekt)
        │                          │
   Blender viewport         EditLayerManager
   (Storm rekommenderad)    (skriver edits till .usd-fil)
```

## Vad som är gjort

### Fas 0 - Initial addon (komplett)
- **StageCache** (`core/stage_cache.py`): Singleton som håller USD stages öppna, UUID-baserad, serialize/restore för persistens
- **PrimMaterializer** (`core/prim_materializer.py`): Skapar Blender proxy-objekt (meshes, ljus, kameror) från USD prims med material (UsdPreviewSurface → Principled BSDF)
- **Composition** (`core/composition.py`): Sublayers, references, payloads, variants
- **PrimSync** (`core/prim_sync.py`): Transform-synk Blender → USD
- **Operatorer**: Stage load/close/reload, materialize, layer ops, reference ops, variant ops, sync, export
- **UI-paneler**: Stage manager, layer stack, variant selection, prim properties
- **Handlers**: frame_change, depsgraph (transform writeback), lifecycle (save/load)
- **Properties**: Scene-level stage tracking
- Git repo: https://github.com/mattiaslind93/BlenderUSD, PR #1

### Fas 1 - Pipeline-kärna (påbörjad, ~50% klar)
- **EditLayerManager** (`core/edit_layer.py`) ✅ NY FIL - Skapar/öppnar edit layers som sublayer i stagen, sparar till disk, serialize/restore
- **FileWatcher** (`core/file_watcher.py`) ✅ NY FIL - Polling-baserad filövervakning via bpy.app.timers, detekterar mtime-ändringar
- **StageCache** (`core/stage_cache.py`) ✅ UPPDATERAD - Edit layer-stöd, get_referenced_files(), setup_file_watching(), mark_out_of_date()
- **PrimSync** (`core/prim_sync.py`) ✅ UPPDATERAD - Skriver nu till edit layer (inte bara session layer)
- **Depsgraph handler** (`handlers/depsgraph.py`) ✅ UPPDATERAD - Använder edit layer via prim_sync

## Vad som återstår

### Fas 1 - Pipeline-kärna (resterande)
- [ ] `operators/edit_layer_ops.py` - Operatorer: skapa/välj/spara edit layer
- [ ] Uppdatera `operators/stage_ops.py` - Edit layer-val vid stage load, auto-reload toggle
- [ ] Uppdatera `ui/stage_manager_panel.py` - Synk-status, edit layer info, save-knapp, auto-reload
- [ ] Uppdatera `properties/prim_binding.py` - edit_layer_path, auto_reload, is_synced properties
- [ ] Uppdatera `preferences.py` - file_watch_interval, default_auto_reload
- [ ] Uppdatera `handlers/lifecycle.py` - Validera filer vid restore, varning om saknade
- [ ] Uppdatera `__init__.py` - Registrera edit_layer, file_watcher

### Fas 2 - Proxy-förbättringar + Material
- [ ] Förbättra `prim_materializer.py` - Komplett UsdPreviewSurface-konvertering (normal maps, metallic, roughness, opacity, emissive, UDIM, textursökvägar)
- [ ] Uppdatera `proxy_guard.py` - Blockera sculpt/weight paint, tydligare meddelanden
- [ ] Uppdatera `prim_properties_panel.py` - Visa "USD Managed", edit layer target info

### Fas 3 - Lazy Loading + GPU Overlay
- [ ] `core/bbox_cache.py` - Bounding box-extraktion via UsdGeom.BBoxCache
- [ ] `ui/viewport_overlay.py` - GPU draw handler för wireframe bounding boxes
- [ ] `operators/payload_ops.py` - Load/unload payload per prim
- [ ] Uppdatera stage_ops - LoadNone som default, selektiv payload-laddning

### Fas 4 - UI Polish + Pipeline
- [ ] Fullständig stage manager panel med alla kontroller
- [ ] Storm viewport setup-operator
- [ ] Layer stack panel med edit layer-markering
- [ ] Förbättrad persistens med validering

## Tekniska beslut

- **Hydra Storm rekommenderas** som viewport-renderer för bästa visuell matchning med Houdini/Maya
- **Edit layers** = riktiga .usd-filer på disk som andra artister kan se (inte bara in-memory session layer)
- **FileWatcher** använder mtime-polling (portabelt, ingen extern dependency) via bpy.app.timers
- **pxr moduler** tillgängliga via `bpy.utils.expose_bundled_modules()` i Blender 4.4+
- **UsdImagingGL** finns troligtvis i Blenders bundlade pxr men kräver OpenGL-kontextdelning som inte är praktiskt möjligt från Python-addon

## Kända problem

- `PrimvarsAPI` måste användas istället för att anropa GetAuthoredPrimvars() direkt på Mesh - fix: `UsdGeom.PrimvarsAPI(prim)`
- `prim_materializer.py` har modifierats i working tree med material-stöd men inte fullt integrerat med edit layer-systemet
- `proxy_guard.py` finns som ny fil men är inte registrerad i `__init__.py` ännu

## Detaljerad plan

Se `/Users/mattiaslind/.claude/plans/curried-petting-gray.md` för fullständig implementationsplan med alla faser.
