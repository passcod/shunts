"""Generate shunt-board.kicad_pcb with KiCad's pcbnew Python API.

Run with the Python that has pcbnew (e.g. /usr/bin/python3 on Linux).
Written against KiCad 7; the resulting file opens in KiCad 8/9/10.
"""
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from design import (COMPONENTS, GND, H, LIB_FP, LN, PROJECT, SHUNT, SN,  # noqa: E402
                    SP, VARIANTS, VP, W)

HERE = os.path.dirname(os.path.abspath(__file__))
PRJ = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(PRJ, PROJECT + ".kicad_pcb")
OX, OY = 50.0, 40.0  # board origin on the sheet

F, B = pcbnew.F_Cu, pcbnew.B_Cu


def P(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))


board = pcbnew.BOARD()
board.SetFileName(OUT)
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.m_TrackMinWidth = pcbnew.FromMM(0.2)
ds.m_ViasMinSize = pcbnew.FromMM(0.45)  # JLCPCB cheapest tier: 0.3 drill / 0.45 pad
ds.m_MinThroughDrill = pcbnew.FromMM(0.3)
ds.m_CopperEdgeClearance = pcbnew.FromMM(0.3)
ds.m_HoleToHoleMin = pcbnew.FromMM(0.5)
ds.m_HoleClearance = pcbnew.FromMM(0.3)
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetClearance(pcbnew.FromMM(0.3))
nc.SetTrackWidth(pcbnew.FromMM(0.4))
nc.SetViaDiameter(pcbnew.FromMM(0.8))
nc.SetViaDrill(pcbnew.FromMM(0.4))

nets = {}
for n in (VP, GND, LN, SP, SN):
    ni = pcbnew.NETINFO_ITEM(board, "/" + n)
    board.Add(ni)
    nets[n] = ni

# ---------------------------------------------------------------- outline
R_CORNER = 2.0


def edge_line(a, b):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a))
    s.SetEnd(P(*b))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(pcbnew.FromMM(0.1))
    board.Add(s)


def edge_arc(c, start, angle):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_ARC)
    s.SetCenter(P(*c))
    s.SetStart(P(*start))
    s.SetArcAngleAndEnd(pcbnew.EDA_ANGLE(angle, pcbnew.DEGREES_T))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(pcbnew.FromMM(0.1))
    board.Add(s)


r = R_CORNER
edge_line((r, 0), (W - r, 0))
edge_line((W, r), (W, H - r))
edge_line((W - r, H), (r, H))
edge_line((0, H - r), (0, r))
edge_arc((r, r), (0, r), 90)
edge_arc((W - r, r), (W - r, 0), 90)
edge_arc((W - r, H - r), (W, H - r), 90)
edge_arc((r, H - r), (r, H), 90)

# ---------------------------------------------------------------- footprints
fps = {}
for c in COMPONENTS:
    lib, name = c["fp"]
    path = os.path.join(PRJ, "ShuntBoard.pretty") if lib == "ShuntBoard" else os.path.join(LIB_FP, lib + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    assert fp is not None, name
    fp.SetFPIDAsString(f"{lib}:{name}")
    fp.SetReference(c["ref"])
    fp.SetValue(c["value"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["uuid"]))
    fp.SetProperty("Sheetfile", PROJECT + ".kicad_sch")
    fp.SetProperty("Sheetname", "")
    for k, v in c["fields"].items():
        fp.SetProperty(k, v)
    board.Add(fp)
    x, y, rot = c["pos"]
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        n = c["nets"].get(pad.GetNumber())
        if n:
            pad.SetNet(nets[n])
    fp.Value().SetVisible(False)
    if c["ref"].startswith("H") or c["ref"] in ("J3", "J4", "J8"):
        fp.Reference().SetVisible(False)
    if c["ref"] in ("J3", "J4"):  # header pin 2 sits at the edge of its pour
        for pad in fp.Pads():
            pad.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    fps[c["ref"]] = fp

# reference designators: small and tucked in
for ref, (dx, dy) in {"R1": (0, -6.2), "J1": (0, 9.2), "J2": (0, 9.2 - 5.08), "J5": (-7.5, 0), "J6": (7.5, 0), "J9": (-4.8, 0), "J10": (4.8, 0), "J7": (-8.2, -2),
                      "TP1": (0, -2.6), "TP2": (0, -2.6)}.items():
    fp = fps[ref]
    t = fp.Reference()
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.9), pcbnew.FromMM(0.9)))
    t.SetTextThickness(pcbnew.FromMM(0.15))
    pos = fp.GetPosition()
    t.SetPosition(pcbnew.VECTOR2I(pos.x + pcbnew.FromMM(dx), pos.y + pcbnew.FromMM(dy)))
    t.SetTextAngle(pcbnew.EDA_ANGLE(0, pcbnew.DEGREES_T))

# ---------------------------------------------------------------- copper
# Tracks, vias and pours come from the router: see routes.txt.
LAYERS = {"F": F, "B": B}
POURED = (VP, GND, LN, SN)


