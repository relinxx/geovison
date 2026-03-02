# GeoVision

A FastAPI-powered backend with a React/Vite frontend for parcel suitability analysis (environmental risk) and zoning RAG (retrieval-augmented answers from City/County codes). It ingests GIS layers, trains an XGBoost model to produce parcel risk scores, serves suitability, and answers zoning questions via a ChromaDB vector store and OpenAI.

## Quick Start
- Backend (Windows PowerShell):
	- Ensure Python 3.12+ is installed.
	- Set `OPENAI_API_KEY` as a single-line value.
	- Setup and run backend:
		```powershell
		cd backend
		python -m venv venv
		venv\Scripts\activate
		pip install -r requirements.txt
		$env:OPENAI_API_KEY="sk-..."; python -m uvicorn main:app --reload --port 8000
		```
- Frontend:
	- From `frontend/`: `npm install` then `npm run dev`.
	- Visit the dev server URL printed by Vite.

## Project Structure
- `backend/`
	- `main.py`: FastAPI app exposing endpoints:
		- `POST /predict_suitability` — environmental suitability per parcel
		- `POST /rag/zoning/ask` — zoning Q&A via RAG
		- `POST /spatial/generate` — spatial generation (optional agent)
	- `agent/environment_agent/`
		- `main.py` — training pipeline (features → rule label → XGBoost → GeoJSON)
		- `agent.py` — `SuitabilityAgent` loads risk GeoJSON and computes suitability
		- `data/outputs/` — exported `parcels_env_risk*.geojson`, metrics JSON
	- `agent/zoning_agent/`
		- `rag_service.py` — `RagService` for ingest, retrieve, answer
		- `ingest_cli.py` — CLI to ingest PDFs into ChromaDB
		- `src/chroma_db/` — persistent ChromaDB storage
		- `src/data/` — zoning PDFs to ingest
	- `utils/` — feature extraction, GeoJSON merging
- `frontend/` — React/Vite app rendering maps and calling backend APIs

## Environment Variables
- `OPENAI_API_KEY`: Required for embeddings and chat. Must be one line.
- Optional: `CHROMA_TELEMETRY=False` to silence ChromaDB telemetry logs.
- `.env` loading: backend tries `backend/.env`, `backend/agent/zoning_agent/.env`, and current dir.

## Data Flow (Mermaid)
```mermaid
flowchart TD
	D1[Parcels] --> T1
	D2[Hazard Layers] --> T1
	Z1[Zoning PDFs] --> R1

	subgraph Env
		T1[Features + Rule Labels]
		T2[XGBoost Train]
		O1[Risk GeoJSON]
	end
	T1 --> T2 --> O1

	subgraph API
		S1[Suitability API]
		S2[Zoning RAG API]
	end
	O1 --> S1
	R1[Ingest to Chroma] --> S2

	OAI[(OpenAI)]
	OAI --> S2
	OAI --> R1

	FE[Frontend]
	S1 --> FE
	S2 --> FE
	O1 --> FE
```

## Ground Truth & Model
- Training label: `rule_risk_score` (0–100), a weighted sum of hazard flags.
- Features used by XGBoost:
	- Hazard flags: `has_flood`, `has_fault`, `has_liquefaction`, `is_steep`, `is_fire_zone`, `in_esa`, `in_mscp`
	- Geometry: `area_m2`, `perimeter_m`, `centroid_x`, `centroid_y`
- Output: `xgb_risk_score` per parcel (0–100), used by `SuitabilityAgent` to derive suitability scores.
- Zoning RAG has no supervised labels; it retrieves and summarizes regulations.

## Core Data Structures
- Environment:
	- `GeoDataFrame` parcels + hazard layers (metric CRS `EPSG:3857`)
	- Feature/label columns: hazard flags, geometry stats, `rule_risk_score`, `xgb_risk_score`
	- `SuitabilityAgent.risk_data`: `DataFrame` indexed by `APN` → `xgb_risk_score`
- Zoning:
	- `chromadb.PersistentClient` and `Collection` (`zoning_docs`)
	- Chunks: `docs: List[str]`, `metadatas: List[Dict]`, `ids: List[str]`
	- `RetrievedChunk` for retrieval results; optional `OpenAI` client for answers

## Complexity (Big‑O)
- Environment:
	- Feature build: ~ `O(N log N + Σ M_i log M_i)` (spatial joins)
	- Rule labels: `O(N)`
	- XGBoost train: `O(T · N · log N)`; predict: `O(T · N)`
	- Serve load/predict: `O(N)` load, `O(P)` predict for P parcels
- Zoning:
	- Ingest: `O(P + C · E)` per PDF (pages + chunk embeddings)
	- Retrieve: `O(log D + top_k + top_k^2 · d)` (ANN + MMR)
	- Answer: formatting `O(top_k · L)`; OpenAI latency external

## Flags Explained
- `in_esa`: Parcel intersects Environmentally Sensitive Area polygons (regulatory/ecological constraints).
- `in_mscp`: Parcel intersects Multiple Species Conservation Program habitat areas (protected habitats).

## Usage Examples
- Suitability (from frontend): send GeoJSON features to `POST /predict_suitability`; receive suitability scores merged into properties.
- Zoning Q&A:
	- First message: include `apn` and parcel `context` (e.g., `JURISDICTION`, `ZONING_CODE`).
	- Subsequent messages: send only `question` with `session_id` returned by previous call.

## Troubleshooting
- 500 on `/rag/zoning/ask`:
	- Ensure `OPENAI_API_KEY` is set and single-line (`Write-Output $env:OPENAI_API_KEY`).
	- Disable Chroma telemetry noise: `setx CHROMA_TELEMETRY False` (new shell) or `$env:CHROMA_TELEMETRY="False"` for current session.
	- If OpenAI is blocked, RagService falls back only when client is disabled; temporarily set `self._client_openai = None` to test retrieval + deterministic answer.
- GeoJSON risk missing:
	- Re-run env training pipeline in `agent/environment_agent/main.py` to regenerate `parcels_env_risk*.geojson`.

## Development Notes
- Backend auto-loads `.env` from `backend/.env` and `backend/agent/zoning_agent/.env`.
- GPU XGBoost uses `device="cuda"` with `tree_method="hist"` (works on RTX 4050 which is my current model).
- Frontend is Vite/React; replace `allow_origins` in CORS for production security.

