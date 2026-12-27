"""Port of the connected-joint-maze standard: single source of truth for its dimensions (v1.0 draft; the
dimensions are those of v0.7, but for the bearing cap, which draft 7 reshaped.  The history below tells how they
came about).

Port frame (one per port of a module):
  origin P = where the shaft axis meets the port plane (the module's boundary),
  +X = out of the module along the shaft axis, +Z = up, table top at Z = -H.
  Seen from outside (looking along -X), left is -Y and right is +Y.
Both sides of a connection have the same shape: the neighbour is this module turned 180 deg about the
vertical through P.  Every fit is a loose one (no press fits); print error is taken by the clearances.
All lengths in mm.

v0.2 (2026-11-24): the rotor is one captive part with claws, journal and flange (from Codex's
independent design), instead of a claw disc pressed on the module's shaft (v0.1).
v0.3 (2026-11-24): the rear wall's slot clears a plain 6 mm square bar (so a module's shaft can be a bar
printed flat), and the claw tips are chamfered.
v0.4 (2026-11-24): the bulky cap became a slim clip over the front wall only, and the walls are narrower,
so the joint between the ports is what one looks at.
v0.5 (2026-11-25), after the first printed kit (08_試作1の不具合と修正計画.md):
  - the clip came off at once (0.4 of real catch, nothing to stop it along the axis): it became a bearing
    cap with long legs and 1.2 hooks in windows on the wall's sides, located along the axis by a key on
    the wall's top; the hooks' upper faces slope, so the legs stay sprung and pull the cap down;
  - square fits were tight or loose by print error: the hole is 6.6 with relieved corners and the shaft
    ends are chamfered, so no fit is tight even in the worst case;
  - joined bases rattled: two staples (kasugai) with tapered legs go down into holes on each side of the
    joint and pull the bases together; the tongue and socket stay for rough location.
v0.6 (2026-11-29): the staple got an ear to hold it by (it was renamed lock pin in the standard's text).
v0.7 (2026-12-06): the lock pin is gone.  It stood up like a thumbtack when one lay on the floor, and it went
in from above.  Now a flat lock key slides in from each side of the joint, over a ridge on top of the pads
(half of it on each base), and ends flush with the pads' side faces.  Shape D (a key held by a wedge) failed
in print; shape E (spring fingers that click over a bump) was printed twice and its second trial was chosen
(build_snap_test2.py: the key with 1.7 fingers, the 0.5 bump, lips at both ends).  The lock pin's code and
dimensions are kept in cad/legacy_v06/.
v1.0 draft 7 (2026-12-27): the bearing cap prints without support.  Its notches over the wall's key had a flat
ceiling and close at 45 deg now, and the edges that fingers meet and the legs' ends are broken.  Nothing else
changed, and the caps of draft 6 and before still fit."""
import math

# ---- overall
H = 25.0                    # shaft axis above the table
BASE_T = 5.0                # base thickness under the port
PORT_DEPTH = 14.0           # how far the port reaches into the module from the port plane
PORT_HALF_W = 15.0          # the port block is this wide to each side of the axis
# The base ends at the port plane (X = 0): two joined bases touch there.

# ---- rotor (standard part 1): claws + drum (the journal) + flange, a square hole through it
N_CLAW = 3
CLAW_R_IN, CLAW_R_OUT = 6.5, 10.0
CLAW_ANGLE = 46.0           # play when reversing = 360/N - 2*CLAW_ANGLE = 28 deg
CLAW_H = 5.0
CLAW_TIP_GAP = 1.5          # claw tip to the other rotor's root face
CLAW_TIP_CHAMFER = 0.8      # on both flank edges of each claw tip, so the claws find the gaps
CLAW_ROOT_X = -(CLAW_H + CLAW_TIP_GAP) / 2      # -3.25; tips reach X = +1.75
CLAW_OVERLAP = CLAW_H - CLAW_TIP_GAP            # 3.5 engaged
DRUM_R = 10.0               # the drum is the journal; the claws do not overhang it (prints flange-down)
FLANGE_R, FLANGE_T = 12.0, 1.6
DRUM_X0 = -10.5             # drum from here to the root face; the flange sits behind it
SQUARE_HOLE = 6.6           # across flats, through the rotor: the module's shaft end plugs in here
SQUARE_RELIEF_R = 0.7       # round reliefs centred on the hole's corners (printed corners come out round)

