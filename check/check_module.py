"""Conformance check of a module, with nothing but this package and SolidCraft.

  python check/check_module.py <folder>      the folder holds module.step and module.json

The STEP holds the assembled module in the module frame (table at Z = 0).  Body names: the base is BASE (or
ends with _BASE); rotors have ROTOR in their names, caps have CAP; the rest are the maker's own.

Check 1  each port of the base is the port blank, unchanged: the base, cut to the port's envelope, is
         compared with models/port/port_blank.step cut the same way (surfaces within 0.03 mm).
Check 2  the kept spaces (models/port/keepout.step, placed at each port) hold nothing but what may be there:
           KEEP_TOP                against every body except the base and that port's own rotor and cap
                                   (the rotor and the cap that sit where the standard ones sit at that port);
           KEEP_KEY_L, KEEP_KEY_R  against every body, the base too (the ways the lock keys slide in);
           KEEP_FRONT              against every body except the rotors (the base too).
         One pair per question, so that no pair that is allowed has to be computed.
Also     the interferences of the model as it stands.  A standard cap overlaps its base by 0.47 mm3 (the
         hooks' preload): that pair is not counted (and it is said when the CAD could not compute it).  The
         pairs of expected_overlaps are not counted either.
Check 3 (the turn) is the maker's own: pose the model at angles through one turn of the output and ask for
interferences at each.

Working files (a few MB) go into a folder made beside module.step (_check_tmp_...) and are removed at the
end; into the system's temporary folder if the module's folder cannot be written."""
import json
import math
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import sc      # noqa: E402

PORT = os.path.join(PKG, "models", "port")
ENVELOPE = dict(x=(-13.9, 9.0), y=(-14.9, 14.9), z=(-1.0, 60.0))      # port frame of the package (table at Z = 0)
OWN = dict(ROTOR=(-5.175, 0.0, 25.0), CAP=(-9.0, 0.0, 23.0))     # the middle of the box of a port's own rotor and cap
OWN_WITHIN = 2.0                                # ... to within this (the rotor's does not move as it turns)
TONGUE = 7.0                                    # how far a tongue reaches beyond the port plane
CAP_PRELOAD_MM3 = 0.6
KEEPER_PRELOAD_MM3 = 1.0                        # the keeper as printed against its wall: about 0.61 (use keeper_seated.step)
TOLERANCE = 0.03


def pose_matrix(x, y, heading_deg):
    c, s = math.cos(math.radians(heading_deg)), math.sin(math.radians(heading_deg))
    return [c, -s, 0, x, s, c, 0, y, 0, 0, 1, 0]


def nth(name, k):
    """the name SolidCraft gives the k-th copy (0-based) of a STEP body."""
    return name if k == 0 else "%s (%d)" % (name, k + 1)


def own_part(name, bbox, pose):
    """is this body the port's own rotor or cap?  By its name and by where the middle of its box is."""
    kind = "ROTOR" if "ROTOR" in name else "CAP" if "CAP" in name else None
    if kind is None:
        return False
    c, s = math.cos(math.radians(pose[2])), math.sin(math.radians(pose[2]))
    mid = [(bbox["min"][i] + bbox["max"][i]) / 2 for i in range(3)]
    dx, dy = mid[0] - pose[0], mid[1] - pose[1]
    local = (dx * c + dy * s, -dx * s + dy * c, mid[2])
    return math.sqrt(sum((local[i] - OWN[kind][i]) ** 2 for i in range(3))) <= OWN_WITHIN


def tile_without_tongues(bb, ports):
    """the base's box with the sides where a port stands brought back to the port plane (ports facing +-X or +-Y only)."""
    lo, hi = list(bb["min"][:2]), list(bb["max"][:2])
    for x, y, h in ports:
        k = int(round(h / 90.0)) % 4
        if abs(h / 90.0 - round(h / 90.0)) > 1e-6:
            return None
        axis, plane = (0, x) if k in (0, 2) else (1, y)
        if k in (0, 1):
            hi[axis] = min(hi[axis], plane) if hi[axis] <= plane + TONGUE + 0.5 else hi[axis]
        else:
            lo[axis] = max(lo[axis], plane) if lo[axis] >= plane - TONGUE - 0.5 else lo[axis]
    return hi[0] - lo[0], hi[1] - lo[1]


def work_folder(folder):
    try:
        return tempfile.mkdtemp(prefix="_check_tmp_", dir=folder)
    except OSError:
        return tempfile.mkdtemp(prefix="check_module_")


