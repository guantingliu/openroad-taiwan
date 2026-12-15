# OpenRoad Taiwan v0.1.0-alpha (pre-release)

> **⚠️ Research prototype: this project is a research prototype and is NOT
> a formal road-construction engineering tool.** Generated geometry, road
> widths, markings, and facility placements are largely estimated or default
> values that have not been field-verified. **Do not use the output as a
> basis for road design, construction, safety assessment, or regulatory
> compliance.** For real projects, engage qualified professionals and follow
> officially approved drawings.

Research prototype for 2D road geometry generation, plan-view editing, Taiwan
traffic-facility components, and 3D construction-geometry (GLB) export.
Licensed under the Apache License 2.0 (see LICENSE); planned GitHub:
guantingliu/openroad-taiwan (not yet published).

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
