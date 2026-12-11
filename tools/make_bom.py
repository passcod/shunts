"""Write one JLCPCB-style BOM per shunt variant, plus a parts list."""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from design import COMPONENTS, VARIANTS  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else "fab"
parts = [c for c in COMPONENTS
         if c["ref"] != "R1" and not c["ref"].startswith("H") and c.get("bom") is not False]
for key, val, scale, imax, lcsc, mpn in VARIANTS:
    with open(os.path.join(out, f"bom-{key}.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC", "MPN"])
        w.writerow([f"{val} shunt ({scale}, {imax} max)", "R1", "2512 (Kelvin, position A)", lcsc, mpn])
        for c in parts:
            w.writerow([c["value"], c["ref"], c["fp"][1], c["fields"].get("LCSC", ""), c["fields"].get("MPN", "")])
print("wrote BOMs for", ", ".join(v[0] for v in VARIANTS))
