"""Conformance check of the reference modules against the standard (step 5).

  python cad/check_standard.py [straight start hobson bevel planetary worm]  -> out/standard_checks.txt

For each port of a module:
  1. the port is the standard blank, unchanged: the module's base, cut to the port's envelope, is compared
     with the blank cut the same way (SolidCraft inspect.compare: surfaces, no boolean of the two);
  2. the spaces the standard keeps free hold nothing but the standard parts:
       TOP    above the pad, where the rotor and the cap sit and come in from above (the module's shaft end
              enters it along the axis, inside a 9.2 mm circle);
       KEY    beside the pad on each side of the joint, between the port plane and the front wall's face: the
              way a lock key slides in from the side, and room for the finger that pushes it (the base is
              checked against it too: it lies outside the port's envelope);
       FRONT  beyond the port plane: the neighbour's (only the tongue, the claws and the lock keys go there).
The turn without interference is build_modules.py's check; its verdict is read from out/mod_checks.txt.
Coordinates of the envelope and the keep-out solids are in the port frame (portlib.py) and are also written
to the standard's data file by make_standard_package.py."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from port_params import *      # noqa: E402,F403
import modules as md           # noqa: E402
import portlib as pl           # noqa: E402
import sc                      # noqa: E402

OUT = os.path.join(ROOT, "out")
SCRIPTS = os.path.join(HERE, "scripts")
KINDS = {"straight": md.straight, "start": md.start, "hobson": md.hobson, "bevel": md.bevel, "planetary": md.planetary,
         "worm": md.worm}
NAMES = dict(straight="直線", start="始端（ハンドル）", hobson="ホブソン継手", bevel="曲がり歯傘歯車", planetary="遊星減速", worm="ウォーム減速")

# ---- the standard's spaces, port frame (X out of the module, Z = 0 on the shaft axis, table at Z = -H)
ZPAD = -H + BASE_T
TOP_Z = 35.0                                              # 60 above the table: hands and the cap come from above
# the envelope stops 0.1 inside the pad's sides and back: its faces cut through solid, never lie on a face of the base
ENVELOPE = dict(x=(-PORT_DEPTH + 0.1, TONGUE_LEN + 2.0), y=(-PORT_HALF_W + 0.1, PORT_HALF_W - 0.1), z=(-H - 1.0, TOP_Z))
KEEP_TOP = dict(x=(CAP_X[0] - 0.5, CLAW_ROOT_X + CLAW_H), y=(-CAP_R - 0.5, CAP_R + 0.5), z=(ZPAD + 0.05, TOP_Z))
# the lock key's way: from where KEEP_TOP ends out to 17 beyond the pad's side (the key is 14.1 long and slides
# 12.3; the rest is for a fingertip).  Where the key sits when it is home is inside KEEP_TOP.
KEEP_KEY = dict(x=(-(LK_X + 0.15), 0.0), y=(CAP_R + 0.5, PORT_HALF_W + 17.0), z=(ZPAD + 0.05, TOP_Z))
KEEP_FRONT = dict(x=(0.05, 40.0), y=(-80.0, 80.0), z=(-H + 0.05, TOP_Z))
TONGUE_WAY = dict(x=(-0.5, TONGUE_LEN + 0.6), y=(-TS_Y - TONGUE_HALF_W - BARB - 0.3, -TS_Y + TONGUE_HALF_W + BARB + 0.3),
                  z=(-H - 0.5, -H + TONGUE_T + 0.2))
SHAFT_WAY = dict(r=SHAFT_MAX_D / 2 + 0.1, x=(-PORT_DEPTH - 0.5, md.TIP_X + 0.1))


def box(s, name, b, op="new", target=None):
    s.box(name, b["x"][0], b["x"][1], b["y"][0], b["y"][1], b["z"][0], b["z"][1], op=op, target=target)


def port_tools(s, tag, pose):
    """the envelope, the blank cut to it, and the keep-out solids of one port, placed at its pose."""
    env, ref, blank = f"{tag}_ENV", f"{tag}_REF", f"{tag}_BLANK"
    top, front = f"{tag}_KEEP_TOP", f"{tag}_KEEP_FRONT"
    pins = [f"{tag}_KEEP_KEY_L", f"{tag}_KEEP_KEY_R"]
    box(s, env, ENVELOPE)
    box(s, ref, ENVELOPE)
    pl.port_block(s, blank)
    box(s, top, KEEP_TOP)
    s.cyl(top, "X", SHAFT_WAY["r"], SHAFT_WAY["x"][0], SHAFT_WAY["x"][1], op="cut", target=top)
    for name, sg in zip(pins, (-1, 1)):
        y0, y1 = sorted((sg * KEEP_KEY["y"][0], sg * KEEP_KEY["y"][1]))
        s.box(name, KEEP_KEY["x"][0], KEEP_KEY["x"][1], y0, y1, KEEP_KEY["z"][0], KEEP_KEY["z"][1])
    box(s, front, KEEP_FRONT)
    box(s, front, TONGUE_WAY, op="cut", target=front)
    pl.place(s, [env, ref, blank, top, front] + pins, pose)
    s.combine(ref, [blank], "intersect")
    return dict(env=env, ref=ref, top=top, pins=pins, front=front)


def check(kind, log, tamper=False):
    s = sc.Script()
    mod = KINDS[kind](s, kind[:2].upper())
    base = [b for b in mod["bodies"] if b.endswith("_BASE")][0]
    if tamper:                 # self-test: a lump on the first port's pad, and a part in the way of a lock key
        lump, extra = "XX_LUMP", "XX_EXTRA"
        s.box(lump, -5.0, -2.0, 2.0, 5.0, ZPAD - 0.5, ZPAD + 2.0)
        s.box(extra, -4.0, -1.0, 16.0, 20.0, ZPAD + 1.0, ZPAD + 6.0)
        pl.place(s, [lump, extra], mod["ports"][0])
        s.combine(base, [lump], "join")
        mod = dict(mod, bodies=mod["bodies"] + [extra])
    meshes = set(mod.get("meshes", []))
    solid = [b for b in mod["bodies"] if b not in meshes]
    rotors = [b for b in solid if b.endswith("_ROTOR")]
    caps = [b for b in solid if b.endswith("_CAP")]
    tools = [port_tools(s, f"K{i}", pose) for i, pose in enumerate(mod["ports"])]
    for t in tools:
        s.combine(t["env"], [base], "intersect", keep=True)
    n0 = len(s.cmds)
    for t in tools:
        s.add("inspect.compare", a=t["ref"], b=t["env"], tolerance=0.03)
    keep_a = [k for t in tools for k in [t["top"]] + t["pins"]]
    s.add("inspect.interference", bodies=[b for b in solid if b != base] + keep_a)
    s.add("inspect.interference", bodies=[b for b in solid if b not in rotors] + [t["front"] for t in tools])
    s.add("inspect.interference", bodies=[base] + [k for t in tools for k in t["pins"]])       # the base and the keys' ways
    s.add("inspect.measure", bodies=[base])
    ok, res, err = sc.run(s.write(os.path.join(SCRIPTS, f"std_{kind}.json")), json_out=os.path.join(SCRIPTS, "_std_out.json"))
    if not ok:
        log("%s：作図に失敗\n%s" % (kind, err[-1500:]))
        return False
    good = True
    log("%s（%s）：ポート %d" % (NAMES[kind], kind, len(mod["ports"])))
    for i, t in enumerate(tools):
        c = res[n0 + i]
        regions = c.get("regions", [])
        dev = max(c.get("deviation", {}).get("a_to_b", {}).get("max_mm", 0.0), c.get("deviation", {}).get("b_to_a", {}).get("max_mm", 0.0))
        same = bool(c.get("identical")) or (not regions and dev <= 0.03)
        good &= same
        log("   ポート %d の形：%s（面のずれ 最大 %.3f mm、食い違う所 %d か所%s）" % (
            i + 1, "原形どおり" if same else "原形と違う", dev, len(regions),
            "" if not regions else "：" + "、".join("%s %.2f mm3" % ("余分" if r["side"] == "only_in_b" else "不足", r.get("volume_mm3", 0.0)) for r in regions[:4])))
    keeps = set(keep_a) | {t["front"] for t in tools}
    allowed = set()
    for i, t in enumerate(tools):                                  # each port's own rotor and cap live in its TOP space
        for b in rotors + caps:
            allowed.add(frozenset((b, t["top"])))
    hits, und = [], []
    for r in (res[n0 + len(tools)], res[n0 + len(tools) + 1], res[n0 + len(tools) + 2]):
        for it in r.get("interferences", []):
            a, b = it["a"], it["b"]
            if (a in keeps) == (b in keeps) or frozenset((a, b)) in allowed:
                continue
            hits.append((a, b, float(it.get("volume_mm3", 0.0))))
        for u in r.get("unchecked", []):
            if u.get("b") and ((u["a"] in keeps) != (u["b"] in keeps)):
                und.append((u["a"], u["b"]))
    good &= not hits and not und
    log("   空けておく場所：%s%s" % ("入っているものなし" if not hits else "入っている：" + "、".join("%s×%s %.2f mm3" % h for h in hits),
                           "" if not und else "　【判定できず：%s】" % "、".join("%s×%s" % u for u in und)))
    m = res[-1]
    bb = m.get("bbox") or (m.get("bodies", [{}])[0].get("bbox") if m.get("bodies") else None)
    if bb:
        log("   台の大きさ（ほぞを含む）：%.1f × %.1f mm、高さ %.1f mm" % (bb["max"][0] - bb["min"][0], bb["max"][1] - bb["min"][1], bb["max"][2] - bb["min"][2]))
    turn = "（記録なし）"
    p = os.path.join(OUT, "mod_checks.txt")
    if os.path.exists(p):
        lines = open(p, encoding="utf-8").read().splitlines()
        for j, ln in enumerate(lines):
            if ln.startswith(kind + "："):
                turn = "、".join(x.strip() for x in lines[j:j + 2])
    log("   回して干渉しないこと：" + turn)
    log("   → %s" % ("適合" if good else "要確認"))
    return good


def main():
    if "--selftest" in sys.argv:           # the check must see a changed port and a part in a kept space
        ok = check("straight", print, tamper=True)
        print("自己テスト：%s" % ("見つけた（正しい）" if not ok else "見逃した（チェックに問題あり）"))
        return 0 if not ok else 1
    kinds = [k for k in sys.argv[1:] if k in KINDS] or list(KINDS)
    path = os.path.join(OUT, "standard_checks.txt")
    blocks = {}
    if os.path.exists(path):
        cur = None
        for ln in open(path, encoding="utf-8").read().splitlines():
            for k in KINDS:
                if ln.startswith(NAMES[k] + "（" + k + "）"):
                    cur = k
                    blocks[cur] = []
            if cur:
                blocks[cur].append(ln)
    for k in kinds:
        lines = []

        def log(x):
            lines.append(x)
            print(x, flush=True)
        check(k, log)
        blocks[k] = lines
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("規格への適合チェック（cad/check_standard.py）。ポートの形は原形との面の比較、空けておく場所は干渉判定。\n\n")
        f.write("\n".join(ln for k in KINDS if k in blocks for ln in blocks[k]) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
