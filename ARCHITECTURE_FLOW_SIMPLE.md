# GeoVision - Simplified Architecture Flow

## Quick Overview Diagram

```
                    ┌─────────────────────────────────┐
                    │         USER INTERFACE           │
                    │    (React Frontend - Browser)    │
                    │                                  │
                    │  • Map Visualization             │
                    │  • Parcel Selection              │
                    │  • Zoning Chat                   │
                    │  • Suitability Display           │
                    └──────────────┬───────────────────┘
                                   │
                                   │ HTTP/REST API
                                   │ (JSON/GeoJSON)
                                   ▼
                    ┌─────────────────────────────────┐
                    │      FASTAPI BACKEND            │
                    │      (Python Server)             │
                    │                                  │
                    │  • /predict_suitability         │
                    │  • /rag/zoning/ask              │
                    │  • /spatial/generate            │
                    │  • /orchestrator/plan           │
                    └─────┬───────┬───────┬───────────┘
                          │       │       │
        ┌─────────────────┘       │       └─────────────────┐
        │                         │                         │
        ▼                         ▼                         ▼
┌──────────────┐        ┌──────────────┐        ┌──────────────┐
│ Environment  │        │   Zoning     │        │   Spatial    │
│   Agent      │        │   Agent      │        │   Agent      │
│              │        │   (RAG)      │        │              │
│ • Risk       │        │              │        │ • Subdivision│
│   Scores     │        │ • ChromaDB   │        │ • Buffers    │
│ • Suitability│        │ • OpenAI GPT │        │ • Voronoi    │
│   Prediction │        │ • Citations  │        │ • Grid       │
└──────────────┘        └──────────────┘        └──────────────┘
        │                         │                         │
        └─────────────────────────┼─────────────────────────┘
                                   │
                                   ▼
                    ┌─────────────────────────────────┐
                    │      DATA LAYER                 │
                    │                                  │
                    │  • Pre-computed Risk Scores     │
                    │  • Zoning PDF Embeddings        │
                    │  • GeoJSON Parcel Data          │
                    └─────────────────────────────────┘
```

## Three Main User Flows

### Flow 1: Suitability Analysis
```
User selects parcels
    ↓
Frontend sends GeoJSON → Backend
    ↓
Extract features (coordinates, soil, AQI)
    ↓
Environment Agent: Lookup risk scores
    ↓
Convert risk → suitability scores
    ↓
Return GeoJSON with scores
    ↓
Frontend colors map by suitability
```

### Flow 2: Zoning Questions
```
User selects parcel + asks question
    ↓
Frontend sends: question + parcel context
    ↓
Zoning Agent: Construct enhanced query
    ↓
ChromaDB: Vector search for relevant regulations
    ↓
OpenAI GPT: Generate answer with citations
    ↓
Frontend displays answer in chat
```

### Flow 3: Spatial Generation
```
User selects parcels + generation type
    ↓
Frontend sends: parcels + parameters
    ↓
Spatial Agent: Geometric operations
    ↓
Generate new GeoJSON (subdivisions/buffers)
    ↓
Frontend displays overlays on map
```

## Agent Responsibilities

| Agent | Input | Processing | Output |
|-------|-------|------------|--------|
| **Environment** | Parcels (GeoJSON) | Lookup pre-computed risk scores | Suitability scores (0-1) |
| **Zoning (RAG)** | Question + Parcel context | Vector search → GPT generation | Answer + citations |
| **Spatial** | Parcels + type + params | Geometric operations (GeoPandas) | New GeoJSON geometries |
| **Orchestrator** | Goal + parameters | Plan workflow → Coordinate agents | Multi-step job results |

## Technology Stack

```
Frontend:  React + TypeScript + Leaflet + Tailwind
Backend:   FastAPI + Python
ML:        XGBoost (pre-trained)
Vector DB: ChromaDB
LLM:       OpenAI GPT-4o-mini
Spatial:   GeoPandas + Shapely
Format:    GeoJSON
```

