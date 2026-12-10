#!/usr/bin/env bash
# Regenerate everything and build JLCPCB-ready fabrication outputs.
#   PY=/usr/bin/python3 tools/make_fab.sh
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}
$PY tools/gen_sch.py
$PY tools/gen_pcb.py
OUT=fab; rm -rf "$OUT"; mkdir -p "$OUT/gerbers"
kicad-cli pcb export gerbers -o "$OUT/gerbers/" \
  -l F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask --no-x2 shunt-board.kicad_pcb
kicad-cli pcb export drill -o "$OUT/gerbers/" --format excellon --drill-origin absolute \
  --excellon-units mm --excellon-separate-th --generate-map --map-format gerberx2 shunt-board.kicad_pcb
(cd "$OUT/gerbers" && zip -q ../shunt-board-gerbers.zip ./*)
kicad-cli pcb export pos -o "$OUT/shunt-board-cpl.csv" --format csv --units mm --side front shunt-board.kicad_pcb
kicad-cli sch export pdf -o "$OUT/shunt-board-schematic.pdf" shunt-board.kicad_sch
$PY tools/make_bom.py "$OUT"
echo "fab outputs in $OUT/"
