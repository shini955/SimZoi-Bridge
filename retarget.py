"""Run by Blender in the background by SimZoi Bridge."""
import bpy
import json
import os
import sys
import zipfile
sys.dont_write_bytecode = True

args = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
base = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, base)

# O arquivo aberto pelo Blender é o rig Velvet original.
target = next((o for o in bpy.data.objects if o.type == "ARMATURE"
               and "pelvis" in o.data.bones and "upperarm_l" in o.data.bones), None)
if not target:
    raise RuntimeError("Velvet rig not found in the target file.")
raw = os.path.splitext(args["source"])[1].lower() in (".package", ".animation")
template = args.get("template") if raw else args["source"]
with bpy.data.libraries.load(template, link=False) as (src, dst):
    candidates = [n for n in src.objects if n.endswith("Rig (auRig)")]
    if args.get("source_object"):
        candidates = [n for n in src.objects if n == args["source_object"]]
    if not candidates and not args.get("source_object"):
        candidates = [n for n in src.objects if "rig" in n.lower() or "armature" in n.lower()]
    if not candidates:
        raise RuntimeError("No Sims rig candidate found in the file.")
    dst.objects = candidates
matches = [o for o in dst.objects if o and o.type == "ARMATURE" and "b__Spine0__" in o.data.bones]
if len(matches) != 1:
    raise RuntimeError("Expected one Sims rig. Found: " + repr([o.name for o in matches]))
source = matches[0]
if source.name not in bpy.context.scene.objects:
    bpy.context.collection.objects.link(source)
if source.type != "ARMATURE":
    raise RuntimeError("The source object is not an armature.")
if raw:
    if os.path.splitext(args["source"])[1].lower() == ".package":
        from dbpf import read_clip
        data = read_clip(args["source"], args.get("clip_index", 0))
    else:
        with open(args["source"], "rb") as f:
            data = f.read()
    # O complemento instalado fornece o leitor de CLIP e a aplicação ao rig.
    import importlib
    for folder in bpy.utils.script_paths(subdir="addons"):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    try:
        rig = importlib.import_module("sims4_blender_addon.rig")
        studio = importlib.import_module("sims4_blender_addon.studio")
    except ImportError as exc:
        raise RuntimeError("Install sims4_blender_addon in this Blender version to read CLIPs.") from exc
    source.animation_data_clear()
    for p in source.pose.bones:
        for c in p.constraints:
            c.mute = True
        p.matrix_basis.identity()
    bpy.context.view_layer.objects.active = source
    source.select_set(True)
    clip = rig.parse_clip(data)
    if not studio._apply_clip(bpy.context, source, clip):
        raise RuntimeError("No CLIP channels match the source rig.")
if args.get("action"):
    action = bpy.data.actions.get(args["action"])
    if not action:
        raise RuntimeError("Action not found: " + args["action"])
    source.animation_data_create().action = action
if not source.animation_data or not source.animation_data.action:
    raise RuntimeError("The source rig has no active Action.")

scene = bpy.context.scene
action = source.animation_data.action
start, end = map(lambda x: int(round(x)), action.frame_range)
if end <= start:
    raise RuntimeError("The Action must contain at least two frames.")
scene.render.fps, scene.render.fps_base = 30, 1.0
scene.frame_start, scene.frame_end = start, end
from solver import run
run(source, target, start, end, target.name + "_Sims4_Retarget")
# A Action já foi verificada. Deixa somente o Velvet visível na cópia de inspeção.
source.hide_set(True)
for obj in bpy.context.selected_objects:
    obj.select_set(False)
target.select_set(True)
bpy.context.view_layer.objects.active = target
out = os.path.abspath(args["output"])
os.makedirs(os.path.dirname(out), exist_ok=True)
if args.get("save_blend"):
    bpy.ops.wm.save_as_mainfile(filepath=os.path.splitext(out)[0] + ".blend")
if args.get("fbx", True):
    # Reutiliza as opções de exportação fornecidas pelo kit.
    with zipfile.ZipFile(args["kit_zip"]) as z:
        code = z.read("velvet_animator/export.py")
    namespace = {"__name__": "velvet_export"}
    exec(compile(code, "velvet_animator/export.py", "exec"), namespace)
    namespace["export_fbx"](target, out, start, end)
print(json.dumps({"status":"ok", "frames":end-start+1, "output":out}, ensure_ascii=False))
