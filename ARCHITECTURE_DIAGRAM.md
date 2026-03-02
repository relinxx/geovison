# GeoVision - High-Level Architecture Flow

## System Overview

GeoVision is an AI-powered land-use planning system that combines environmental risk assessment, zoning regulation analysis, and spatial data generation to help urban planners make informed decisions.

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           FRONTEND LAYER                                     │
│                         (React + TypeScript)                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐         │
│  │   User Interface │  │   Map Component   │  │  Chat Interface   │         │
│  │   (HomePage)     │  │   (ParcelMap)     │  │  (ZoningChat)     │         │
│  └────────┬─────────┘  └────────┬─────────┘  └────────┬─────────┘         │
│           │                      │                      │                    │
│           └──────────────────────┼──────────────────────┘                    │
│                                  │                                            │
│                          ┌───────▼────────┐                                  │
│                          │  API Client    │                                  │
│                          │  (api.ts)      │                                  │
│                          └───────┬────────┘                                  │
│                                  │                                            │
└──────────────────────────────────┼──────────────────────────────────────────┘
                                   │
                                   │ HTTP/REST API
                                   │
┌──────────────────────────────────▼──────────────────────────────────────────┐
│                           BACKEND LAYER                                       │
│                         (FastAPI + Python)                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    FastAPI Main Server (main.py)                      │   │
│  │                                                                       │   │
│  │  Endpoints:                                                           │   │
│  │  • POST /predict_suitability    → Environment Agent                  │   │
│  │  • POST /rag/zoning/ask         → Zoning Agent (RAG)                 │   │
│  │  • POST /spatial/generate       → Spatial Agent                      │   │
│  │  • POST /orchestrator/plan      → Orchestrator Agent                  │   │
│  │  • GET  /orchestrator/status    → Job Status                          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                  │                                            │
│           ┌──────────────────────┼──────────────────────┐                    │
│           │                      │                      │                    │
│           ▼                      ▼                      ▼                    │
│  ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐             │
│  │ Environment    │   │ Zoning Agent    │   │ Spatial Agent   │             │
│  │ Agent          │   │ (RAG Service)   │   │                 │             │
│  └─────────────────┘   └─────────────────┘   └─────────────────┘             │
│           │                      │                      │                    │
│           │                      │                      │                    │
└───────────┼──────────────────────┼──────────────────────┼────────────────────┘
            │                      │                      │
            ▼                      ▼                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           DATA & MODEL LAYER                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                               │
│  ┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐           │
│  │ Pre-computed    │  │ ChromaDB         │  │ GeoJSON Data      │           │
│  │ Risk Scores     │  │ (Vector Store)   │  │ (Parcels)        │           │
│  │ (GeoJSON)       │  │                  │  │                  │           │
│  │                 │  │ • Zoning PDFs    │  │ • Parcel          │           │
│  │ • XGBoost       │  │   embeddings     │  │   geometries      │           │
│  │   predictions   │  │ • OpenAI          │  │ • Properties      │           │
│  │ • Rule-based    │  │   embeddings     │  │ • Metadata        │           │
│  │   fallback      │  │ • Metadata       │  │                  │           │
│  └──────────────────┘  └──────────────────┘  └──────────────────┘           │
│                                                                               │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Interaction Flow

### 1. Suitability Prediction Flow

