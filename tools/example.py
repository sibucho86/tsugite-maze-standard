"""How to drive the CAD (SolidCraft 0.21) from Python with check/sc.py: a worked example.

  python tools/example.py      (writes into my_modules/_example/)

It reads the port blank twice (two ports facing away from each other), adds a plate between them, joins
them into one base, puts a rotor and a cap on each port, turns one rotor, asks for interferences, compares
a port with the blank, writes a STEP and an STL and takes a picture."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PKG, "check"))
import sc      # noqa: E402

STD = os.path.join(PKG, "models")
OUT = os.path.join(PKG, "my_modules", "_example")


def pose_matrix(x, y, heading_deg):
    """row-major 3x4 matrix that puts a model given in the port frame at the pose (x, y, heading)."""
    c, s = math.cos(math.radians(heading_deg)), math.sin(math.radians(heading_deg))
    return [c, -s, 0, x, s, c, 0, y, 0, 0, 1, 0]


def main():
    os.makedirs(OUT, exist_ok=True)
    L = 60.0
    ports = [(0.0, 0.0, 180.0), (L, 0.0, 0.0)]            # (x, y, heading): port 1 faces -X, port 2 faces +X
    s = sc.Script()
    names = {}
    for i, p in enumerate(ports, 1):                       # a STEP's bodies keep their names; a second copy gets " (2)"
        for part, path in (("blank", "port/port_blank.step"), ("rotor", "standard_parts/rotor.step"), ("cap", "standard_parts/cap.step")):
            s.add("file.insert_step", path=os.path.join(STD, path), name=f"P{i}_{part}", matrix=pose_matrix(*p))
    blank1, blank2 = "PORT_BLANK", "PORT_BLANK (2)"
    rotor1, rotor2, cap1, cap2 = "ROTOR", "ROTOR (2)", "CAP", "CAP (2)"
    # the maker's own plate: 3 thick, reaching 0.5 into the back of each blank (the blank is 14 deep)
    s.box("BASE", 14.0 - 0.5, L - 14.0 + 0.5, -15.0, 15.0, 0.0, 3.0)
    s.combine("BASE", [blank1, blank2], "join")            # the blanks become part of BASE
    # a cylinder along X (axis through y = 0, z = 25) and a box cut from it, as a stand-in for a shaft
    s.cyl("SHAFT", "X", 3.0, 4.0, L - 4.0, c=(0.0, 25.0))
    s.box("SHAFT", 20.0, 40.0, -1.0, 1.0, 26.0, 30.0, op="cut", target="SHAFT")
    # a sketch on the YZ plane at x = 25, extruded 4 along +X: a triangle joined to the shaft
    sk = s.sketch("YZ", 25.0, loops=[sc.polygon([(-2.0, 25.0), (2.0, 25.0), (0.0, 31.0)])])
    s.extrude(sk, 4.0, "SHAFT", op="join", target="SHAFT")
    s.color(["BASE", cap1, cap2], "#26272b")
    s.color([rotor1, rotor2, "SHAFT"], "#eeeeea")
    # turn rotor 1 and the shaft 30 deg about the shaft axis (a line through (0, 0, 25) along X)
    s.turn([rotor1, "SHAFT"], (0.0, 0.0, 25.0), (1.0, 0.0, 0.0), 30.0)
    s.add("inspect.interference", bodies=["BASE", rotor1, rotor2, cap1, cap2, "SHAFT"])
    s.add("inspect.measure", bodies=["BASE"])
    s.export(os.path.join(OUT, "example.step"), ["BASE", rotor1, rotor2, cap1, cap2, "SHAFT"], fmt="step")
    s.export(os.path.join(OUT, "base.stl"), ["BASE"], fmt="stl")
    design = os.path.join(OUT, "example.solidcraft")
    ok, res, err = sc.run(s.write(os.path.join(OUT, "example.json")), save=design, json_out=os.path.join(OUT, "out.json"))
    if not ok:
        print("failed:", err[-1500:])
        return 1
    inter = res[-4]                                         # results come back in the order of the commands
    print("interferences:", [(i["a"], i["b"], round(i["volume_mm3"], 3)) for i in inter.get("interferences", [])],
          "unchecked:", inter.get("unchecked", []))
    m = res[-3]["bodies"][0]
    print("BASE volume %.0f mm3, bbox %s .. %s" % (m["volume_mm3"], [round(v, 2) for v in m["bbox"]["min"]], [round(v, 2) for v in m["bbox"]["max"]]))
    # a second run on the saved design: compare port 2 of BASE with the blank, inside the port's envelope
    t = sc.Script()
    t.box("ENV", L - 13.9, L + 9.0, -14.9, 14.9, -1.0, 60.0)
    t.box("REF", L - 13.9, L + 9.0, -14.9, 14.9, -1.0, 60.0)
    t.add("file.insert_step", path=os.path.join(STD, "port", "port_blank.step"), name="CHK", matrix=pose_matrix(*ports[1]))
    t.combine("ENV", ["BASE"], "intersect", keep=True)      # ENV = BASE inside the envelope (BASE is kept)
    t.combine("REF", ["PORT_BLANK"], "intersect")           # REF = the blank inside the same envelope
    t.add("inspect.compare", a="REF", b="ENV", tolerance=0.03)
    ok, res, err = sc.run(t.write(os.path.join(OUT, "compare.json")), design_in=design, json_out=os.path.join(OUT, "out2.json"))
    if not ok:
        print("failed:", err[-1500:])
        return 1
    c = res[-1]
    print("port 2 compared with the blank:", c.get("verdict"), "| regions:", len(c.get("regions", [])))
    ok, err = sc.snapshot(design, os.path.join(OUT, "example.png"), camera=dict(target=[30, 0, 15], yaw=0.8, pitch=0.5, distance=220, fov=0.5))
    print("picture:", "ok" if ok else err[-300:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
