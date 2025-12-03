import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from agent.environment_agent.agent import SuitabilityAgent
from utils.features import FEATURE_SCHEMA, attach_features
from utils.geojson_output import build_output_geojson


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


@app.get("/health", tags=["system"])
def health_check() -> dict:
    """Simple health check endpoint."""
    return {"status": "ok"}


@app.get("/geojson/parcels_env_risk_clipped", tags=["geojson"])
def get_parcels_env_risk_clipped() -> JSONResponse:
    """
    Serve the environmental risk parcels GeoJSON file.
    
    Tries multiple locations:
    1. frontend/public/parcels_env_risk_clipped.geojson
    2. backend/agent/environment_agent/data/outputs/parcels_env_risk_clipped.geojson
    3. Returns sample data if neither exists
    """
    backend_dir = Path(__file__).resolve().parent
    repo_root = backend_dir.parent
    
    # Try frontend public first
    frontend_path = repo_root / "frontend" / "public" / "parcels_env_risk_clipped.geojson"
    # Try backend agent output
    backend_path = backend_dir / "agent" / "environment_agent" / "data" / "outputs" / "parcels_env_risk_clipped.geojson"
    
    geojson_data = None
    for path in [frontend_path, backend_path]:
        if path.exists():
            try:
                with path.open("r", encoding="utf-8") as f:
                    geojson_data = json.load(f)
                return JSONResponse(content=geojson_data)
            except Exception as e:
                import logging
                logging.warning(f"Failed to load {path}: {e}")
                continue
    
    # Return sample data if file doesn't exist
    return JSONResponse(content=_get_sample_env_risk_geojson())


@app.get("/geojson/parcels_unified", tags=["geojson"])
def get_parcels_unified() -> JSONResponse:
    """
    Serve the unified parcels GeoJSON file (environmental + zoning).
    
    Tries:
    1. frontend/public/parcels_unified.geojson
    2. Returns sample data if it doesn't exist
    """
    backend_dir = Path(__file__).resolve().parent
    repo_root = backend_dir.parent
    frontend_path = repo_root / "frontend" / "public" / "parcels_unified.geojson"
    
    if frontend_path.exists():
        try:
            with frontend_path.open("r", encoding="utf-8") as f:
                geojson_data = json.load(f)
            return JSONResponse(content=geojson_data)
        except Exception as e:
            import logging
            logging.warning(f"Failed to load {frontend_path}: {e}")
    
    # Return sample data if file doesn't exist
    return JSONResponse(content=_get_sample_unified_geojson())