```
┌─────────────┐
│   User      │
│  (Frontend) │
└──────┬──────┘
       │
       │ 1. Selects parcels on map
       │    (GeoJSON Features)
       ▼
┌─────────────────────────────────────┐
│  Frontend: ParcelMap Component     │
│  • Loads parcels from GeoJSON      │
│  • User clicks to select parcels   │
└──────┬──────────────────────────────┘
       │
       │ 2. POST /predict_suitability
       │    { parcels: [...] }
       ▼
┌─────────────────────────────────────┐
│  Backend: main.py                   │
│  • Receives GeoJSON parcels         │
│  • Calls attach_features()          │
└──────┬──────────────────────────────┘
       │
       │ 3. Extract/Generate Features
       ▼
┌─────────────────────────────────────┐
│  utils/features.py                  │
│  • Extract centroid (lon, lat)      │
│  • Get planning params or generate  │
│    (soil_sand_pct, aqi_mean, etc.) │
└──────┬──────────────────────────────┘
       │
       │ 4. DataFrame with features
       ▼
┌─────────────────────────────────────┐
│  Environment Agent                  │
│  (agent/environment_agent/agent.py) │
│  • Loads pre-computed risk scores   │
│  • Maps APN → risk_score            │
│  • Converts risk to suitability:     │
│    - residential (0.8 - risk)       │
│    - commercial (0.7 - 0.8*risk)    │
│    - industrial (0.6 - 0.5*risk)   │
│    - green (0.2 + risk)             │
└──────┬──────────────────────────────┘
       │
       │ 5. Predictions DataFrame
       ▼
┌─────────────────────────────────────┐
│  utils/geojson_output.py            │
│  • Merge scores into GeoJSON        │
│  • Preserve original geometry        │
└──────┬──────────────────────────────┘
       │
       │ 6. GeoJSON FeatureCollection
       │    with scores in properties
       ▼
┌─────────────────────────────────────┐
│  Frontend: ParcelMap                │
│  • Receives scored GeoJSON         │
│  • Colors parcels by suitability  │
│  • Updates map visualization        │
└─────────────────────────────────────┘
```

### 2. Zoning RAG Chat Flow

```
┌─────────────┐
│   User      │
│  (Frontend) │
└──────┬──────┘
       │
       │ 1. Selects parcel + asks question
       │    "What are the height restrictions?"
       ▼
┌─────────────────────────────────────┐
│  Frontend: ZoningChatPanel          │
│  • Builds payload:                  │
│    - question                       │
│    - apn (parcel ID)                │
│    - context (parcel properties)    │
│    - session_id (if exists)         │
└──────┬──────────────────────────────┘
       │
       │ 2. POST /rag/zoning/ask
       ▼
┌─────────────────────────────────────┐
│  Backend: main.py                   │
│  • Manages chat session             │
│  • Stores parcel context            │
└──────┬──────────────────────────────┘
       │
       │ 3. Construct query with context
       ▼
┌─────────────────────────────────────┐
│  Zoning Agent: RagService           │
│  • construct_query()                │
│    - Adds jurisdiction hints        │
│    - Adds zone code hints           │
│    - Enhances question              │
└──────┬──────────────────────────────┘
       │
       │ 4. Retrieve relevant chunks
       ▼
┌─────────────────────────────────────┐
│  ChromaDB Vector Store              │
│  • Query with embeddings            │
│  • Filter by jurisdiction           │
│  • Filter by zone category          │
│  • MMR reranking for diversity     │
│  • Returns top-k chunks             │
└──────┬──────────────────────────────┘
       │
       │ 5. Retrieved chunks + context
       ▼
┌─────────────────────────────────────┐
│  OpenAI GPT-4o-mini                 │
│  • System prompt with jurisdiction │
│  • Parcel context                   │
│  • Retrieved regulations            │
│  • Generates answer with citations  │
└──────┬──────────────────────────────┘
       │
       │ 6. Answer + citations
       ▼
┌─────────────────────────────────────┐
│  Frontend: ZoningChatPanel          │
│  • Displays answer                  │
│  • Shows citations                  │
│  • Maintains conversation history   │
└─────────────────────────────────────┘
```

### 3. Spatial Generation Flow

