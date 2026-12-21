"""Retarget pelos controles do Velvet. Todas as medidas de pose são no espaço do armature destino."""
import bpy
import math
from mathutils import Quaternion, Vector

def rotation(m):
    return m.to_quaternion().normalized()

def angle(a, b):
    q = a.normalized().rotation_difference(b.normalized())
    return math.degrees(2 * math.atan2(math.sqrt(q.x*q.x + q.y*q.y + q.z*q.z), abs(q.w)))

def run(source, target, start, end, action_name):
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    S = source.pose.bones
    T = target.pose.bones
    Sd = source.data.bones
    Td = target.data.bones
    saved_frame = sc.frame_current
    active = vl.objects.active
    original = target.animation_data.action if target.animation_data else None
    source_action = source.animation_data.action
    def signature(action):
        curves = [fc for layer in action.layers for strip in layer.strips
                  for bag in strip.channelbags for fc in bag.fcurves]
        return (action.name, tuple(action.frame_range), len(curves),
                sum(len(fc.keyframe_points) for fc in curves))
    source_signature = signature(source_action)

    mapping = {
        "pelvis": ("b", "b__Pelvis__"),
        "spine_01": ("b", "b__Spine0__"), "spine_02": ("b", "b__Spine0__"),
        "spine_03": ("s", "b__Spine0__", "b__Spine1__", .52),
        "spine_04": ("s", "b__Spine1__", "b__Spine2__", .27),
        "spine_05": ("b", "b__Spine2__"), "neck_01": ("b", "b__Neck__"),
        "neck_02": ("s", "b__Neck__", "b__Head__", .5), "head": ("b", "b__Head__")}
    controls = {g: ("Hips" if g == "pelvis" else "fk_" + g) for g in mapping}
    aim = {}
    names = {"clavicle":"Clavicle", "upperarm":"UpperArm", "lowerarm":"Forearm", "hand":"Hand",
             "thigh":"Thigh", "calf":"Calf", "foot":"Foot", "ball":"Toe"}
    children = {"clavicle":"upperarm", "upperarm":"lowerarm", "lowerarm":"hand",
                "thigh":"calf", "calf":"foot"}
    for side, suffix in (("L","l"),("R","r")):
        for g, s in names.items():
            key = g + "_" + suffix
            mapping[key] = ("b", f"b__{side}_{s}__")
            controls[key] = "fk_" + key
            if g in children:
                child = children[g]
                aim[key] = (child+"_"+suffix, f"b__{side}_{s}__", f"b__{side}_{names[child]}__")
        for dst, src in (("thumb","Thumb"),("index","Index"),("middle","Mid"),("ring","Ring"),("pinky","Pinky")):
            for i in range(3):
                key = f"{dst}_0{i+1}_{suffix}"
                mapping[key] = ("b", f"b__{side}_{src}{i}__")
                controls[key] = "fk_" + key

    required_src = {n for spec in mapping.values() for n in spec[1:3] if isinstance(n,str)}
    required_src |= {f"b__{s}_{n}__" for s in ("L","R") for n in ("Thigh","Calf","Foot")}
    missing = ([n for n in mapping if n not in Td] +
               [n for n in controls.values() if n not in T] +
               [n for n in required_src if n not in Sd])
    if missing:
        raise RuntimeError("Required bones missing: " + ", ".join(sorted(set(missing))))
    for n, prop in [(n,"fk") for n in ("Hand.L","Hand.R","Foot.L","Foot.R")] + [("Body","plant")]:
        if n not in T or prop not in T[n]:
            raise RuntimeError(f"Missing control/property: {n}[{prop}]")
    for n in controls.values():
        if T[n].rotation_mode != "XYZ" or len(T[n].constraints):
            raise RuntimeError("Incompatible FK control: " + n)
    if not target.scale.x or abs(target.scale.x-target.scale.y)>1e-6 or abs(target.scale.x-target.scale.z)>1e-6:
        raise RuntimeError("The Velvet rig must have uniform scale.")

    # Backup independente, sem vínculo à cena.
    backup = target.copy()
    backup.data = target.data.copy()
    backup.name = target.name + ".BACKUP_pre_retarget"
    backup.data.name = backup.name
    backup.use_fake_user = True
    if original:
        original.use_fake_user = True
        original.copy().use_fake_user = True
    source_action.use_fake_user = True
    hidden = []
    try:
        for o in target.children_recursive:
            if o.type == "MESH" and o.name in vl.objects:
                hidden.append((o, o.hide_get()))
                o.hide_set(True)
        target.animation_data_create().action = None
        for n in set(controls.values()) | {"Body","Place"}:
            p = T[n]
            p.rotation_mode = "XYZ"
            p.rotation_euler = (0,0,0)
            p.location = (0,0,0)
        for n in ("Hand.L","Hand.R","Foot.L","Foot.R"):
            T[n]["fk"] = 1.0
        T["Body"]["plant"] = 0.0
        vl.update()

        def depth(n):
            p, d = T[n], 0
            while p.parent:
                p, d = p.parent, d+1
            return d
        order = sorted(mapping, key=lambda g: depth(controls[g]))
        rt = {g: rotation(Td[g].matrix_local) for g in mapping}
        hips_rest = rotation(Td["Hips"].matrix_local)
        rs = {n: rotation(Sd[n].matrix_local) for n in required_src}
        # Converte as rotações do espaço do Sims para o espaço do Velvet.
        transform = target.matrix_world.inverted() @ source.matrix_world
        base_rot = rotation(transform)
        def flat(v):
            v = v.copy()
            v.z = 0
            if v.length < 1e-6:
                raise RuntimeError("Could not identify the rigs' forward direction.")
            return v.normalized()
        sf = flat(transform @ Sd["b__L_Toe__"].head_local -
                  transform @ Sd["b__L_Foot__"].head_local)
        tf = flat(Td["ball_l"].head_local - Td["foot_l"].head_local)
        yaw = Quaternion((0,0,1), math.atan2(sf.cross(tf).z, sf.dot(tf)))
        ss = flat(transform @ Sd["b__L_Thigh__"].head_local -
                  transform @ Sd["b__R_Thigh__"].head_local)
        ts = flat(Td["thigh_l"].head_local - Td["thigh_r"].head_local)
        if (yaw @ ss).dot(ts) < .5:
            raise RuntimeError("Rig sides do not match after forward alignment.")
        align = yaw @ base_rot
        def leg(bones, a, b, c, mat):
            x,y,z = (mat @ bones[n].head_local for n in (a,b,c))
            return (y-x).length + (z-y).length
        from mathutils import Matrix
        identity = Matrix.Identity(4)
        k = leg(Td,"thigh_l","calf_l","foot_l",identity) / leg(
            Sd,"b__L_Thigh__","b__L_Calf__","b__L_Foot__",transform)
        cs0 = (transform @ Sd["b__L_Thigh__"].head_local +
               transform @ Sd["b__R_Thigh__"].head_local) / 2
        ct0 = (Td["thigh_l"].head_local + Td["thigh_r"].head_local) / 2
        # Os pesos do caso feminino são os medidos na especificação.
        if target.name.startswith("Velvet_M"):
            sn = ["b__Spine0__","b__Spine1__","b__Spine2__"]
            z0 = (transform @ Sd[sn[0]].head_local).z
            z1 = (transform @ Sd["b__Neck__"].head_local).z
            if abs(z1-z0)<1e-6:
                raise RuntimeError("Invalid spine vertical axis.")
            us = [(((transform @ Sd[n].head_local).z +
                    (transform @ Sd[nextn].head_local).z)/2-z0)/(z1-z0)
                  for n,nextn in zip(sn, sn[1:]+["b__Neck__"])]
            tz0, tz1 = Td["spine_01"].head_local.z, Td["neck_01"].head_local.z
            for i in range(5):
                g = f"spine_0{i+1}"
                nxt = f"spine_0{i+2}" if i<4 else "neck_01"
                u = ((Td[g].head_local.z+Td[nxt].head_local.z)/2-tz0)/(tz1-tz0)
                if u<=us[0]: mapping[g] = ("b",sn[0])
                elif u>=us[-1]: mapping[g] = ("b",sn[-1])
                else:
                    j = 0 if u<=us[1] else 1
                    mapping[g] = ("s",sn[j],sn[j+1],(u-us[j])/(us[j+1]-us[j]))

        # Ajustes adicionais de repouso para o masculino, conforme a especificação.
        extra_q = {}
        if target.name.startswith("Velvet_M"):
            def source_rest(n):
                return cs0 + yaw @ ((transform @ Sd[n].head_local)-cs0)
            def aim_q(a,b):
                if a.length_squared < 1e-8 or b.length_squared < 1e-8:
                    raise RuntimeError("Degenerate rest-pose direction.")
                return a.normalized().rotation_difference(b.normalized())
            for side, suffix in (("L","l"),("R","r")):
                tg = (sum((Td[f"{n}_01_{suffix}"].head_local for n in ("index","middle","ring","pinky")), Vector())/4
                      - Td[f"hand_{suffix}"].head_local)
                sg = (sum((source_rest(f"b__{side}_{n}0__") for n in ("Index","Mid","Ring","Pinky")), Vector())/4
                      - source_rest(f"b__{side}_Hand__"))
                extra_q[f"hand_{suffix}"] = aim_q(tg,sg)
                for dst, src in (("thumb","Thumb"),("index","Index"),("middle","Mid"),("ring","Ring"),("pinky","Pinky")):
                    last_q = None
                    for i in range(3):
                        g = f"{dst}_0{i+1}_{suffix}"
                        if i < 2:
                            tg = Td[f"{dst}_0{i+2}_{suffix}"].head_local - Td[g].head_local
                            sg = source_rest(f"b__{side}_{src}{i+1}__") - source_rest(f"b__{side}_{src}{i}__")
                            last_q = aim_q(tg,sg)
                        extra_q[g] = last_q
            neck_q = aim_q(Td["head"].head_local-Td["neck_01"].head_local,
                           source_rest("b__Head__")-source_rest("b__Neck__"))
            extra_q["neck_01"] = extra_q["neck_02"] = neck_q

        def targets():
            ev = source.evaluated_get(bpy.context.evaluated_depsgraph_get())
            sb = ev.pose.bones
            dq = {n: align @ rotation(sb[n].matrix) @ rs[n].inverted() @ align.inverted()
                  for n in required_src}
            pos = {n: cs0 + yaw @ ((transform @ sb[n].head)-cs0) for n in required_src}
            rd = {}
            for g, spec in mapping.items():
                if spec[0] == "b":
                    d = dq[spec[1]]
                else:
                    a,b = dq[spec[1]].copy(), dq[spec[2]].copy()
                    if a.dot(b)<0: b.negate()
                    d = a.slerp(b, spec[3])
                r = d @ extra_q[g] @ rt[g] if g in extra_q else d @ rt[g]
                if g in aim:
                    child, a, b = aim[g]
                    v0 = (Td[child].head_local - Td[g].head_local).normalized()
                    v1 = (pos[b] - pos[a]).normalized()
                    if v1.length_squared > 0:
                        r = (d @ v0).rotation_difference(v1) @ r
                rd[g] = r.normalized()
            cs = (pos["b__L_Thigh__"]+pos["b__R_Thigh__"])/2
            ct = ct0 + k*(cs-cs0)
            checks = {}
            for g in ["head","hand_l","hand_r","foot_l","foot_r"] + [
                    n for n in mapping if n.startswith(("thumb_","index_","middle_","ring_","pinky_"))]:
                spec = mapping[g]
                checks[g] = ct + k*(pos[spec[1]]-cs)
            return rd, ct, checks

        def solve(rd, ct):
            for it in range(60):
                vl.update()
                errors = {g:angle(rd[g], rotation(T[g].matrix)) for g in mapping}
                cur = (T["thigh_l"].head+T["thigh_r"].head)/2
                if max(errors.values())<.03 and (ct-cur).length<.01:
                    return
                body = T["Body"]
                par = body.parent
                restrel = par.bone.matrix_local.inverted() @ body.bone.matrix_local
                body.location += (par.matrix @ restrel).to_3x3().inverted() @ (ct-cur)
                for g in order:
                    p = T[controls[g]]
                    par = p.parent
                    restrel = par.bone.matrix_local.inverted() @ p.bone.matrix_local
                    mx = rotation(par.matrix @ restrel)
                    desired = (rd[g] @ rt[g].inverted()) @ hips_rest if g=="pelvis" else rd[g]
                    p.rotation_euler = (mx.inverted() @ desired).to_euler("XYZ", p.rotation_euler)
            vl.update()
            errors = {g:angle(rd[g],rotation(T[g].matrix)) for g in mapping}
            cur = (T["thigh_l"].head+T["thigh_r"].head)/2
            if max(errors.values())>=.1 or (ct-cur).length>=.05:
                worst = max(errors, key=errors.get)
                raise RuntimeError(f"Solver did not converge: {worst} {errors[worst]:.3f}°, hip {(ct-cur).length:.4f} units.")

        bake, goals = {}, {}
        for frame in range(start,end+1):
            sc.frame_set(frame)
            rd, ct, checks = targets()
            solve(rd,ct)
            bake[frame] = {n: tuple(T[n].rotation_euler) for n in controls.values()}
            bake[frame]["Body.location"] = tuple(T["Body"].location)
            goals[frame] = (rd, ct.copy(), checks)
            if (frame-start)%30==0:
                print(f"Retarget: frame {frame}/{end}", flush=True)

        act = bpy.data.actions.new(action_name)
        act.use_fake_user = True
        slot = act.slots.new(id_type="OBJECT", name=target.name)
        strip = act.layers.new("Retarget").strips.new(type="KEYFRAME")
        cb = strip.channelbag(slot, ensure=True)
        frames = list(range(start,end+1))
        def put(path, idx, values, group, interp="LINEAR", xs=None):
            fc = cb.fcurves.new(path, index=idx, group_name=group)
            xs = xs or frames
            fc.keyframe_points.add(len(values))
            fc.keyframe_points.foreach_set("co", [float(v) for f,x in zip(xs,values) for v in (f,x)])
            for kp in fc.keyframe_points: kp.interpolation = interp
            fc.update()
        for n in controls.values():
            for i in range(3):
                vals = [bake[f][n][i] for f in frames]
                for j in range(1,len(vals)):
                    vals[j] += round((vals[j-1]-vals[j])/(2*math.pi))*2*math.pi
                put(f'pose.bones["{n}"].rotation_euler',i,vals,n)
        for i in range(3):
            put('pose.bones["Body"].location',i,[bake[f]["Body.location"][i] for f in frames],"Body")
        for n,prop,val in [(n,"fk",1.) for n in ("Hand.L","Hand.R","Foot.L","Foot.R")] + [("Body","plant",0.)]:
            put(f'pose.bones["{n}"]["{prop}"]',0,[val,val],n,"CONSTANT",[start,end])
        act.use_frame_range = True
        act.frame_start, act.frame_end = start,end
        target.animation_data.action = act
        target.animation_data.action_slot = slot
        max_ang, max_pos = 0., 0.
        distances = []
        for frame in frames:
            sc.frame_set(frame)
            rd, ct, checks = goals[frame]
            max_ang = max(max_ang, max(angle(rd[g],rotation(T[g].matrix)) for g in mapping))
            cur = (T["thigh_l"].head+T["thigh_r"].head)/2
            max_pos = max(max_pos,(ct-cur).length * abs(target.scale.x))
            distances.extend((T[g].head-p).length * abs(target.scale.x) * 100 for g,p in checks.items())
        if max_ang >= .1 or max_pos >= .0005:
            raise RuntimeError(f"Verification failed: {max_ang:.4f}°, {max_pos*100:.4f} cm. FBX was not exported.")
        if source.animation_data.action is not source_action or source_signature != signature(source_action):
            raise RuntimeError("The source Action changed.")
        print(f"Verification: {max_ang:.4f} degrees, {max_pos*100:.4f} cm; K={k:.5f}; "
              f"mean point deviation={sum(distances)/len(distances):.2f} cm", flush=True)
        sc.frame_set(start)
        return act
    finally:
        for o, value in hidden:
            o.hide_set(value)
        vl.objects.active = active
        if not target.animation_data or not target.animation_data.action:
            sc.frame_set(saved_frame)
