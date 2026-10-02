# Coastal Stair A

Real 12-step central stair extracted from the canonical coastal scene, not regenerated. It uses the 12 authored `Stair tread*` and 12 `Stair riser*` objects in `01 | Walkable terraces and cover`. Evaluated duplicates were joined and normalized; the canonical file was only read. See `module-report.json` for every exact source name and its SHA-256.

Budget: 1344 vertices / 2592 triangles, one mesh, 2 material slots, 12 UCX step boxes (144 triangles), dimensions (4.0, 4.0217, 2.49) m.

The 1024 px BaseColor, tangent Normal, AO, and Roughness were baked from copied `GP_Coping` and `GP_WetLimestone` graphs; ORM packs AO/Roughness/zero Metallic. Source shaders use Object-coordinate procedural noise and had no production UV set, so the export uses a new smart-UV atlas. Inspect seams and texel density in Unreal. Import at scale 1.0, retain custom collision, disable generated collision, reconstruct one material from the maps, and verify Lyra step-up behavior.
