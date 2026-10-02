"""Extract the authored central stair module from the canonical coastal scene.

Run only with the canonical file open. It is read, never saved; all writes go
to Art/Exports/Environment/CoastalStair_A.
"""
import hashlib, json, math
from pathlib import Path
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
CANONICAL = ROOT / "Art/CoastalSlice/Gorilla_Coastal_Encounter.blend"
OUT = ROOT / "Art/Exports/Environment/CoastalStair_A"
ASSET = "SM_CoastalStair_A"

def numbered(base, count):
    return [base] + [f"{base}.{i:03d}" for i in range(1, count)]

SOURCE_NAMES = numbered("Stair tread", 12) + numbered("Stair riser", 12)

def evaluated_copy(source, name):
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(source.evaluated_get(dg))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.matrix_world = source.matrix_world.copy()
    return obj

def smart_uv(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.012)
    bpy.ops.object.mode_set(mode="OBJECT")

def bake_map(obj, name, bake_type, color_space, size=1024):
    image = bpy.data.images.new(name, width=size, height=size, alpha=False)
    image.colorspace_settings.name = color_space
    for mat in obj.data.materials:
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.name, node.image = "EXPORT_BAKE_TARGET", image
        mat.node_tree.nodes.active = node
    bpy.context.scene.render.engine = "CYCLES"
    bpy.context.scene.cycles.device = "CPU"
    bpy.context.scene.render.bake.margin = 8
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    if bake_type == "DIFFUSE":
        bpy.context.scene.render.bake.use_pass_direct = False
        bpy.context.scene.render.bake.use_pass_indirect = False
        bpy.context.scene.render.bake.use_pass_color = True
    bpy.ops.object.bake(type=bake_type)
    path = OUT / "Textures" / f"{name}.png"
    image.filepath_raw, image.file_format = str(path), "PNG"
    image.save()
    for mat in obj.data.materials:
        node = mat.node_tree.nodes.get("EXPORT_BAKE_TARGET")
        if node: mat.node_tree.nodes.remove(node)
    return image, path

def pack_orm(ao, roughness, size=1024):
    orm = bpy.data.images.new("T_CoastalStair_ORM", width=size, height=size, alpha=False)
    ap, rp = list(ao.pixels), list(roughness.pixels)
    px = [0.0] * (size * size * 4)
    for i in range(0, len(px), 4):
        px[i:i+4] = (ap[i], rp[i], 0.0, 1.0)
    orm.pixels.foreach_set(px)
    path = OUT / "Textures/T_CoastalStair_ORM.png"
    orm.filepath_raw, orm.file_format = str(path), "PNG"
    orm.save()
    return path

def counts(objects):
    verts = tris = 0
    for obj in objects:
        obj.data.calc_loop_triangles()
        verts += len(obj.data.vertices); tris += len(obj.data.loop_triangles)
    return verts, tris

