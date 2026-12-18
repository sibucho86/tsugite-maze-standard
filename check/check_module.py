"""Conformance check of a module, with nothing but this package and SolidCraft.

  python check/check_module.py <folder>      the folder holds module.step and module.json

The STEP holds the assembled module in the module frame (table at Z = 0).  Body names: the base is BASE (or
ends with _BASE); rotors have ROTOR in their names, caps have CAP; the rest are the maker's own.

Check 1  each port of the base is the port blank, unchanged: the base, cut to the port's envelope, is
         compared with models/port/port_blank.step cut the same way (surfaces within 0.03 mm).
Check 2  the kept spaces (models/port/keepout.step, placed at each port) hold nothing but what may be there:
           KEEP_TOP                against every body except the base (a port's own rotor and cap belong in it);
           KEEP_KEY_L, KEEP_KEY_R  against every body, the base too (the ways the lock keys slide in);
           KEEP_FRONT              against every body except the rotors (the base too).
Also     the interferences of the model as it stands.  A standard cap overlaps its base by 0.47 mm3 (the
         hooks' preload): that pair is not counted.
Check 3 (the turn) is the maker's own: pose the model at angles through one turn of the output and ask for
interferences at each."""
import json
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import sc      # noqa: E402

PORT = os.path.join(PKG, "models", "port")
ENVELOPE = dict(x=(-13.9, 9.0), y=(-14.9, 14.9), z=(-1.0, 60.0))      # port frame of the package (table at Z = 0)
CAP_PRELOAD_MM3 = 0.6
TOLERANCE = 0.03


def pose_matrix(x, y, heading_deg):
    c, s = math.cos(math.radians(heading_deg)), math.sin(math.radians(heading_deg))
    return [c, -s, 0, x, s, c, 0, y, 0, 0, 1, 0]


def nth(name, k):
    """the name SolidCraft gives the k-th copy (0-based) of a STEP body."""
    return name if k == 0 else "%s (%d)" % (name, k + 1)