# ---- the module maker's shaft end (the inner interface of the port)
SQUARE_SHAFT = 6.0          # across flats: 0.3 per side in the hole; worst case (hole -0.2, shaft +0.2) 0.1
SQUARE_MIN_INSERT = 7.0
SHAFT_EDGE_CHAMFER = 0.5    # on the 4 long edges of the square end (also takes the first layer's spread)
SHAFT_TIP_CHAMFER = 1.0     # on the 4 edges of the end face: finds the hole
SHAFT_MAX_D = 9.0           # behind the square end the shaft stays inside this circle (a 6 square bar: 8.49)

# ---- port block (part of the base): two half walls, the rotor's flange runs between them
AXIAL_CLR = 0.3
FRONT_WALL_X = (DRUM_X0 + AXIAL_CLR, -5.7)                              # (-10.2, -5.7)
REAR_WALL_X = (-PORT_DEPTH, DRUM_X0 - FLANGE_T - AXIAL_CLR)             # (-14.0, -12.4)
REAR_WALL_HALF_W = 8.0      # rear wall: a narrow plate round the shaft
CRADLE_R = DRUM_R + 0.25    # diametral clearance 0.5 on the journal
REAR_SLOT_R = 4.75          # clears a 6 mm square bar turning in it

# ---- bearing cap (standard part 2): the upper half of a bearing housing over the front wall and the
# flange.  Its outer face is one round arch that runs straight down into the legs, so with the wall it
# reads as one plain pillow block.  Prints standing on its front face (legs flex in the print plane).
CAP_R = 13.6                # outer radius of the arch = outer face of the legs
CAP_X = (-12.3, FRONT_WALL_X[1])                     # covers the front wall and the flange
CAP_FLANGE_R = 12.4         # inside the arch over the flange (0.4 radial clearance)
CAP_STEP_X = -9.9           # the arch is cut back to CAP_FLANGE_R behind this (0.6 off the flange's face)
CAP_EDGE = 0.6              # chamfer on the arch's outer edges
CAP_LEG_T = 1.5
CAP_LEG_EDGE = 0.4          # chamfer on the legs' two long outer edges (fingers meet them; 0.4 leaves enough of the leg on the bed)
CAP_LEG_END = (0.5, 0.35)   # the legs' lower ends: chamfer outside, inside (more would meet the hook's lead-in when it is drawn
                            # without preload); the ends' front and back edges have CAP_LEG_EDGE.  A dropped cap can come to rest
                            # on its arch with the legs up
CAP_FOOT_EDGE = 0.8         # the arch's two feet behind the legs: their back corner is cut off this much at 45 deg
CAP_LEG_CLR = 0.1           # leg to wall side, before the legs are sprung open by the preload
WALL_HALF_W = CAP_R - CAP_LEG_T - CAP_LEG_CLR      # 12.0: front wall
WALL_TOP_CHAMFER = 0.6      # top outer edges of the front wall: lead-in for the hooks
CAP_ROOT = 0.5              # fill in the corner between each leg and the arch (it fits in the wall's chamfer)
HOOK_D = 1.4                # hook depth (inward from the leg); the leg opens 1.3 to pass the wall
HOOK_TIP = 0.5              # short vertical land at the hook's tip
HOOK_RETAIN_DEG = 45.0      # the hook's upper face rises outward at this angle from horizontal
HOOK_RAMP_DEG = 30.0        # lead-in below the tip, from vertical
HOOK_PRELOAD = 0.4          # seated, each leg stays sprung open this much: the 45 deg face then pulls the cap
                            # down onto the wall.  Height error moves it one for one: with +-0.4 (window and
                            # cap together) the legs stay sprung 0..0.8 and the hooks catch 1.3..0.5 deep
HOOK_X = (-9.5, -6.3)       # hook along the axis: square back end; the front end grows at 45 deg from zero at
                            # -6.3 (the cap prints front face down)