def main():
    opened = Path(bpy.data.filepath).resolve()
    if opened != CANONICAL.resolve():
        raise RuntimeError(f"Open canonical input first; got {opened}")
    missing = [n for n in SOURCE_NAMES if bpy.data.objects.get(n) is None]
    if missing: raise RuntimeError(f"Missing source objects: {missing}")
    source_hash = hashlib.sha256(CANONICAL.read_bytes()).hexdigest()
    OUT.mkdir(parents=True, exist_ok=True); (OUT / "Textures").mkdir(exist_ok=True)

    extracted = []
    material_cache = {}
    for i, name in enumerate(SOURCE_NAMES):
        obj = evaluated_copy(bpy.data.objects[name], f"EXTRACT_{i:02d}_{name}")
        for slot in obj.material_slots:
            if slot.material:
                source_material = slot.material
                if source_material.name not in material_cache:
                    material_cache[source_material.name] = source_material.copy()
                slot.material = material_cache[source_material.name]
        bpy.context.view_layer.objects.active = obj; obj.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        obj.select_set(False); extracted.append(obj)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in extracted: obj.select_set(True)
    bpy.context.view_layer.objects.active = extracted[0]; bpy.ops.object.join()
    render_obj = bpy.context.object; render_obj.name = ASSET
    corners = [render_obj.matrix_world @ Vector(c) for c in render_obj.bound_box]
    lo = Vector(tuple(min(c[i] for c in corners) for i in range(3)))
    hi = Vector(tuple(max(c[i] for c in corners) for i in range(3)))
    anchor = Vector(((lo.x+hi.x)/2, (lo.y+hi.y)/2, lo.z))
    for v in render_obj.data.vertices: v.co -= anchor
    smart_uv(render_obj)
    render_obj["source_scene"] = str(CANONICAL.relative_to(ROOT))
    render_obj["source_objects"] = SOURCE_NAMES

    collision = []
    for i, name in enumerate(numbered("Stair riser", 12)):
        src = bpy.data.objects[name]
        world = [src.matrix_world @ Vector(c) for c in src.bound_box]
        slo = Vector(tuple(min(c[j] for c in world) for j in range(3)))
        shi = Vector(tuple(max(c[j] for c in world) for j in range(3)))
        bpy.ops.mesh.primitive_cube_add(size=1, location=(slo+shi)/2-anchor)
        col = bpy.context.object; col.name = f"UCX_{ASSET}_{i:02d}"; col.dimensions = shi-slo
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        collision.append(col)

    base, base_path = bake_map(render_obj, "T_CoastalStair_BaseColor", "DIFFUSE", "sRGB")
    normal, normal_path = bake_map(render_obj, "T_CoastalStair_Normal", "NORMAL", "Non-Color")
    ao, _ = bake_map(render_obj, "TEMP_AO", "AO", "Non-Color")
    rough, _ = bake_map(render_obj, "TEMP_Roughness", "ROUGHNESS", "Non-Color")
    orm_path = pack_orm(ao, rough)
    for temporary in (OUT/"Textures/TEMP_AO.png", OUT/"Textures/TEMP_Roughness.png"):
        temporary.unlink(missing_ok=True)
    vertices, triangles = counts([render_obj]); cverts, ctris = counts(collision)
    dims = tuple(round(v,4) for v in render_obj.dimensions)
    mats = [m.name.rsplit(".",1)[0] for m in render_obj.data.materials]

    bpy.ops.object.select_all(action="DESELECT")
    for obj in [render_obj]+collision: obj.select_set(True)
    bpy.context.view_layer.objects.active = render_obj
    fbx = OUT / f"{ASSET}.fbx"
    bpy.ops.export_scene.fbx(filepath=str(fbx), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_unit_scale=True, add_leaf_bones=False,
        bake_space_transform=False, path_mode="AUTO")
    # Make the editable delivery blend module-only. This mutates only Blender's
    # in-memory copy after FBX export; the canonical input is never saved.
    keep = {render_obj, *collision}
    for obj in list(bpy.data.objects):
        if obj not in keep:
            bpy.data.objects.remove(obj, do_unlink=True)
    for _ in range(3):
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/f"{ASSET}_Source.blend"))
    report = {
      "asset":ASSET, "source_scene":str(CANONICAL.relative_to(ROOT)),
      "source_scene_sha256_before_extraction":source_hash,
      "source_collection":"01 | Walkable terraces and cover", "source_objects":SOURCE_NAMES,
      "extraction":"evaluated duplicates; source untouched; joined and UV-atlased in export copy",
      "units":"meters", "orientation":"+Z up", "dimensions_m":dims,
      "render_mesh":{"objects":1,"vertices":vertices,"triangles":triangles,
        "material_slots":len(render_obj.data.materials),"source_materials":mats},
      "collision":{"scheme":"12 simple step-profile boxes with Unreal UCX names",
        "objects":len(collision),"vertices":cverts,"triangles":ctris,
        "plan":"Retain custom collision; verify Lyra CharacterMovement step-up behavior."},
      "textures":{"resolution":[1024,1024],"base_color":base_path.name,"normal":normal_path.name,
        "orm":orm_path.name,"packing":"R=AO G=roughness B=metallic",
        "method":"baked from copied GP_Coping and GP_WetLimestone source graphs"},
      "bake_limitations":["Source uses Object-coordinate procedural shaders and lacks production texture UVs.",
        "Extraction creates a smart-UV atlas; seams and texel density need in-engine review.",
        "Metallic is zero because both source materials are non-metallic."],
      "validation":{"status":"PENDING_INDEPENDENT_REOPEN","required":["reopen exported blend",
        "verify topology/material/collision counts","confirm canonical SHA-256 unchanged"]}}
    (OUT/"module-report.json").write_text(json.dumps(report,indent=2)+"\n")
    (OUT/"README.md").write_text(
      "# Coastal Stair A\n\nReal 12-step central stair extracted from the canonical coastal scene, not regenerated. "
      "It uses the 12 authored `Stair tread*` and 12 `Stair riser*` objects in "
      "`01 | Walkable terraces and cover`. Evaluated duplicates were joined and normalized; the canonical "
      "file was only read. See `module-report.json` for every exact source name and its SHA-256.\n\n"
      f"Budget: {vertices} vertices / {triangles} triangles, one mesh, {len(render_obj.data.materials)} material "
      f"slots, {len(collision)} UCX step boxes ({ctris} triangles), dimensions {dims} m.\n\n"
      "The 1024 px BaseColor, tangent Normal, AO, and Roughness were baked from copied `GP_Coping` and "
      "`GP_WetLimestone` graphs; ORM packs AO/Roughness/zero Metallic. Source shaders use Object-coordinate "
      "procedural noise and had no production UV set, so the export uses a new smart-UV atlas. Inspect seams "
      "and texel density in Unreal. Import at scale 1.0, retain custom collision, disable generated collision, "
      "reconstruct one material from the maps, and verify Lyra step-up behavior.\n")
    print("COASTAL_STAIR_EXTRACTION_COMPLETE", json.dumps(report), flush=True)

if __name__ == "__main__": main()
