# Spatial Synthesis Engine (Layout Generator)

This package generates deterministic, GIS-ready physical layout layers (roads, blocks, plots, buildings, green, networks, density) from an existing land-use plan produced by the Spatial Agent.

## Determinism

A layout run is deterministic given:
- `job_id`
- `plan_id`
- `ruleset` (default: `deterministic-v1`)
- `seed` (optional explicit override)
- `GEOVISION_LAYOUT_GLOBAL_SEED` (environment variable)

If `seed` is not provided, the engine derives it via SHA-256 from:

`job_id|plan_id|ruleset|GEOVISION_LAYOUT_GLOBAL_SEED`

All outputs are written using stable JSON encoding to support bytewise deterministic artifacts.

## Storage

Layouts are stored under:

`backend/outputs/{job_id}/layouts/{plan_id}/`

Files:
- `roads.geojson`
- `blocks.geojson`
- `plots.geojson`
- `buildings.geojson`
- `green.geojson`
- `networks.geojson`
- `density.geojson`
- `layout_meta.json`

## API

- `POST /spatial/layout/{job_id}/{plan_id}`
  - Optional body: `{ "ruleset": "deterministic-v1", "seed": 123, "source_crs": "EPSG:4326", "params": {...} }`
- `GET /spatial/layout/status/{layout_job_id}`
- `GET /spatial/layout/{job_id}/{plan_id}`
- `WS /spatial/layout/ws/{layout_job_id}`

## Benchmark

Run a synthetic benchmark:

`python -m spatial.synthesis.benchmarks.run_benchmark --n 1024`
