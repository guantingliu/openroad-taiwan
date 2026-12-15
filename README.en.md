# OpenRoad Taiwan v0.1.0-alpha

> **⚠️ Research prototype: this project is a research prototype and is NOT
> a formal road-construction engineering tool.** Generated geometry, road
> widths, markings, and facility placements are largely estimated or default
> values that have not been field-verified. **Do not use the output as a
> basis for road design, construction, safety assessment, or regulatory
> compliance.** For real projects, engage qualified professionals and follow
> officially approved drawings.

**Turn road centerlines into editable 2D plan geometry and 3D models.**
A research prototype for 2D road geometry generation, plan-view editing,
parameterized Taiwan traffic markings and pedestrian-safety facilities, and
3D construction-geometry (GLB) export. Kaohsiung is the first research
validation city. The goal: real-scale, reproducibly generated road networks
for city digital twins, traffic simulation, and game worlds — not one-off
hand-drawn models. Licensed under the Apache License 2.0 (see LICENSE);
GitHub: https://github.com/guantingliu/openroad-taiwan

![Synthetic demo junction](docs/demo-junction.svg)

The fictional junction above (no real map data) is generated from
parameters: two-way roads, median, crosswalks, stop lines, refuge island,
bollards, and sidewalks. Open `examples/preview.html` for the interactive
2D editor and `examples/components.html` for the component catalog.

## Capabilities
- **2D generation**: centerlines to fused pavement, junction fillets, median
  openings at crossings, true geometric clipping to the construction area,
  true boundary intersection points
- **Taiwan markings/facilities, parameterized**: component library inventoried
  from Taiwan's traffic sign/marking/signal regulations — channelization,
  red/yellow curb lines, parking bays, coordinated crosswalks/stop
  lines/waiting zones; bollards, refuge islands, curb extensions, and ramps
  with independent IDs
- **3D export**: per-component GLB (holes preserved, correct normals/winding,
  closed meshes, markings/parking/facilities following surface elevation)
  plus GeoJSON/JSON, with an independent verifier
- **Confidence labeling**: width/elevation sources graded, estimates flagged
  `estimated`, existing conditions kept separate from improvement proposals,
  manual overrides locked against regeneration

## Architecture and roadmap
See docs/ARCHITECTURE-ROADMAP.md (pipeline architecture, editor sync,
arterial batch expansion, light-rail layer interface, government transport
data integration after license confirmation, 3D render verification).
Development went through four independent review rounds (R1-R4;
docs/TEST-REPORT*.md). Contributions: see CONTRIBUTING.md.

## Install (Python 3.11+)
```bash
# Linux / macOS
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```
```powershell
# Windows PowerShell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## One-command synthetic demo
Roads -> markings -> pedestrian-safety facilities -> GLB -> independent
verification -> preview/component pages, using fully fictional synthetic roads:
```bash
python src/demo_pipeline.py --out-dir examples
```

## Tests
```bash
pip install pytest
python -m pytest tests/ -q
```
Covers hole preservation, construction clipping, normals/winding, facility
generation, GLB regression, and the end-to-end demo. GitHub Actions
(`.github/workflows/ci.yml`, free tier) runs the same suite on Ubuntu/Windows.

The public demo is fully synthetic. Real OpenStreetMap input requires ODbL
attribution (© OpenStreetMap contributors). Widths are largely
estimated/default low-confidence values, not construction-grade.
This project's own code and synthetic demo data are licensed under the
Apache License 2.0, Copyright 2026 guantingliu; see LICENSE for the full
text. Third-party code and data remain under their own licenses.
See also THIRD_PARTY.md, KNOWN_ISSUES.md,
and docs/ for the R1-R4 review history.