```
┌─────────────┐
│   User      │
│  (Frontend) │
└──────┬──────┘
       │
       │ 1. Selects parcels + generation type
       │    (subdivision, buffer, voronoi, grid)
       ▼
┌─────────────────────────────────────┐
│  Frontend: API Client               │
│  • POST /spatial/generate           │
│    {                                │
│      parcels: [...],               │
│      generation_type: "...",        │
│      parameters: {...}              │
│    }                                │
└──────┬──────────────────────────────┘
       │
       │ 2. Request to backend
       ▼
┌─────────────────────────────────────┐
│  Backend: main.py                   │
│  • Receives request                 │
│  • Calls SpatialAgent.generate()    │
└──────┬──────────────────────────────┘
       │
       │ 3. Generate spatial data
       ▼
┌─────────────────────────────────────┐
│  Spatial Agent                      │
│  (agent/spatial_agent/agent.py)    │
│                                     │
│  Generation Types:                  │
│  • parcel_subdivision:              │
│    - Grid-based subdivision         │
│    - Target area constraints        │
│  • buffer_zones:                    │
│    - Create buffer polygons         │
│    - Distance-based                 │
│  • voronoi:                         │
│    - Voronoi diagrams from centroids│
│  • grid:                            │
│    - Grid overlay cells             │
│                                     │
│  Uses:                              │
│  • GeoPandas for geometry ops       │
│  • Shapely for spatial operations   │
│  • CRS transformations (4326↔3857)  │
└──────┬──────────────────────────────┘
       │
       │ 4. New GeoJSON FeatureCollection
       ▼
┌─────────────────────────────────────┐
│  Frontend: Map                      │
│  • Displays generated geometries     │
│  • Overlays on existing parcels     │
└─────────────────────────────────────┘
```

### 4. Orchestrator Multi-Agent Workflow

```
┌─────────────┐
│   User      │
│  (Frontend) │
└──────┬──────┘
       │
       │ 1. Request workflow
       │    POST /orchestrator/plan
       │    { goal: "full_analysis", ... }
       ▼
┌─────────────────────────────────────┐
│  Orchestrator Agent                 │
│  (agent/orchestrator_agent/...)     │
│                                     │
│  • Plans multi-step workflow        │
│  • Creates JobPlan with steps:      │
│    1. env_suitability (env agent)   │
│    2. zoning_check (zoning agent)   │
│    3. spatial_generate (spatial)   │
│  • Manages dependencies             │
│  • Tracks step status               │
└──────┬──────────────────────────────┘
       │
       │ 2. Execute steps (in order)
       │
       ├──────────────────────────────┐
       │                              │
       ▼                              ▼
┌─────────────────┐         ┌─────────────────┐
│ Step 1:          │         │ Step 2:          │
│ Environment      │────────▶│ Zoning           │
│ Agent            │ depends │ Agent            │
│ • Predict        │         │ • RAG query      │
│   suitability    │         │   regulations    │
└─────────────────┘         └─────────────────┘
       │                              │
       └──────────────┬───────────────┘
                      │
                      ▼
            ┌─────────────────┐
            │ Step 3:          │
            │ Spatial Agent    │
            │ • Generate       │
            │   overlays       │
            └─────────────────┘
                      │
                      ▼
            ┌─────────────────┐
            │ Combined Results │
            │ • Suitability    │
            │ • Zoning info    │
            │ • Spatial data   │
            └─────────────────┘
```

---

## Data Models

### Parcel GeoJSON Structure
```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "id": "4042700100",
      "geometry": {
        "type": "Polygon",
        "coordinates": [[[lon, lat], ...]]
      },
      "properties": {
        "APN": "4042700100",
        "centroid": {"x": -117.0, "y": 32.8},
        "ZONING_CODE": "RS-1-7",
        "JURISDICTION": "City of San Diego",
        "xgb_risk_score": 45.2,
        "residential": 0.35,
        "commercial": 0.34,
        "industrial": 0.43,
        "green": 0.65,
        "environmental_risk": 0.452
      }
    }
  ]
}
```

### Agent Communication Patterns

