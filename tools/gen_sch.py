"""Generate shunt-board.kicad_sch (KiCad 7 format, opens in 8/9/10).

Every pin gets a net label placed exactly on its connection point, so the
netlist is defined by labels rather than wires.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from design import COMPONENTS, PROJECT, VARIANTS, uid  # noqa: E402

SYMLIB = "/usr/share/kicad/symbols"
OUT = os.path.join(os.path.dirname(__file__), "..", PROJECT + ".kicad_sch")
ROOT = uid("root-sheet")


def extract_symbol(lib, name):
    text = open(os.path.join(SYMLIB, lib + ".kicad_sym")).read()
    start = text.index(f'\n  (symbol "{name}"') + 1
    depth = 0
    i = start
    while True:
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                break
        elif ch == '"':
            i = text.index('"', i + 1)
            while text[i - 1] == "\\":
                i = text.index('"', i + 1)
        i += 1
    body = text[start:i + 1]
    body = body.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1)
    pins = {}
    for m in re.finditer(r'\(pin \w+ \w+ \(at ([-\d.]+) ([-\d.]+) (\d+)\)'
                         r'.*?\(number "([^"]+)"', body, re.S):
        pins[m.group(4)] = (float(m.group(1)), float(m.group(2)), int(m.group(3)))
    return body, pins


def prop(name, value, x, y, hide=False, size=1.27):
    h = " hide" if hide else ""
    return (f'    (property "{name}" "{value}" (at {x:.2f} {y:.2f} 0)\n'
            f'      (effects (font (size {size} {size})) (justify left){h}))\n')


def main():
    libs = {}
    for c in COMPONENTS:
        if c["lib"] not in libs:
            lib, name = c["lib"].split(":")
            libs[c["lib"]] = extract_symbol(lib, name)

    out = [f'(kicad_sch (version 20230121) (generator eeschema)\n  (uuid {ROOT})\n  (paper "A4")\n']
    out.append('  (title_block (title "Low-side Kelvin shunt breakout") (rev "1")\n'
               '    (comment 1 "Shunt goes in the supply NEGATIVE return. Scope ground = SENSE-.")\n'
               '    (comment 2 "R1: populate per variant table; positions A/B in parallel for more power."))\n')
    out.append("  (lib_symbols\n")
    for body, _ in libs.values():
        out.append("    " + body.replace("\n  ", "\n    ") + "\n")
    out.append("  )\n")

    # grid placement
    cols, dx, dy, x0, y0 = 5, 45.72, 30.48, 30.48, 40.64
    for i, c in enumerate(COMPONENTS):
        X = x0 + (i % cols) * dx
        Y = y0 + (i // cols) * dy
        _, pins = libs[c["lib"]]
        o = [f'  (symbol (lib_id "{c["lib"]}") (at {X:.2f} {Y:.2f} 0) (unit 1)\n'
             f'    (in_bom {"no" if c.get("bom") is False else "yes"}) (on_board yes) (dnp no) (fields_autoplaced)\n'
             f'    (uuid {c["uuid"]})\n']
        o.append(prop("Reference", c["ref"], X + 5, Y - 3))
        o.append(prop("Value", c["value"], X + 5, Y - 0.5, size=1.0))
        o.append(prop("Footprint", ":".join(c["fp"]), X, Y + 8, hide=True))
        o.append(prop("Datasheet", "", X, Y + 8, hide=True))
        for k, v in c["fields"].items():
            o.append(prop(k, v, X, Y + 8, hide=True))
        for p in pins:
            o.append(f'    (pin "{p}" (uuid {uid("pin-" + c["ref"] + "-" + p)}))\n')
        o.append(f'    (instances (project "{PROJECT}"\n'
                 f'      (path "/{ROOT}" (reference "{c["ref"]}") (unit 1))))\n  )\n')
        out.append("".join(o))
        for p, (px, py, ang) in pins.items():
            net = c["nets"].get(p)
            if net is None:
                continue
            lx, ly = X + px, Y - py
            # label text should point away from the symbol body
            la = {0: 180, 90: 270, 180: 0, 270: 90}[ang]
            out.append(f'  (label "{net}" (at {lx:.2f} {ly:.2f} {la})\n'
                       f'    (effects (font (size 1.27 1.27)) (justify {"right" if la in (180, 270) else "left"}))\n'
                       f'    (uuid {uid("lbl-" + c["ref"] + "-" + p)}))\n')

    # variant table as text
    ty = 175
    out.append(f'  (text "Shunt variants (R1 = 1x part in position A; for more power use 2x double value in A+B)"'
               f' (at 25 {ty} 0) (effects (font (size 1.5 1.5) bold) (justify left)) (uuid {uid("t-h")}))\n')
    for i, v in enumerate(VARIANTS):
        line = f"{v[1]}   {v[2]}   max {v[3]}   LCSC {v[4]}   {v[5]}"
        out.append(f'  (text "{line}" (at 25 {ty + 4 + i * 3.5} 0) (effects (font (size 1.27 1.27)) (justify left))'
                   f' (uuid {uid("t-" + v[0])}))\n')

    out.append('  (sheet_instances (path "/" (page "1")))\n)\n')
    open(OUT, "w").write("".join(out))
    print("wrote", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
