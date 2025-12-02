from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from agent.environment_agent.agent import SuitabilityAgent
from utils.features import FEATURE_SCHEMA, attach_features
from utils.geojson_output import build_output_geojson
from agent.zoning_agent.rag_service import RagService, ChatSessionStore
import os


app = FastAPI(title="GeoVision Backend", version="0.1.0")

# Add CORS middleware to allow frontend requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_agent: Optional[SuitabilityAgent] = None
_rag: Optional[RagService] = None
_chat_sessions = ChatSessionStore()


def get_agent() -> SuitabilityAgent:
    """
    Get or create the SuitabilityAgent instance.
    
    Uses singleton pattern to avoid reloading model on every request.
    
    Raises
    ------
    FileNotFoundError
        If model file does not exist.
    RuntimeError
        If model fails to load.
    """
    global _agent
    if _agent is None:
        # Path is relative to backend directory (where main.py is located)
        backend_dir = Path(__file__).resolve().parent
        # Point to the SanGIS output file
        model_path = backend_dir / "agent" / "environment_agent" / "data" / "outputs" / "parcels_env_risk_clipped.geojson"
        _agent = SuitabilityAgent(model_path=model_path)
    return _agent


class ParcelRequest(BaseModel):
    """
    Incoming request schema for parcel suitability prediction.

    Accepts either:
      1. {"parcels": [...]} - array of GeoJSON Feature dicts (from frontend's geojson.features)
      2. {"geojson": {...}} - full GeoJSON FeatureCollection (alternative format)

    The frontend's ParcelGeoJSONExport.features array is what gets passed as "parcels".
    """

    parcels: List[Any]


class ZoningRagRequest(BaseModel):
    """Request schema for Zoning RAG chat placeholder."""
    question: str
    apn: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None


@app.get("/health", tags=["system"])
def health_check() -> dict:
    """Simple health check endpoint."""
    return {"status": "ok"}


@app.post("/predict_suitability", tags=["suitability"])
def predict_suitability(request: ParcelRequest) -> dict:
    """
    D1 - Backend uses agent to predict suitability scores.
    
    This endpoint:
    1. Accepts parcels (GeoJSON Feature array)
    2. Extracts or generates features (B2)
    3. Calls agent.predict(df) (C5)
    4. Returns scores in GeoJSON format (B4)

    Request:
      POST /predict_suitability
      {
        "parcels": [  # from ParcelGeoJSONExport.features
          {
            "id": "p1",
            "type": "Feature",
            "geometry": {
              "type": "Polygon",
              "coordinates": [[[x1, y1], [x2, y2], ...]]
            },
            "properties": {
              "centroid": {"x": 73.05, "y": 31.42}
            }
          },
          ...
        ]
      }

    Response (GeoJSON FeatureCollection):
      {
        "type": "FeatureCollection",
        "features": [
          {
            "type": "Feature",
            "id": "p1",
            "geometry": {...},  # original geometry preserved
            "properties": {
              "centroid": {...},  # original properties preserved
              "residential": 0.42,  # normalized suitability scores (0-1, sum to 1.0)
              "commercial": 0.21,
              "industrial": 0.15,
              "green": 0.22
            }
          },
          ...
        ]
      }
    """
    try:
        # Step 1: Accept parcels (already in request.parcels)
        if not request.parcels:
            raise HTTPException(status_code=400, detail="No parcels provided")

        # Log request for debugging
        import logging
        logging.info(f"Received {len(request.parcels)} parcels for prediction")

        # Step 2: Extract or generate features (B2)
        features_df = attach_features(request.parcels)
        
        if features_df.empty:
            raise HTTPException(
                status_code=400, detail="Failed to extract features from parcels"
            )

        # Ensure we have all required schema features
        # Only include columns that exist in both the DataFrame and schema
        schema_keys = [k for k in FEATURE_SCHEMA.keys() if k in features_df.columns]
        if not schema_keys:
            raise HTTPException(
                status_code=400,
                detail=f"No matching features found. Expected: {list(FEATURE_SCHEMA.keys())}",
            )

        # Prepare DataFrame with parcel_id and features
        ordered_df = features_df[["parcel_id"] + schema_keys]

        # Step 3: Call agent.predict(df) (C5)
        agent = get_agent()
        results_df = agent.predict(ordered_df)

        # Step 4: Return scores (convert DataFrame to list of dicts for GeoJSON builder)
        predictions = results_df.to_dict(orient="records")

        # Build GeoJSON output with scores merged into properties (B4)
        output_geojson = build_output_geojson(request.parcels, predictions)

        return output_geojson

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except ValueError as e:
        # Handle validation errors
        import logging
        logging.error(f"Validation error: {e}", exc_info=True)
        raise HTTPException(status_code=400, detail=f"Validation error: {str(e)}")
    except Exception as e:
        # Handle unexpected errors
        import logging
        logging.error(f"Internal server error: {e}", exc_info=True)
        raise HTTPException(
            status_code=500, detail=f"Internal server error: {str(e)}"
        )


@app.on_event("startup")
def _init_rag() -> None:
    global _rag
    # Where to persist Chroma
    backend_dir = Path(__file__).resolve().parent
    persist = backend_dir / "agent" / "zoning_agent" / "src" / "chroma_db"
    _rag = RagService(persist_dir=persist)
    # Ingest PDFs from src/data if collection is empty
    data_dir = backend_dir / "agent" / "zoning_agent" / "src" / "data"
    try:
        # Only ingest if empty to avoid duplicate work
        if _rag.collection.count() == 0:
            _rag.ingest_dir(data_dir)
    except Exception:
        pass


@app.post("/rag/zoning/ask", tags=["rag", "zoning"])
def zoning_rag_ask(req: ZoningRagRequest) -> Dict[str, Any]:
    """
    Zoning RAG endpoint with persistent Chroma and session-scoped parcel context.

    Behavior:
    - First message after selecting a parcel: send `apn` and `context` once.
    - Subsequent messages: omit `apn/context`; backend remembers via `session_id`.
    - If `apn` is provided later and changes, we update the session parcel context.
    """
    try:
        if _rag is None:
            raise HTTPException(status_code=500, detail="RAG service not initialized")

        # Manage chat session
        sid = _chat_sessions.ensure(req.session_id)
        if req.apn and req.context is not None:
            # Update parcel selection for this session (first prompt after select/change)
            _chat_sessions.set_parcel(sid, req.apn, req.context)
        apn, parcel_ctx = _chat_sessions.get_parcel(sid)

        # Construct retrieval query using question + parcel hints
        constructed = _rag.construct_query(req.question, parcel_ctx)
        retrieved = _rag.retrieve(constructed, top_k=6, mmr=True)

        # Generate answer with parcel context + retrieved chunks
        answer = _rag.answer(req.question, parcel_ctx, retrieved)

        # Minimal citations
        citations = [
            {
                "source": r.metadata.get("source"),
                "start_page": r.metadata.get("start_page"),
                "end_page": r.metadata.get("end_page"),
            }
            for r in retrieved[:6]
        ]

        return {"answer": answer, "session_id": sid, "apn": apn, "citations": citations}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG error: {e}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


