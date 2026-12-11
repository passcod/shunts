"""Generate shunt-board.kicad_pcb with KiCad's pcbnew Python API.

Run with the Python that has pcbnew (e.g. /usr/bin/python3 on Linux).
Written against KiCad 7; the resulting file opens in KiCad 8/9/10.
"""
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(__file__))
from design import (BAND, COMPONENTS, GND, H, LIB_FP, LN, M5_X, M5_Y,  # noqa: E402
                    MEAS_TOP, MID_BOT, PROJECT, SHUNT, SN, SP, SPLIT_X,
                    VARIANTS, VP, W)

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

# ---------------------------------------------------------------- zones


def zone(net, layer, pts, priority=0, keepout=False, thermal=True, min_w=0.25):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    poly = pcbnew.SHAPE_LINE_CHAIN()
    for p in pts:
        poly.Append(P(*p))
    poly.SetClosed(True)
    z.Outline().AddOutline(poly)
    if keepout:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowVias(False)
        z.SetDoNotAllowTracks(False)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
    else:
        z.SetNet(nets[net])
        z.SetAssignedPriority(priority)
        z.SetMinThickness(pcbnew.FromMM(min_w))
        z.SetLocalClearance(pcbnew.FromMM(0.4))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
        z.SetThermalReliefGap(pcbnew.FromMM(0.5))
        z.SetThermalReliefSpokeWidth(pcbnew.FromMM(1.6))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
    return z


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


for L in (F, B):
    zone(VP, L, rect(0, 0, W, BAND), priority=0)
    zone(GND, L, rect(0, BAND, SPLIT_X, MID_BOT), priority=1)
    zone(LN, L, rect(SPLIT_X, BAND, W, MID_BOT), priority=2)
    # Kelvin: no pour between the shunt pads / along the sense pair, so the
    # power copper only meets the force pads on their outer and end faces.
    sx, sy = SHUNT
    zone(None, L, rect(sx - 2.35, sy - 6, sx + 2.35, MID_BOT + 0.5), keepout=True)

# SENSE- measurement plane on the back, sense tabs at the bottom edge
zone(SN, B, rect(0, MEAS_TOP, W, H), priority=0)
# Croc-clip tabs: exposed copper on both sides, deep enough for clip teeth.
TAB_V = (41.0, 0.0, 55.0, 6.0)        # V+ top edge
TAB_G = (0.0, 17.0, 9.0, 33.0)        # GND left edge
TAB_L = (W - 9.0, 17.0, W, 33.0)      # LOAD- right edge
TAB_P = (65.0, 74.0, 75.0, H)         # SENSE+ bottom edge
TAB_N = (W - 9.0, 69.0, W, H)         # SENSE- / scope ground, bottom-right corner
for L in (F, B):
    zone(SP, L, rect(*TAB_P), priority=5)
zone(SN, F, rect(*TAB_N), priority=5)

# ---------------------------------------------------------------- tracks


def track(net, layer, pts, w=0.4):
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a))
        t.SetEnd(P(*b))
        t.SetWidth(pcbnew.FromMM(w))
        t.SetLayer(layer)
        t.SetNet(nets[net])
        board.Add(t)


def via(net, x, y, d=0.8, drill=0.4):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(x, y))
    v.SetWidth(pcbnew.FromMM(d))
    v.SetDrill(pcbnew.FromMM(drill))
    v.SetNet(nets[net])
    board.Add(v)


sx, sy = SHUNT
XN, XP = sx - 0.7, sx + 0.7     # sense pair x
YBUS = 56.0
# pad2 (SENSE+) is on the LOAD- side (right, x = sx+2.35); pad3 (SENSE-) on the GND side
track(SP, F, [(sx + 1.75, sy), (XP, sy), (XP, YBUS)])
track(SN, F, [(sx - 1.75, sy), (XN, sy), (XN, 54.0)])
via(SN, XN, 54.0)
# SENSE+ bus to every output
bnc = fps["J7"].GetPosition()
track(SP, F, [(20.0, 74.5), (20.0, YBUS), (86.0, YBUS), (90.0, YBUS), (90.0, 62.0)])
track(SP, F, [(57.55, YBUS), (57.55, 77.5)])
track(SP, F, [(72.0, YBUS), (72.0, 64.0), (70.0, 76.0)])
for x in (67.0, 73.0):
    via(SP, x, 75.5)
