"""Small helper to write SolidCraft command scripts (JSON) and run them with solidcraft-cli.

Conventions: one named body per part.  Sketches on plane "YZ" use (Y, Z) as sketch (x, y) and extrude
along +X; on plane "XY" they use (X, Y) and extrude along +Z; on plane "XZ" they use (X, -Z) and extrude
along +Y.  Tools should overlap their target by 0.5 mm (coincident faces make booleans slow or fail).

All coordinates are world coordinates (the module frame), also for bodies read from a STEP file with a
matrix.  SolidCraft keeps such a body in a component of its own and its solid.move works in that component's
frame: move() and turn() therefore lift the bodies into the design's root first (see to_root)."""
import json
import math
import os
import shutil
import subprocess

# where solidcraft-cli is: the environment variable SOLIDCRAFT_CLI, or the PATH
CLI = os.environ.get("SOLIDCRAFT_CLI") or shutil.which("solidcraft-cli") or r"C:\cad\SolidCraft-0.21.0\solidcraft-cli.exe"


def r5(v):
    return round(float(v), 5)


def R(p):
    return [r5(p[0]), r5(p[1])]


class Script:
    def __init__(self):
        self.cmds = []
        self.nsk = 0
        self.rooted = set()       # bodies this script has already lifted into the root (see to_root)

    def add(self, command, **params):
        if command == "file.insert_step":
            self.rooted.clear()   # a STEP can bring a body under a name that was used before
        self.cmds.append({"command": command, "params": params})

    def to_root(self, bodies):
        """lift bodies into the design's root component, where they are (their place in the world is kept).
        A STEP read with a matrix sits in a component placed by that matrix, and solid.move then works in the
        component's own frame: a turn about the module's +X turns such a body about its own +X, through its
        own origin.  In the root, the component's frame is the world's.  Harmless for bodies already there."""
        todo = [b for b in bodies if b not in self.rooted]
        if todo:
            self.add("component.move_bodies", bodies=todo, component=0)
            self.rooted.update(todo)

    def _op(self, p, name, op, target):
        if op == "new":
            p["body_name"] = name
        else:
            p["operation"] = op
            p["targets"] = [target]

    def box(self, name, x0, x1, y0, y1, z0, z1, op="new", target=None):
        p = dict(length=r5(x1 - x0), width=r5(y1 - y0), height=r5(z1 - z0), corner=[r5(x0), r5(y0), r5(z0)])
        self._op(p, name, op, target)
        self.add("solid.box", **p)

    def cyl(self, name, axis, r, a0, a1, c=(0.0, 0.0), op="new", target=None):
        """cylinder along axis X/Y/Z from a0 to a1; c = the other two coordinates of its axis."""
        base = {"X": [a0, c[0], c[1]], "Y": [c[0], a0, c[1]], "Z": [c[0], c[1], a0]}[axis]
        p = dict(radius=r5(r), height=r5(a1 - a0), base=[r5(v) for v in base], axis=axis)
        self._op(p, name, op, target)
        self.add("solid.cylinder", **p)

    def sketch(self, plane, offset, loops=(), circles=()):
        """loops: closed chains of ('L', p0, p1) or ('A', p0, p1, through); circles: (centre, r)."""
        self.nsk += 1
        nm = f"SK{self.nsk}"
        self.add("sketch.create", plane=plane, offset=str(round(offset, 4)), name=nm)
        for loop in loops:
            for seg in loop:
                if seg[0] == "L":
                    self.add("sketch.line", points=[R(seg[1]), R(seg[2])])
                else:
                    self.add("sketch.arc.three_point", start=R(seg[1]), end=R(seg[2]), through=R(seg[3]))
        for (c, r) in circles:
            self.add("sketch.circle.center", center=R(c), radius=r5(r))
        self.add("sketch.finish")
        return nm

    def extrude(self, sk, dist, name, op="new", target=None):
        p = dict(distance=str(round(dist, 4)), sketch=sk)
        self._op(p, name, op, target)
        self.add("solid.extrude", **p)

    def move(self, bodies, axis=None, angle=0.0, translate=(0, 0, 0)):
        """rotate about an axis through the world origin, then translate (world coordinates, for every body:
        the bodies are lifted into the root first, which adds one command the first time a body is moved)."""
        p = dict(bodies=list(bodies))
        if axis is not None and abs(angle) > 1e-9:
            p["axis"] = list(axis)
            p["angle"] = f"{angle:.6f} deg"
        if any(abs(t) > 1e-9 for t in translate):
            p["translate"] = [round(t, 6) for t in translate]
        if len(p) > 1:
            self.to_root(p["bodies"])
            self.add("solid.move", **p)

    def combine(self, target, tools, op="join", keep=False):
        self.add("solid.combine", target=target, tools=list(tools), operation=op, keep_tools=keep)

    def chamfer(self, body, pts, d):
        self.add("solid.chamfer", body=body, distance=str(d), edges=[[round(v, 4) for v in q] for q in pts])

    def turn(self, bodies, point, direction, angle):
        """rotate bodies by angle (deg) about the line through point along direction (world coordinates;
        right-handed about direction)."""
        if abs(angle) < 1e-9:
            return
        a = math.radians(angle)
        d = [v / math.sqrt(sum(c * c for c in direction)) for v in direction]
        c, s = math.cos(a), math.sin(a)
        dot = sum(d[i] * point[i] for i in range(3))
        cr = [d[1] * point[2] - d[2] * point[1], d[2] * point[0] - d[0] * point[2], d[0] * point[1] - d[1] * point[0]]
        rp = [point[i] * c + cr[i] * s + d[i] * dot * (1 - c) for i in range(3)]      # Rodrigues: R * point
        self.move(bodies, axis=d, angle=angle, translate=[point[i] - rp[i] for i in range(3)])

    def export(self, path, bodies, fmt="stl"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.add("file.export", path=path, format=fmt, bodies=list(bodies))

    def color(self, bodies, rgb, opacity=1.0):
        self.add("appearance.assign", bodies=list(bodies), color=rgb, opacity=opacity)

    def write(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"commands": self.cmds}, f)
        return path


def polygon(pts):
    """closed loop of straight segments through pts."""
    return [("L", pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts))]


def run(script, design_in=None, save=None, out=(), json_out=None, timeout=900):
    """solidcraft-cli run.  Returns (ok, parsed results or None, stderr text)."""
    cmd = [CLI, "run", script]
    if design_in:
        cmd += ["--in", design_in]
    if save:
        cmd += ["--save", save]
    for o in out:
        cmd += ["--out", o]
    if json_out:
        cmd += ["--results", "--json-out", json_out]
    pr = subprocess.run(cmd, capture_output=True, timeout=timeout)
    res = None
    if json_out and os.path.exists(json_out):
        with open(json_out, encoding="utf-8") as f:
            res = json.load(f)
    return pr.returncode == 0, res, pr.stderr.decode("utf-8", "replace") + pr.stdout.decode("utf-8", "replace")[-2000:]


def snapshot(design, png, view=None, camera=None, width=1600, height=1200, extra=()):
    cmd = [CLI, "snapshot", "--in", design, "--out", png, "--width", str(width), "--height", str(height),
           "--no-grid", "--no-axes"]
    if camera:
        cmd += ["--camera", json.dumps(camera)]
    else:
        cmd += ["--view", view or "iso"]
    cmd += list(extra)
    pr = subprocess.run(cmd, capture_output=True, timeout=300)
    return pr.returncode == 0, pr.stderr.decode("utf-8", "replace")