def at(words):
    """Points from routes.txt, which is in sheet coordinates."""
    f = [pcbnew.FromMM(float(x)) for x in words]
    return [pcbnew.VECTOR2I(x, y) for x, y in zip(f[::2], f[1::2])]


def pour(net, layer, rank, pts):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(nets[net])
    z.SetAssignedPriority(rank)
    o = z.Outline()
    o.NewOutline()
    for p in pts:
        o.Append(p.x, p.y)
    z.SetMinThickness(pcbnew.FromMM(0.25))
    z.SetLocalClearance(pcbnew.FromMM(0.4))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)
    z.SetThermalReliefGap(pcbnew.FromMM(0.5))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(1.6))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    if net in POURED:  # SENSE+ has only its croc tab, which stays square
        z.SetCornerSmoothingType(pcbnew.ZONE_SETTINGS.SMOOTHING_FILLET)
        z.SetCornerRadius(pcbnew.FromMM(1.0))
    board.Add(z)
    return z


z = None
for line in open(os.path.join(HERE, "routes.txt")):
    w = line.split()
    if w[0] == "SEG":
        t = pcbnew.PCB_TRACK(board)
        a, b = at(w[4:])
        t.SetStart(a)
        t.SetEnd(b)
        t.SetWidth(pcbnew.FromMM(float(w[3])))
        t.SetLayer(LAYERS[w[2]])
        t.SetNet(nets[w[1]])
        board.Add(t)
    elif w[0] == "VIA":
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(at(w[2:])[0])
        v.SetWidth(pcbnew.FromMM(0.8))
        v.SetDrill(pcbnew.FromMM(0.4))
        v.SetNet(nets[w[1]])
        board.Add(v)
    elif w[0] == "AREA":
        z = pour(w[1], LAYERS[w[2]], int(w[3]), at(w[4:]))
    elif w[0] == "VOID":
        o = z.Outline()
        o.NewHole()
        for p in at(w[1:]):
            o.Append(p.x, p.y, -1, o.HoleCount(0) - 1)

# Croc-clip tabs: exposed copper on both sides, deep enough for clip teeth.
TAB_V = (41.0, 0.0, 55.0, 6.0)        # V+ top edge
TAB_G = (0.0, 17.0, 9.0, 33.0)        # GND left edge
TAB_L = (W - 9.0, 17.0, W, 33.0)      # LOAD- right edge
TAB_P = (65.0, 74.0, 75.0, H)         # SENSE+ bottom edge
TAB_N = (W - 9.0, 69.0, W, H)         # SENSE- / scope ground, bottom-right corner
sx, sy = SHUNT
BOX = (17.0, 22.0, 41.0, 43.0)      # write-in rows (front)
ROWS = [("VALUE", 22.0, 28.4), ("mV/A", 29.3, 35.7), ("MAX A", 36.6, 43.0)]

# ---------------------------------------------------------------- graphics


def gfx_rect(layer, x0, y0, x1, y1, filled=True, w=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetStart(P(x0, y0))
    s.SetEnd(P(x1, y1))
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(w))
    s.SetFilled(filled)
    board.Add(s)


def gfx_line(layer, a, b, w=0.2):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a))
    s.SetEnd(P(*b))
    s.SetLayer(layer)
    s.SetWidth(pcbnew.FromMM(w))
    board.Add(s)


def arrow(layer, a, b, w=0.3, head=1.2):
    gfx_line(layer, a, b, w)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for da in (math.radians(150), math.radians(-150)):
        gfx_line(layer, b, (b[0] + head * math.cos(ang + da), b[1] + head * math.sin(ang + da)), w)