```
┌─────────────────────────────────────────────────────────────┐
│                    Agent Responsibilities                    │
├─────────────────────────────────────────────────────────────┤
│                                                               │
│  Environment Agent:                                           │
│  • Input:  Parcels (GeoJSON) + Features                      │
│  • Process: Lookup pre-computed risk scores                  │
│  • Output: Suitability scores (residential, commercial, etc.) │
│                                                               │
│  Zoning Agent (RAG):                                          │
│  • Input:  Question + Parcel Context                          │
│  • Process: Vector search → GPT generation                    │
│  • Output: Answer with citations                              │
│                                                               │
│  Spatial Agent:                                               │
│  • Input:  Parcels + Generation Type + Parameters              │
│  • Process: Geometric operations (subdivision, buffers, etc.) │
│  • Output: New GeoJSON geometries                            │
│                                                               │
│  Orchestrator Agent:                                          │
│  • Input:  Goal + Parameters                                  │
│  • Process: Plan workflow → Coordinate agents                 │
│  • Output: Job plan with step results                         │
│                                                               │
└─────────────────────────────────────────────────────────────┘
```

---

## Technology Stack

### Frontend
- **Framework**: React 18 + TypeScript
- **Build Tool**: Vite
- **Map Library**: Leaflet + React-Leaflet
- **UI Components**: shadcn/ui + Radix UI
- **Styling**: Tailwind CSS
- **State Management**: React Hooks

### Backend
- **Framework**: FastAPI (Python)
- **ML Model**: XGBoost (pre-trained)
- **Vector DB**: ChromaDB
- **LLM**: OpenAI GPT-4o-mini
- **Spatial Processing**: GeoPandas + Shapely
- **Data Format**: GeoJSON

### Data Storage
- **Risk Scores**: Pre-computed GeoJSON files
- **Zoning Documents**: PDFs → ChromaDB embeddings
- **Parcels**: GeoJSON FeatureCollections

---

## Key Design Patterns

1. **Agent Pattern**: Each agent is a specialized service with a single responsibility
2. **Orchestrator Pattern**: Coordinates multiple agents for complex workflows
3. **RAG Pattern**: Retrieval-Augmented Generation for zoning regulations
4. **Singleton Pattern**: Agents are initialized once and reused (e.g., `get_agent()`)
5. **Session Management**: Chat sessions maintain parcel context across messages

---

## Data Flow Summary

```
User Action → Frontend Component → API Client → FastAPI Endpoint
    ↓
Agent Processing (Environment/Zoning/Spatial/Orchestrator)
    ↓
Data Processing (Feature extraction, Vector search, Geometry ops)
    ↓
Model/Service (XGBoost lookup, ChromaDB, OpenAI GPT)
    ↓
Response Assembly (GeoJSON with scores, Answer with citations)
    ↓
Frontend Visualization (Map coloring, Chat display)
```

---

## File Structure Overview

```
geovison/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── map/          # Map visualization
│   │   │   ├── chat/        # Zoning chat interface
│   │   │   └── sidebar/     # Parcel info panels
│   │   ├── pages/           # Page components
│   │   ├── utils/           # API client, GeoJSON utils
│   │   └── types/           # TypeScript definitions
│   └── package.json
│
├── backend/
│   ├── agent/
│   │   ├── environment_agent/   # Suitability predictions
│   │   ├── zoning_agent/        # RAG service
│   │   ├── spatial_agent/        # Geometry generation
│   │   └── orchestrator_agent/   # Workflow coordination
│   ├── utils/
│   │   ├── features.py          # Feature extraction
│   │   └── geojson_output.py    # GeoJSON assembly
│   ├── main.py                  # FastAPI server
│   └── requirements.txt
│
└── documentation/
```

---

This architecture enables:
- **Modularity**: Each agent is independent and testable
- **Scalability**: Agents can be deployed separately
- **Extensibility**: New agents can be added easily
- **User Experience**: Real-time map updates and conversational zoning queries
- **Data Integrity**: Consistent GeoJSON format throughout the stack

