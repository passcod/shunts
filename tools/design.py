"""Shared design data for the low-side shunt breakout board.

Coordinates are in mm, board-local: origin = top-left corner of the board,
x to the right, y downwards. The generator adds a sheet offset.
"""
import uuid

PROJECT = "shunt-board"
NS = uuid.UUID("6f1c2a4e-1d3b-4c55-9a77-0b5e2d3c4f10")


def uid(name):
    """Deterministic UUID so regenerating keeps sch<->pcb links stable."""
    return str(uuid.uuid5(NS, name))


W, H = 96.0, 82.0          # board size
BAND = 9.6                 # V+ band bottom edge (y)
MID_BOT = 51.5             # bottom of GND / LOAD- pours
MEAS_TOP = 53.0            # top of SENSE- plane in measurement area
SPLIT_X = 48.0             # GND (left) / LOAD- (right) split
SHUNT = (48.0, 30.0)
M5_Y = 46.0               # below the write-in rows
M5_X = (W - 76.2) / 2      # 76.2 mm = 3 x 1" pegboard pitch

# Nets
VP, GND, LN, SP, SN = "V+", "GND", "LOAD-", "SENSE+", "SENSE-"

LIB_FP = "/usr/share/kicad/footprints"
FP_TB = ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal")
FP_HDR = ("Connector_PinHeader_2.54mm", "PinHeader_1x02_P2.54mm_Vertical")
FP_BAN = ("Connector", "Banana_Jack_1Pin")          # panel-mount socket through a 6.1 mm plated hole
FP_BAN_BARE = ("ShuntBoard", "Banana_Bare_4mm")    # plug straight into a plated hole
FP_BNC = ("Connector_Coaxial", "BNC_TEConnectivity_1478035_Horizontal")
FP_TP = ("TestPoint", "TestPoint_Keystone_5010-5014_Multipurpose")
FP_M3PAD = ("MountingHole", "MountingHole_3.2mm_M3_Pad_Via")
FP_M5 = ("MountingHole", "MountingHole_5.3mm_M5")
FP_STRAIN = ("ShuntBoard", "StrainRelief_3.0mm")
FP_SHUNT = ("ShuntBoard", "R_Shunt_2512_Dual_Kelvin")