def text(layer, s, x, y, size=1.2, bold=False, just="center", mirror=None, knockout=False):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetLayer(layer)
    t.SetPosition(P(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    t.SetTextThickness(pcbnew.FromMM(size * (0.2 if bold else 0.14)))
    if bold:
        t.SetBold(True)
    j = {"left": pcbnew.GR_TEXT_H_ALIGN_LEFT, "center": pcbnew.GR_TEXT_H_ALIGN_CENTER,
         "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT}[just]
    back = layer in (pcbnew.B_SilkS, pcbnew.B_Mask, pcbnew.B_Cu)
    if back:
        t.SetMirrored(True)  # justification is relative to reading direction
    t.SetHorizJustify(j)
    if knockout:
        t.SetIsKnockout(True)
    board.Add(t)
    return t


FS, BS = pcbnew.F_SilkS, pcbnew.B_SilkS

# croc-clip edge tabs: exposed copper on both sides
for m in (pcbnew.F_Mask, pcbnew.B_Mask):
    for t in (TAB_V, TAB_G, TAB_L, TAB_P, TAB_N):
        gfx_rect(m, *t)

# ---- front silk
text(FS, "V+ PASS-THROUGH", 48.0, 7.6, 0.9, True)
text(FS, "PSU", 17.0, 1.6, 1.3, True)
text(FS, "LOAD", W - 17.0, 1.6, 1.3, True)
text(FS, "+", 23.6, 7.0, 1.4, True)
text(FS, "-", 23.6, 12.08, 1.4, True)
text(FS, "+", W - 23.6, 7.0, 1.4, True)
text(FS, "-", W - 23.6, 12.08, 1.4, True)
text(FS, "+", 29.2, 7.0, 1.0, True)
text(FS, "-", 29.2, 9.54, 1.0, True)
text(FS, "+", W - 29.2, 7.0, 1.0, True)
text(FS, "-", W - 29.2, 9.54, 1.0, True)
text(FS, "<2A", 27.0, 12.2, 0.8)
text(FS, "<2A", 69.0, 12.2, 0.8)
text(FS, "GND", 4.5, 15.5, 0.9, True)
text(FS, "LOAD-", W - 4.5, 15.5, 0.9, True)
text(FS, "GND", sx - 6.8, 20.2, 1.0, True, just="right")
text(FS, "LOAD-", sx + 6.8, 20.2, 1.0, True, just="left")
arrow(FS, (sx + 6.0, 20.2), (sx - 6.0, 20.2))
text(FS, "I", sx, 19.0, 1.0, True)

# write-in box
for lbl, y0, y1 in ROWS:
    gfx_rect(FS, BOX[0], y0, BOX[2], y1, filled=True)
    text(FS, lbl, BOX[0] - 0.8, (y0 + y1) / 2, 1.0, True, just="right")

# instructions
lines = [("LOW-SIDE ONLY", 1.5, True),
         ("Shunt sits in the supply", 1.0, False),
         ("NEGATIVE return:", 1.0, False),
         ("PSU- -> GND, load- -> LOAD-", 1.0, False),
         ("", 0.6, False),
         ("Scope ground = SENSE- = PSU-", 1.0, False),
         ("Never clip scope GND to V+", 1.0, False),
         ("", 0.6, False),
         ("V = I x R  (Kelvin taps)", 1.0, False),
         ("Use 1x probe or BNC coax", 1.0, False)]
yy = 24.2
for s, sz, bd in lines:
    if s:
        text(FS, s, 55.0, yy, sz, bd, just="left")
    yy += sz * 1.75

# measurement area
text(FS, "LOW-SIDE KELVIN SHUNT  v2", 3.0, 59.5, 1.2, True, just="left")
text(FS, "SENSE OUTPUTS", 3.0, 62.0, 0.9, just="left")
text(FS, "BNC 1x", 20.0, 66.0, 1.0, True)
text(FS, "SENSE-", 38.5, 60.6, 1.0, True)
text(FS, "SENSE+", 57.55, 60.6, 1.0, True)
text(FS, "COM", 38.5, 58.6, 0.8)
text(FS, "mV", 57.55, 58.6, 0.8)
text(FS, "or plug in direct", 48.0, 77.5, 0.8)
text(FS, "+", 69.0, 64.0, 1.4, True)
text(FS, "-", 83.0, 64.0, 1.4, True)
text(FS, "+", 92.2, 62.0, 1.0, True)
text(FS, "-", 92.2, 64.54, 1.0, True)
text(FS, "S+", 70.0, 72.6, 0.9, True)
text(FS, "S-", W - 9.8, 74.4, 0.9, True, just="right")
text(FS, "SCOPE GND", W - 9.8, 76.2, 0.9, True, just="right")

# ---- back silk: notes + variant table
# On the back, "b" is the x position as seen when looking at the back side.
def btext(s, b, y, size=0.9, bold=False, just="left"):
    return text(BS, s, W - b, y, size, bold, just=just)


# The value is written on the front only, so that a board can't have two.
btext("LOW-SIDE ONLY", 11.5, 24.0, 2.0, True)
for i, s_ in enumerate(["Scope GND on SENSE-,", "which is PSU-.", "Never clip it to V+."]):
    btext(s_, 11.5, 27.8 + i * 2.4, 1.3)
for i, s_ in enumerate(["Fit a 2512 shunt in A.", "A+B in parallel for more", "power: 2x the value each.", "P = I^2 x R.  1oz copper."]):
    btext(s_, 56.0, 23.4 + i * 2.4, 1.3)
cols = [16.0, 29.0, 53.0, 65.0]
ty = 37.6
for b, h in zip(cols, ("R", "SCALE", "MAX", "LCSC")):
    btext(h, b, ty, 1.5, True)
for i, v in enumerate(VARIANTS):
    for b, s_ in zip(cols, (v[1], v[2], v[3], v[4])):
        btext(s_, b, ty + 2.8 + i * 2.6, 1.5)
btext("LOW-SIDE KELVIN SHUNT BREAKOUT v2", W / 2, 58.5, 1.3, True, just="center")
btext("github.com/passcod/shunts", W / 2, 61.0, 1.0, just="center")
text(BS, "PSU", 17.0, 18.0, 1.3, True)
text(BS, "LOAD", W - 17.0, 18.0, 1.3, True)

# ---------------------------------------------------------------- fill & save
pcbnew.SaveBoard(OUT, board)
# Filling needs a board attached to a project, so reload it from disk.
board = pcbnew.LoadBoard(OUT)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)
print("wrote", OUT)