WINDOW_Z = -13.0            # top of the window (flat: a 3.5 bridge when the base prints)
WINDOW_D = 1.8              # window depth into the wall (the hook goes in 0.9 when seated)
WINDOW_X = (-9.7, -6.2)     # a closed pocket: 0.5 of wall left at each face of the front wall
WINDOW_FLOOR = -17.4
CAP_LEG_Z0 = -17.6          # bottom of the legs (a fingernail spreads them to take the cap off)
KEY_X = (-8.75, -7.15)      # key on each top corner of the front wall: locates the cap along the axis
KEY_Y0, KEY_H = 10.45, 0.8  # from here out to the chamfer, this high
KEY_CLR, KEY_NOTCH_H = 0.25, 1.2            # the cap's notch over the key: clearance in front and outside, depth
KEY_SLOPE_GAP = 0.35        # behind the key the notch closes at 45 deg, rising inward as the cap prints (no support): this far
                            # from the key's back at the key's outer end, more further in.  Until draft6 it was a flat ceiling
CAP_LIP = 0.4               # the slope ends this far before CAP_STEP_X, so that it does not run out into a knife's edge

# ---- lock key (standard part 3) and the ridge it holds (part of the base).  A ridge runs along the joint on
# top of the pads, half of it on each base.  The key is a flat fork that slides over the ridge from the side
# (along Y), one on each side of the joint.  Each feature has one job:
#   - the fork's two thick roots straddle the ridge's end with 0.1 of room each: they keep the bases together;
#   - a finger runs on from each root.  The hook at its tip rides over a bump on the ridge's flank and drops
#     behind it (the click).  Home, the hook's back face rests a little way up the bump's back face, so the
#     sprung finger keeps pulling the key in and squeezes the two halves of the ridge together;
#   - the fork's bridge meets the ridge's end: a hard stop, so the key always ends flush with the pads' sides;
#   - a pocket in the ridge's end lets a fingernail get behind the bridge to pull the key out;
#   - two lips on the ridge's end reach over the bridge (its inner edge is cut back at 45 deg under them), so
#     the key cannot be lifted out.
# The key is a plain outline pushed up 3.9 (the same top and bottom): it prints flat, either face up, and the
# fingers bend in the print plane.  Y below is measured from the shaft axis, on the +Y side; the -Y side is
# its mirror image.  Heights are above the pad's top.
LK_TOP = 4.0                # the ridge's height = the key's top
LK_W0 = 2.9                 # half width of the ridge: each base carries X = -LK_W0 .. 0
LK_END = 13.2               # the ridge ends here: the stop for the key's bridge (1.8 thick, out to the pad's side)
LK_JAW_CLR = 0.1            # each root of the key to the ridge's flank
LK_HOOK_CLR = 0.1           # the relaxed hook to the ridge's plain flank, on its way in
LK_SEAT = 0.2               # the flat between the two bumps stands this far into the relaxed hook
LK_CATCH = 0.5              # the bump above the flat: what the hook climbs to come out
LK_IN_DEG, LK_OUT_DEG = 30.0, 40.0          # the bump's and the hook's faces, from the direction of sliding
LK_BUMP_TOP = 0.4           # flat length of the bump's crest
LK_HOOK = round(LK_SEAT + LK_CATCH + 0.1, 3)                # 0.8: the hook's height on the finger (0.1 clear over the bump)
LK_HOOK_RAMP = 0.6          # height of the hook's leading face
LK_HOOK_Y = (1.9, 2.5)      # the hook's crest, with the key home
LK_HOOK_GAP = -0.1          # home, the hook's back face is this far from the bump's (minus: resting on it)
LK_ROOT_Y = 11.5            # the fingers leave the roots here (9.3 from there to the hook)
LK_ROOT_R = 0.6             # round where a finger leaves its root, on the side that is stretched
LK_X = 5.5                  # half width of the key (the front walls' faces are at 5.7)
LK_CORNER_R = 1.0           # the key's outer corners
LK_FINGER = (1.7, 0.95)     # finger thickness at the root and at the hook
LK_POCKET = (2.0, 10.9, 1.8)                # fingernail pocket in the ridge's end: half width, inner end, floor height
LK_LIP = (0.8, 3.0)         # lips: overhang beyond the ridge's end, where their 45 deg underside starts
LK_LIP_CLR = 0.2            # the key can rise this much before its cut-back edge meets a lip
LK_KEY_Z = (0.05, 3.95)     # the key's underside and top
LK_W_FLAT = LK_W0 + LK_HOOK_CLR + LK_SEAT   # 3.2: half width of the ridge between the two bumps
LK_W_BUMP = LK_W_FLAT + LK_CATCH            # 3.7: half width over a bump
LK_X_FINGER = LK_W0 + LK_HOOK_CLR + LK_HOOK                 # 3.8: the fingers' inner faces
LK_Y_FLAT = LK_HOOK_Y[1] + LK_HOOK_GAP      # 2.4: the flat ends here, the bump's back face starts
LK_SEATED = LK_SEAT - LK_HOOK_GAP * math.tan(math.radians(LK_OUT_DEG))     # 0.28: each finger stays sprung this much
LK_PEAK = LK_SEAT + LK_CATCH                # 0.7: and this much while its hook passes the bump
LK_KEY_LEN = PORT_HALF_W - (LK_HOOK_Y[0] - LK_HOOK_RAMP / math.tan(math.radians(LK_IN_DEG)))   # 14.1: tip to outer face
LK_SLIDE = LK_END + LK_KEY_LEN - PORT_HALF_W                # 12.3: the key slides this far in, from where its
                                                            # tips enter the ridge's end to home