# ref, lib_id, footprint, value, {pin: net}, (x, y, rot), extra fields
J1X, J2X = 17.0, 79.0
TB_Y1, TB_Y2 = 7.0, 7.0 + 5.08
COMPONENTS = [
    # Shunt: pad1 = LOAD- force, pad2 = SENSE+ tap, pad3 = SENSE- tap, pad4 = GND force.
    dict(ref="R1", lib="Device:R_Shunt", fp=FP_SHUNT, value="R_Shunt (see table)",
         nets={"1": LN, "2": SP, "3": SN, "4": GND}, pos=(SHUNT[0], SHUNT[1], 180),
         fields={"LCSC": "see variant table", "Note": "1 or 2 x 2512 in parallel (positions A/B)"}),
    dict(ref="J1", lib="Connector:Screw_Terminal_01x02", fp=FP_TB, value="SUPPLY (PSU)",
         nets={"1": VP, "2": GND}, pos=(J1X, TB_Y1, -90),
         fields={"LCSC": "C474952", "MPN": "KF128-5.08-2P (24A)"}),
    dict(ref="J2", lib="Connector:Screw_Terminal_01x02", fp=FP_TB, value="LOAD",
         nets={"1": LN, "2": VP}, pos=(J2X, TB_Y2, 90),
         fields={"LCSC": "C474952", "MPN": "KF128-5.08-2P (24A)"}),
    dict(ref="J3", lib="Connector_Generic:Conn_01x02", fp=FP_HDR, value="SUPPLY 0.1in",
         nets={"1": VP, "2": GND}, pos=(27.0, 7.0, 0), fields={"MPN": "generic 2.54mm 1x2 pin header"}),
    dict(ref="J4", lib="Connector_Generic:Conn_01x02", fp=FP_HDR, value="LOAD 0.1in",
         nets={"1": VP, "2": LN}, pos=(69.0, 7.0, 0), fields={"MPN": "generic 2.54mm 1x2 pin header"}),
    dict(ref="J5", lib="Connector:Conn_01x01_Socket", fp=FP_BAN, value="SENSE- banana (black)",
         nets={"1": SN}, pos=(38.5, 67.5, 0),
         fields={"LCSC": "C7419315", "MPN": "4 mm panel banana socket, M6 thread (check)"}),
    dict(ref="J6", lib="Connector:Conn_01x01_Socket", fp=FP_BAN, value="SENSE+ banana (red)",
         nets={"1": SP}, pos=(38.5 + 19.05, 67.5, 0),
         fields={"LCSC": "C7419314", "MPN": "4 mm panel banana socket, M6 thread (check)"}),
    dict(ref="J9", lib="Connector:Conn_01x01_Socket", fp=FP_BAN_BARE, value="SENSE- bare 4mm hole",
         nets={"1": SN}, pos=(38.5, 77.5, 0), fields={}, bom=False),
    dict(ref="J10", lib="Connector:Conn_01x01_Socket", fp=FP_BAN_BARE, value="SENSE+ bare 4mm hole",
         nets={"1": SP}, pos=(38.5 + 19.05, 77.5, 0), fields={}, bom=False),
    dict(ref="J7", lib="Connector:Conn_Coaxial", fp=FP_BNC, value="BNC (SENSE)",
         nets={"1": SP, "2": SN}, pos=(20.0, 74.5, 180),
         fields={"LCSC": "C5172458", "MPN": "TE 1-1478035-0"}),
    dict(ref="J8", lib="Connector_Generic:Conn_01x02", fp=FP_HDR, value="SENSE 0.1in",
         nets={"1": SP, "2": SN}, pos=(90.0, 62.0, 0), fields={"MPN": "generic 2.54mm 1x2 pin header"}),
    dict(ref="TP1", lib="Connector:TestPoint", fp=FP_TP, value="SENSE+ (red loop)",
         nets={"1": SP}, pos=(72.0, 64.0, 0), fields={"LCSC": "C2906765", "MPN": "Keystone 5010"}),
    dict(ref="TP2", lib="Connector:TestPoint", fp=FP_TP, value="SENSE- (black loop)",
         nets={"1": SN}, pos=(80.0, 64.0, 0), fields={"LCSC": "C238127", "MPN": "Keystone 5011"}),
    dict(ref="H1", lib="Mechanical:MountingHole_Pad", fp=FP_M3PAD, value="V+ M3 lug",
         nets={"1": VP}, pos=(37.0, 4.8, 0), fields={}),
    dict(ref="H2", lib="Mechanical:MountingHole_Pad", fp=FP_M3PAD, value="V+ M3 lug",
         nets={"1": VP}, pos=(W - 37.0, 4.8, 0), fields={}),
    dict(ref="H3", lib="Mechanical:MountingHole_Pad", fp=FP_M3PAD, value="GND M3 lug",
         nets={"1": GND}, pos=(28.0, 17.5, 0), fields={}),
    dict(ref="H4", lib="Mechanical:MountingHole_Pad", fp=FP_M3PAD, value="LOAD- M3 lug",
         nets={"1": LN}, pos=(W - 28.0, 17.5, 0), fields={}),
    dict(ref="H5", lib="Mechanical:MountingHole", fp=FP_M5, value="M5 pegboard",
         nets={}, pos=(M5_X, M5_Y, 0), fields={}),
    dict(ref="H6", lib="Mechanical:MountingHole", fp=FP_M5, value="M5 pegboard",
         nets={}, pos=(W - M5_X, M5_Y, 0), fields={}),
]
# Strain-relief hole pairs in front of each terminal wire entry.
_n = 7
for side, xs in (("L", (3.0, 8.6)), ("R", (W - 3.0, W - 8.6))):
    for y in (TB_Y1, TB_Y2):
        for x in xs:
            COMPONENTS.append(dict(ref=f"H{_n}", lib="Mechanical:MountingHole", fp=FP_STRAIN,
                                   value="strain relief", nets={}, pos=(x, y, 0), fields={}))
            _n += 1

for c in COMPONENTS:
    c["uuid"] = uid("sym-" + c["ref"])

# Shunt variants (value, scale, max current, LCSC part, description)
VARIANTS = [
    ("1R",    "1 Ω",    "1 V/A",     "1 A",  "C5127856", "Milliohm HoLRT2512-2W-1R-1%"),
    ("100mR", "100 mΩ", "100 mV/A",  "3 A",  "C500724",  "Milliohm GX2512-2W-100mR-1%"),
    ("50mR",  "50 mΩ",  "50 mV/A",   "5 A",  "C375690",  "YAGEO PA2512FKE7W0R05E (2W)"),
    ("10mR",  "10 mΩ",  "10 mV/A",   "10 A", "C2903468", "Milliohm HoJLR2512-3W-10mR-1%"),
    ("5mR",   "5 mΩ",   "5 mV/A",    "20 A", "C500739",  "Milliohm LR2512D-3W-5mR-1%"),
]