def _get_sample_env_risk_geojson() -> Dict[str, Any]:
    """Generate sample environmental risk GeoJSON for development."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "APN": f"SAMPLE-{i:04d}",
                    "xgb_risk_score": 10 + (i * 5) % 90,
                    "rule_risk_score": 8 + (i * 4) % 85,
                    "has_flood": i % 3 == 0,
                    "has_fault": i % 5 == 0,
                    "has_liquefaction": i % 7 == 0,
                    "is_steep": i % 4 == 0,
                    "is_fire_zone": i % 6 == 0,
                    "in_esa": i % 8 == 0,
                    "in_mscp": i % 9 == 0,
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-117.15 + (i * 0.001), 32.7 + (i * 0.001)],
                        [-117.15 + (i * 0.001) + 0.002, 32.7 + (i * 0.001)],
                        [-117.15 + (i * 0.001) + 0.002, 32.7 + (i * 0.001) + 0.002],
                        [-117.15 + (i * 0.001), 32.7 + (i * 0.001) + 0.002],
                        [-117.15 + (i * 0.001), 32.7 + (i * 0.001)]
                    ]]
                }
            }
            for i in range(50)  # 50 sample parcels
        ]
    }


def _get_sample_unified_geojson() -> Dict[str, Any]:
    """Generate sample unified GeoJSON (environmental + zoning) for development."""
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {
                    "APN": f"SAMPLE-{i:04d}",
                    "xgb_risk_score": 10 + (i * 5) % 90,
                    "rule_risk_score": 8 + (i * 4) % 85,
                    "has_flood": i % 3 == 0,
                    "has_fault": i % 5 == 0,
                    "has_liquefaction": i % 7 == 0,
                    "is_steep": i % 4 == 0,
                    "is_fire_zone": i % 6 == 0,
                    "in_esa": i % 8 == 0,
                    "in_mscp": i % 9 == 0,
                    "ZONING_CODE": ["RS", "RM", "CN", "CG", "IG"][i % 5] if i % 3 != 0 else "UNKNOWN",
                    "JURISDICTION": ["San Diego", "Chula Vista", "La Mesa"][i % 3],
                    "MAX_HEIGHT": [35, 45, 60, 80, 100][i % 5],
                    "MIN_LOT_SIZE": [5000, 7200, 10000, 15000][i % 4],
                },
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[
                        [-117.15 + (i * 0.001), 32.7 + (i * 0.001)],
                        [-117.15 + (i * 0.001) + 0.002, 32.7 + (i * 0.001)],
                        [-117.15 + (i * 0.001) + 0.002, 32.7 + (i * 0.001) + 0.002],
                        [-117.15 + (i * 0.001), 32.7 + (i * 0.001) + 0.002],
                        [-117.15 + (i * 0.001), 32.7 + (i * 0.001)]
                    ]]
                }
            }
            for i in range(50)  # 50 sample parcels
        ]
    }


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


@app.post("/rag/zoning/ask", tags=["rag", "zoning"])
def zoning_rag_ask(req: ZoningRagRequest) -> Dict[str, Any]:
    """
    Zoning RAG endpoint.

    Accepts a question, optional APN, and optional parcel context (properties).
    Returns a response with zoning information using RAG (Retrieval-Augmented Generation).

    The system uses ChromaDB to retrieve relevant zoning documents and OpenAI to generate answers.
    Falls back to basic response if RAG is not configured.
    """
    import logging
    logging.basicConfig(level=logging.INFO)
    
    try:
        logging.info(f"Received RAG request: question='{req.question}', apn={req.apn}")
        
        # Try to use RAG service
        try:
            from agent.zoning_agent.rag_service import get_rag_service
            rag_service = get_rag_service()
            
            # Build parcel context from request
            parcel_context = req.context or {}
            if req.apn:
                parcel_context["APN"] = req.apn
            
            # Generate response using RAG
            answer = rag_service.generate_response(req.question, parcel_context)
            
            response = {"answer": answer}
            logging.info(f"Returning RAG response: {len(answer)} characters")
            return response
            
        except ImportError:
            # RAG dependencies not available, use fallback
            logging.warning("RAG service not available, using fallback response")
        ctx = req.context or {}
        zoning = ctx.get("ZONING_CODE") or ctx.get("ZONE_NAME") or "N/A"
        juris = ctx.get("JURISDICTION") or ctx.get("Name") or "N/A"
        gp = ctx.get("GP_LAND_USE") or ctx.get("GP_LU_DESC") or "N/A"
        max_far = ctx.get("MAX_FAR") or ctx.get("MAXFLR") or "N/A"
        max_h = ctx.get("MAX_HEIGHT") or ctx.get("HEIGHT") or "N/A"
        lot = ctx.get("MIN_LOT_SIZE") or ctx.get("LOT") or "N/A"

        answer_lines = [
            f"Question: {req.question}",
        ]
        if req.apn:
            answer_lines.append(f"Parcel APN: {req.apn}")
        answer_lines.extend([
            f"Jurisdiction: {juris}",
            f"Zoning: {zoning}",
            f"General Plan (if available): {gp}",
            f"Max FAR: {max_far}",
            f"Max Height: {max_h}",
            f"Min Lot Size: {lot}",
        ])
        answer_lines.append(
                "\nNote: This is a fallback response. To enable full RAG functionality, install RAG dependencies and configure OpenAI API key."
        )

            response = {"answer": "\n".join(answer_lines)}
            logging.info(f"Returning fallback response: {len(response['answer'])} characters")
            return response
            
    except Exception as e:
        logging.error(f"RAG error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"RAG error: {e}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