def check(folder, tmp):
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
    own = [[b for b in rotors + caps if own_part(b, info[b]["bbox"], pose)] for pose in ports]   # each port's own rotor and cap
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
    tests = []                                             # check 2, one pair per command
    for i, t in enumerate(tools):
        tests += [(t["top"], b) for b in names if b != base and b not in own[i]]
        tests += [(k, b) for k in t["pins"] for b in names]
        tests += [(t["front"], b) for b in names if b not in rotors]
    for zone, body in tests:
        s.add("inspect.interference", bodies=[zone, body])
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
    for i, o in enumerate(own):
        if sorted("ROTOR" in b for b in o) != [False, True]:      # one rotor and one cap at each port
            print("   ポート %d の回転体とキャップ：%s（標準の位置に、回転体1つとキャップ1つがあるはず。名前に ROTOR、CAP を含める）" % (i + 1, "、".join(o) or "見つからない"))
    hits, und = [], []
    for (zone, body), r in zip(tests, res[n0 + len(tools):n0 + len(tools) + len(tests)]):
        hits += [(zone, body, float(it.get("volume_mm3", 0.0))) for it in r.get("interferences", [])]
        und += [(zone, body) for u in r.get("unchecked", []) if u.get("b")]
    good &= not hits and not und
    print("2. 空けておく場所：%s%s" % ("入っているものなし" if not hits else "入っている：" + "、".join("%s×%s %.2f mm3" % h for h in hits),
                                "" if not und else "　【判定できず：%s】" % "、".join("%s×%s" % u for u in und)))
    r = res[-1]
    mine = {base} | set(caps)
    expected = {frozenset(p) for p in decl.get("expected_overlaps", [])}      # e.g. the stand-ins that wrap two meshing gears
    pairs = [(it["a"], it["b"], float(it.get("volume_mm3", 0.0))) for it in r.get("interferences", [])
             if not ({it["a"], it["b"]} <= mine and base in (it["a"], it["b"]) and float(it.get("volume_mm3", 0.0)) <= CAP_PRELOAD_MM3)
             and frozenset((it["a"], it["b"])) not in expected]
    und = [(u.get("a"), u.get("b")) for u in r.get("unchecked", [])
           if u.get("b") and not ({u["a"], u["b"]} <= mine and base in (u["a"], u["b"]))]
    cap_und = [(u.get("a"), u.get("b")) for u in r.get("unchecked", [])       # a cap against the base: not counted, but said
               if u.get("b") and {u["a"], u["b"]} <= mine and base in (u["a"], u["b"])]
    good &= not pairs and not und
    if expected:
        print("   申告された「重なってよい組」：%s" % "、".join("×".join(sorted(p)) for p in expected))
        unknown = sorted({n for p in expected for n in p if n not in names})
        if unknown:
            print("   【申告の見直し】expected_overlaps に、STEP にない名前がある：%s" % "、".join(unknown))
    print("   組んだ状態の干渉：%s%s" % ("なし（キャップのかぎの締め代を除く）" if not pairs else "、".join("%s×%s %.3f mm3" % p for p in pairs),
                                 "" if not und else "　【判定できず：%s】" % "、".join("%s×%s" % u for u in und)))
    if cap_und:
        print("   （キャップと台の組で、CAD が重なりを計算できなかったもの：%s。締め代の組なので、数えていない）" % "、".join("%s×%s" % u for u in cap_und))
    if any("KEEPER" in a + b and base in (a, b) and v <= KEEPER_PRELOAD_MM3 for a, b, v in pairs):
        print("   （軸押さえと台の小さな重なりは、刷る形の締め代。STEP には models/bearing/keeper_seated.step の形を入れる。AI用ルール 6.6）")
    bb = info[base]["bbox"]
    top = max(b["bbox"]["max"][2] for b in info.values())
    print("   台の箱（ほぞを含む）：%.1f × %.1f mm。STEP の姿勢でいちばん高い所：Z %.1f mm" % (bb["max"][0] - bb["min"][0], bb["max"][1] - bb["min"][1], top))
    tile, dt, dh = tile_without_tongues(bb, ports), decl.get("tile_mm"), decl.get("height_mm")
    if tile:
        off = bool(dt) and len(dt) == 2 and max(abs(tile[0] - dt[0]), abs(tile[1] - dt[1])) > 0.5
        print("   台の外形（ほぞを含めない）：%.1f × %.1f mm。申告の tile_mm は %s%s" % (tile[0], tile[1], dt, "　【申告の見直し】測った値と違う" if off else ""))
    if isinstance(dh, (int, float)):
        print("   申告の height_mm は %s（回したときのいちばん高い所）%s" % (dh, "　【申告の見直し】STEP の姿勢より低い" if dh < top - 0.5 else ""))
    print("→ %s" % ("適合（1と2）。3（回して当たらないか）は、作った人が姿勢ごとに確かめる" if good else "要確認"))
    return 0 if good else 2


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    folder = os.path.abspath(sys.argv[1])
    for name in ("module.step", "module.json"):
        if not os.path.exists(os.path.join(folder, name)):
            print("%s がない：%s" % (name, folder))
            return 1
    tmp = work_folder(folder)
    try:
        return check(folder, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