# ---- tongue and socket that join two bases (slide together along the shaft axis)
TS_Y = 7.0                  # tongue centre at Y = -TS_Y (left, seen from outside), socket at Y = +TS_Y
TONGUE_LEN = 7.0            # beyond the port plane = how far the neighbour slides to join
TONGUE_HALF_W = 3.4
TONGUE_T = 2.2
PRONG_T = 1.8               # the tongue is split into two prongs that flex in the print plane
SLIT_X0 = 1.5
BARB = 0.35                 # detent bump on each prong's outer side
BARB_X = (3.8, 4.4, 5.3, 6.0)                   # ramp up, flat, ramp down
TIP_CHAMFER = 1.0
SOCKET_HALF_W = 3.6         # 0.2 per side
SOCKET_DEPTH = 8.0          # tongue tip clearance 1.0
SOCKET_H = 2.7              # 0.5 above the tongue
POCKET_HALF_W = 4.1         # detent pockets
POCKET_X = (-6.6, -3.4)
SLIDE_TO_JOIN = TONGUE_LEN

# ---- the test pair only (not part of the standard)
BASE_LEN = 38.0
WALL2_X, WALL2_HALF_W = (-36.0, -32.0), 6.5     # second support of the test shaft
SHAFT_D = 8.0               # round part of the test shaft
WALL2_HOLE_D = SHAFT_D + 0.5
KNOB_R, KNOB_X = 8.0, (-46.0, -36.3)
SQUARE_X = (-12.3, -4.0)    # square end of the test shaft


def claw_centres(phase=90.0):
    return [phase + 360.0 * k / N_CLAW for k in range(N_CLAW)]


def play_deg():
    return 360.0 / N_CLAW - 2 * CLAW_ANGLE


def offset_room():
    """how far the neighbour's axis can be off before a claw centred in a gap touches (inner radius)."""
    return CLAW_R_IN * math.sin(math.radians(play_deg() / 2))


def pol(r, deg):
    """point in the YZ plane at radius r, angle deg from +Y toward +Z."""
    return (r * math.cos(math.radians(deg)), r * math.sin(math.radians(deg)))


if __name__ == "__main__":
    print("claw root X", CLAW_ROOT_X, "tips X", CLAW_ROOT_X + CLAW_H, "overlap", CLAW_OVERLAP)
    print("front wall", FRONT_WALL_X, "rear wall", REAR_WALL_X, "flange X", DRUM_X0 - FLANGE_T, DRUM_X0)
    print("play %.0f deg, room for an offset %.2f mm" % (play_deg(), offset_room()))