def main():
    folder = os.path.abspath(sys.argv[1])
    tmp = tempfile.mkdtemp(prefix="check_module_")          # working files (a few MB); the module's folder is left alone
    decl = json.load(open(os.path.join(folder, "module.json"), encoding="utf-8"))
    ports = [(p["x"], p["y"], p["heading_deg"]) for p in decl["ports"]]
    design = os.path.join(tmp, "module.solidcraft")
    s = sc.Script()
    s.add("file.insert_step", path=os.path.join(folder, "module.step"), name="MOD")
    s.add("inspect.measure")
    ok, res, err = sc.run(s.write(os.path.join(tmp, "a.json")), save=design, json_out=os.path.join(tmp, "out.json"))
    if not ok:
        print("STEP を読めない\n" + err[-1500:])
        return 1
    info = {b["name"]: b for b in res[-1]["bodies"]}
    names = list(info)
    print("物体 %d：%s" % (len(names), "、".join(names)))
    bases = [n for n in names if n == "BASE" or n.endswith("_BASE")]
    if len(bases) != 1:
        print("台（BASE）が1つに決まらない：%s" % bases)
        return 1
    base = bases[0]
    rotors = [n for n in names if "ROTOR" in n]
    caps = [n for n in names if "CAP" in n]
    s = sc.Script()
    tools = []
    for i, pose in enumerate(ports):                       # all the copies first: a second copy is named "... (2)"
        m = pose_matrix(*pose)                             # only while the first one is still there
        s.add("file.insert_step", path=os.path.join(PORT, "port_blank.step"), name=f"K{i}_BLANK", matrix=m)
        s.add("file.insert_step", path=os.path.join(PORT, "keepout.step"), name=f"K{i}_KEEP", matrix=m)
    for i, pose in enumerate(ports):
        env, ref = f"K{i}_ENV", f"K{i}_REF"
        for n in (env, ref):
            s.box(n, ENVELOPE["x"][0], ENVELOPE["x"][1], ENVELOPE["y"][0], ENVELOPE["y"][1], ENVELOPE["z"][0], ENVELOPE["z"][1])
        s.move([env, ref], axis=(0, 0, 1), angle=pose[2], translate=(pose[0], pose[1], 0.0))
        s.combine(ref, [nth("PORT_BLANK", i)], "intersect")
        s.combine(env, [base], "intersect", keep=True)
        tools.append(dict(env=env, ref=ref, top=nth("KEEP_TOP", i), pins=[nth("KEEP_KEY_L", i), nth("KEEP_KEY_R", i)],
                          front=nth("KEEP_FRONT", i)))
    n0 = len(s.cmds)
    for t in tools:
        s.add("inspect.compare", a=t["ref"], b=t["env"], tolerance=TOLERANCE)
    keep_a = [k for t in tools for k in [t["top"]] + t["pins"]]
    s.add("inspect.interference", bodies=[b for b in names if b != base] + keep_a)
    s.add("inspect.interference", bodies=[b for b in names if b not in rotors] + [t["front"] for t in tools])
    s.add("inspect.interference", bodies=[base] + [k for t in tools for k in t["pins"]])       # the base and the keys' ways
    s.add("inspect.interference", bodies=names)
    ok, res, err = sc.run(s.write(os.path.join(tmp, "b.json")), design_in=design, json_out=os.path.join(tmp, "out.json"))
    if not ok:
        print("判定に失敗\n" + err[-1500:])
        return 1
    good = True
    for i, t in enumerate(tools):
        c = res[n0 + i]
        regions = c.get("regions", [])
        dev = max(c.get("deviation", {}).get("a_to_b", {}).get("max_mm", 0.0), c.get("deviation", {}).get("b_to_a", {}).get("max_mm", 0.0))
        same = bool(c.get("identical")) or (not regions and dev <= TOLERANCE)
        good &= same
        print("1. ポート %d の形：%s（面のずれ 最大 %.3f mm、食い違う所 %d か所%s）" % (
            i + 1, "原形どおり" if same else "原形と違う", dev, len(regions),
            "" if not regions else "：" + "、".join("%s %.2f mm3" % ("余分" if r["side"] == "only_in_b" else "不足", r.get("volume_mm3", 0.0)) for r in regions[:5])))
    keeps = set(keep_a) | {t["front"] for t in tools}
    allowed = {frozenset((b, t["top"])) for t in tools for b in rotors + caps}
    hits, und = [], []
    for r in (res[n0 + len(tools)], res[n0 + len(tools) + 1], res[n0 + len(tools) + 2]):
        for it in r.get("interferences", []):
            a, b = it["a"], it["b"]
            if (a in keeps) == (b in keeps) or frozenset((a, b)) in allowed:
                continue
            hits.append((a, b, float(it.get("volume_mm3", 0.0))))
        for u in r.get("unchecked", []):
            if u.get("b") and ((u["a"] in keeps) != (u["b"] in keeps)) and frozenset((u["a"], u["b"])) not in allowed:
                und.append((u["a"], u["b"]))
    good &= not hits and not und
    print("2. 空けておく場所：%s%s" % ("入っているものなし" if not hits else "入っている：" + "、".join("%s×%s %.2f mm3" % h for h in hits),
                                "" if not und else "　【判定できず：%s】" % "、".join("%s×%s" % u for u in und)))
    r = res[-1]
    own = {base} | set(caps)
    expected = {frozenset(p) for p in decl.get("expected_overlaps", [])}      # e.g. the stand-ins that wrap two meshing gears
    pairs = [(it["a"], it["b"], float(it.get("volume_mm3", 0.0))) for it in r.get("interferences", [])
             if not ({it["a"], it["b"]} <= own and base in (it["a"], it["b"]) and float(it.get("volume_mm3", 0.0)) <= CAP_PRELOAD_MM3)
             and frozenset((it["a"], it["b"])) not in expected]
    und = [(u.get("a"), u.get("b")) for u in r.get("unchecked", [])
           if u.get("b") and not ({u["a"], u["b"]} <= own and base in (u["a"], u["b"]))]
    good &= not pairs and not und
    if expected:
        print("   申告された「重なってよい組」：%s" % "、".join("×".join(sorted(p)) for p in expected))
    print("   組んだ状態の干渉：%s%s" % ("なし（キャップのかぎの締め代を除く）" if not pairs else "、".join("%s×%s %.3f mm3" % p for p in pairs),
                                 "" if not und else "　【判定できず：%s】" % "、".join("%s×%s" % u for u in und)))
    bb = info[base]["bbox"]
    print("   台の大きさ（ほぞを含む）：%.1f × %.1f mm、高さ %.1f mm" % (bb["max"][0] - bb["min"][0], bb["max"][1] - bb["min"][1], bb["max"][2] - bb["min"][2]))
    print("→ %s" % ("適合（1と2）。3（回して当たらないか）は、作った人が姿勢ごとに確かめる" if good else "要確認"))
    return 0 if good else 2


if __name__ == "__main__":
    sys.exit(main())