for x in (W - 7.0, W - 2.0):
    via(SN, x, 70.5)

# ---------------------------------------------------------------- stitching vias
avoid = []  # (x0,y0,x1,y1) board-local


def bbox_local(fp, margin):
    fp.BuildCourtyardCaches()
    cy = fp.GetCourtyard(F)
    bb = cy.BBox() if cy.OutlineCount() else fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetLeft()) - OX - margin, pcbnew.ToMM(bb.GetTop()) - OY - margin,
            pcbnew.ToMM(bb.GetRight()) - OX + margin, pcbnew.ToMM(bb.GetBottom()) - OY + margin)


for fp in fps.values():
    avoid.append(bbox_local(fp, 0.9))
BOX = (17.0, 22.0, 41.0, 43.0)      # write-in rows (front, mirrored on back)
ROWS = [("VALUE", 22.0, 28.4), ("mV/A", 29.3, 35.7), ("MAX A", 36.6, 43.0)]
ROW_LBL = (9.5, 22.0, 17.0, 43.0)   # row labels left of the box
BACK_TBL = (13.0, 20.5, 42.0, 43.0)      # write-in box (front) and back
TEXT_R = (54.0, 21.5, 88.0, 50.0)   # instructions block
avoid += [TAB_V, TAB_G, TAB_L, BOX, ROW_LBL, TEXT_R, BACK_TBL, (sx - 5.5, sy - 7, sx + 5.5, MID_BOT + 1)]


def free(x, y):
    return all(not (a <= x <= c and b <= y <= d) for a, b, c, d in avoid)


def stitch(net, x0, y0, x1, y1, pitch=3.0):
    y = y0
    while y <= y1 + 1e-6:
        x = x0
        while x <= x1 + 1e-6:
            if free(x, y):
                via(net, x, y)
            x += pitch
        y += pitch


stitch(VP, 2.0, 2.0, W - 2.0, BAND - 2.0, pitch=3.0)
stitch(GND, 2.0, BAND + 2.0, SPLIT_X - 2.0, MID_BOT - 1.5)
stitch(LN, SPLIT_X + 2.0, BAND + 2.0, W - 2.0, MID_BOT - 1.5)
# dense via fence right next to the force pads (outer side)
for yy in (sy - 3.2, sy - 1.6, sy, sy + 1.6, sy + 3.2):
    via(GND, sx - 5.6, yy)
    via(LN, sx + 5.6, yy)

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

# ---- back silk: write-in box + variant table + notes
# On the back, "b" is the x position as seen when looking at the back side.
def btext(s, b, y, size=0.9, bold=False, just="left"):
    return text(BS, s, W - b, y, size, bold, just=just)


for lbl, y0, y1 in ROWS:
    gfx_rect(BS, W - BOX[2], y0, W - BOX[0], y1, filled=True)
    btext(lbl, BOX[0] - 0.8, (y0 + y1) / 2, 1.0, True, just="right")
cols = [55.0, 61.5, 70.0, 75.0]
ty = 22.0
for b, h in zip(cols, ("R", "SCALE", "MAX", "LCSC")):
    btext(h, b, ty, 0.8, True)
for i, v in enumerate(VARIANTS):
    for b, s_ in zip(cols, (v[1], v[2], v[3], v[4])):
        btext(s_, b, ty + 2.0 + i * 1.9, 0.8)
notes = ["2512 shunt in pos A. A+B in parallel", "for more power (2x value each).",
         "P = I^2 x R.  1oz copper.", "LOW-SIDE ONLY: scope gnd = SENSE-"]
for i, s_ in enumerate(notes):
    btext(s_, 55.0, 35.5 + i * 1.7, 0.8)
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
