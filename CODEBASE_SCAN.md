# GeoVision Codebase Scan - Comprehensive Analysis

## Executive Summary

**GeoVision** is an AI-powered GIS dashboard for land-use planning that combines:
- **Frontend**: React + TypeScript + Vite + Leaflet maps
- **Backend**: FastAPI + Python agents (Environmental & Zoning)
- **Data Flow**: GeoJSON-based parcel data with suitability scoring

---

## Frontend Architecture

### Technology Stack
- **Framework**: React 18.3.1 with TypeScript
- **Build Tool**: Vite 6.3.5
- **Styling**: Tailwind CSS v4
- **UI Components**: shadcn/ui (48 components) + Radix UI primitives
- **Maps**: react-leaflet 4.2.1 + leaflet 1.9.4
- **State Management**: React Hooks (useState, useEffect, custom hooks)
- **Charts**: Recharts 2.15.2
- **Animations**: Framer Motion
- **Notifications**: Sonner 2.0.3

### Project Structure

```
frontend/src/
├── App.tsx                    # Root component, view routing
├── main.tsx                   # Entry point
├── index.css                  # Global styles
│
├── pages/                     # Page components
│   ├── HomePage.tsx          # Main dashboard with ParcelMap
│   ├── LayersPage.tsx        # Unified layers view + Zoning Chat
│   └── PlaceholderPage.tsx   # Placeholder for future views
│
├── layouts/                   # Layout components
│   ├── MainLayout.tsx        # App shell with Sidebar
│   └── DashboardLayout.tsx  # Dashboard with MetricsPanel
│
├── components/
│   ├── map/                  # Map-related components
│   │   ├── ParcelMap.tsx     # ⭐ Main Leaflet map with GeoJSON
│   │   ├── MapCanvas.tsx     # Canvas-based zone visualization
│   │   ├── MapPanel.tsx      # Map container
│   │   ├── MapControls.tsx  # Zoom/pan controls
│   │   └── MapLegend.tsx     # Map legend
│   │
│   ├── chat/                 # Chat components
│   │   └── ZoningChatPanel.tsx # RAG-based zoning Q&A
│   │
│   ├── panels/               # Dashboard panels
│   │   ├── MetricsPanel.tsx  # KPI metrics display
│   │   └── ToolsPanel.tsx    # Layer toggles & agent selection
│   │
│   ├── navigation/           # Navigation components
│   │   ├── Sidebar.tsx       # Main navigation sidebar
│   │   └── StatusBar.tsx     # Bottom status bar
│   │
│   ├── cards/                # Card components
│   │   └── MetricCard.tsx    # Individual metric display
│   │
│   ├── ui/                   # 48 shadcn/ui components
│   │   └── [accordion, alert, button, ...]
│   │
│   ├── ParcelGenerator.tsx   # Parcel generation (legacy SVG-based)
│   ├── ParcelMap.tsx         # ⭐ Main map component (Leaflet)
│   ├── ParcelSelection.tsx   # Parcel selection logic
│   ├── ParcelColoring.tsx    # Color mapping for parcels
│   ├── ParcelHoverTooltip.tsx # Hover tooltips
│   ├── SuitabilityLegend.tsx # Suitability score legend
│   └── AgentDetailPanel.tsx  # Agent detail modal
│
├── hooks/                     # Custom React hooks
│   ├── useSimulation.ts      # Simulation state & logic
│   └── useMapControls.ts     # Map controls state
│
├── utils/                     # Utility functions
│   ├── api.ts                # ⭐ API client (FastAPI communication)
│   ├── geojson.ts            # GeoJSON conversion utilities
│   └── simulation.ts         # Simulation update logic
│
├── types/                     # TypeScript type definitions
│   └── index.ts              # All type definitions
│
└── config/                    # Configuration
    └── constants.ts           # App constants & config
```

### Key Frontend Components

#### 1. **App.tsx** (Root)
- Manages view routing (home, layers, agents, constraints, settings)
- State: `activeView`, `selectedAgent`, `parcels`, `selectedParcels`
- Uses `useSimulation` and `useMapControls` hooks
- Renders `MainLayout` with conditional page rendering

#### 2. **HomePage.tsx**
- Displays `ParcelMap` with environmental risk visualization
- Uses `/parcels_env_risk_clipped.geojson`
- Shows selected parcel details (APN, risk scores, hazards)
- Manages `suitabilityScores` state (Map<string, ParcelSuitabilityScores>)

#### 3. **LayersPage.tsx**
- Dual-tab interface: Map | Zoning Chat
- Map tab: `ParcelMap` with `/parcels_unified.geojson` (env + zoning)
- Chat tab: `ZoningChatPanel` for RAG-based zoning questions
- Filters parcels by `ZONING_CODE` (excludes empty/UNKNOWN)

#### 4. **ParcelMap.tsx** ⭐ (Critical Component)
- **Library**: react-leaflet (MapContainer, TileLayer, GeoJSON)
- **Features**:
  - Loads GeoJSON from static files or backend API (fallback)
  - Color-codes parcels by `environmental_risk` score
  - Click handlers for parcel selection
  - Filtering by zoning codes
  - Loading/error states
- **Data Flow**:
  1. Tries static file: `/parcels_env_risk_clipped.geojson` or `/parcels_unified.geojson`
  2. Falls back to: `http://localhost:8000/geojson/parcels_env_risk_clipped` or `/parcels_unified`
  3. Backend returns sample data if files don't exist

#### 5. **ZoningChatPanel.tsx**
- RAG-based chat interface for zoning questions
- Calls `apiClient.zoningRagAsk()` → `/rag/zoning/ask`
- Sends selected parcel APN and properties as context
- Currently uses placeholder backend response

#### 6. **api.ts** (API Client)
- Base URL: `http://localhost:8000` (configurable via `VITE_API_URL`)
- **Implemented Endpoints**:
  - `POST /predict_suitability` - Get suitability scores for parcels
  - `POST /rag/zoning/ask` - Zoning RAG questions
- **TODO Endpoints** (stubbed):
  - `GET /metrics`
  - `GET /zones`
  - `POST /optimize`
  - `POST /agents/zoning`
  - `POST /agents/environmental`
  - `POST /agents/population`

### Data Types (types/index.ts)

```typescript
// Core Types
- ViewType: 'home' | 'layers' | 'agents' | 'constraints' | 'settings'
- ZoneType: 'residential' | 'commercial' | 'industrial' | 'mixed' | 'green'
- LandUseAssignment: 'residential' | 'commercial' | 'industrial' | 'green'

// Data Structures
- Metrics: { population, traffic, zoning, environmental, greenArea }
- Parcel: { id, polygon, centroid, planningParams? }
- ParcelSuitabilityScores: { residential, commercial, industrial, green, environmental_risk? }
- ParcelGeoJSONExport: GeoJSON FeatureCollection with parcel features
- LandUseZone: { id, type, x, y, width, height, population?, compliance }
```

---

## Backend Architecture

### Technology Stack
- **Framework**: FastAPI (Python)
- **Agents**: 
  - Environment Agent (XGBoost-based risk scoring)
  - Zoning Agent (Spatial joins + RAG placeholder)
- **Data Processing**: GeoPandas, Pandas, scikit-learn
- **Dependencies**: Poetry for dependency management

### Project Structure

```
backend/
├── main.py                    # ⭐ FastAPI application entry point
├── pyproject.toml            # Poetry dependencies
│
├── agent/
│   ├── environment_agent/
│   │   ├── agent.py          # ⭐ SuitabilityAgent class
│   │   ├── main.py           # Pipeline: hazard analysis → XGBoost → GeoJSON export
│   │   └── models/           # Trained models
│   │       ├── preprocess.pkl
│   │       └── suitability_model.pkl
│   │
│   └── zoning_agent/
│       ├── main.py           # ⭐ Zoning assignment pipeline
│       ├── merge_outputs.py  # Merge env + zoning GeoJSON
│       ├── zoning_lookup.py  # Zoning lookup utilities
│       └── src/
│           ├── main.py       # RAG pipeline (PDF processing)
│           └── data/         # PDF zoning documents
│
├── utils/
│   ├── features.py           # ⭐ Feature extraction (B2)
│   └── geojson_output.py     # ⭐ GeoJSON output builder (B4)
│
└── data/
    └── feature_schema.json   # Feature name mapping schema
```

### Backend API Endpoints

#### 1. **GET /health**
- Health check endpoint
- Returns: `{"status": "ok"}`

#### 2. **GET /geojson/parcels_env_risk_clipped** ⭐ (NEW)
- Serves environmental risk parcels GeoJSON
- **Priority**:
  1. `frontend/public/parcels_env_risk_clipped.geojson`
  2. `backend/agent/environment_agent/data/outputs/parcels_env_risk_clipped.geojson`
  3. Sample data (50 parcels with San Diego coordinates)

#### 3. **GET /geojson/parcels_unified** ⭐ (NEW)
- Serves unified parcels (environmental + zoning)
- **Priority**:
  1. `frontend/public/parcels_unified.geojson`
  2. Sample data (50 parcels with zoning attributes)

#### 4. **POST /predict_suitability** ⭐ (Core Endpoint)
- **Purpose**: Predict suitability scores for parcels
- **Request**:
  ```json
  {
    "parcels": [
      {
        "id": "p1",
        "type": "Feature",
        "geometry": { "type": "Polygon", "coordinates": [...] },
        "properties": { "centroid": {"x": 73.05, "y": 31.42} }
      }
    ]
  }
  ```
- **Response**: GeoJSON FeatureCollection with scores in properties
  ```json
  {
    "type": "FeatureCollection",
    "features": [
      {
        "type": "Feature",
        "id": "p1",
        "geometry": {...},
        "properties": {
          "centroid": {...},
          "residential": 0.42,
          "commercial": 0.21,
          "industrial": 0.15,
          "green": 0.22,
          "environmental_risk": 0.3
        }
      }
    ]
  }
  ```
- **Flow**:
  1. Extract features from parcels (B2) → `attach_features()`
  2. Call `agent.predict(df)` (C5) → `SuitabilityAgent.predict()`
  3. Build GeoJSON output (B4) → `build_output_geojson()`

#### 5. **POST /rag/zoning/ask**
- **Purpose**: Zoning RAG questions (placeholder)
- **Request**:
  ```json
  {
    "question": "What is the max height?",
    "apn": "123-456-789",
    "context": { "ZONING_CODE": "RS", "JURISDICTION": "San Diego" }
  }
  ```
- **Response**: Placeholder answer with parcel context
- **Status**: Placeholder - needs real RAG pipeline

### Backend Agents

#### 1. **SuitabilityAgent** (environment_agent/agent.py)
- **Purpose**: Serve pre-computed environmental risk scores
- **Data Source**: `parcels_env_risk_clipped.geojson`
- **Method**: `predict(parcels_df)`
  - Looks up risk scores by APN
  - Returns suitability scores (residential, commercial, industrial, green)
  - Adjusts suitability based on environmental risk:
    - High risk → Low residential/commercial suitability
    - High risk → Higher green space suitability

#### 2. **Environment Agent Pipeline** (environment_agent/main.py)
- **Input**: Parcel shapefiles + hazard layers (flood, faults, fire, etc.)
- **Process**:
  1. Load parcels and hazards
  2. Spatial joins to flag hazards per parcel
  3. Compute rule-based risk scores
  4. Train XGBoost model on risk scores
  5. Export GeoJSON with `xgb_risk_score` and `rule_risk_score`
- **Output**: `parcels_env_risk.geojson` or `parcels_env_risk_clipped.geojson`

#### 3. **Zoning Agent Pipeline** (zoning_agent/main.py)
- **Purpose**: Assign zoning codes to parcels
- **Input**: 
  - Parcels GeoJSON
  - Zoning layers (city + county)
  - Municipal boundaries
  - General plan land use
- **Process**:
  1. Determine jurisdiction (city vs county)
  2. Spatial join with zoning layers
  3. Extract zoning attributes (ZONING_CODE, MAX_HEIGHT, MAX_FAR, MIN_LOT_SIZE)
  4. Add general plan land use
- **Output**: `parcels_zoning.geojson`

#### 4. **Merge Script** (zoning_agent/merge_outputs.py)
- **Purpose**: Combine environmental + zoning data
- **Input**:
  - `parcels_env_risk_clipped.geojson`
  - `parcels_zoning.geojson`
- **Process**:
  1. Load both GeoJSON files
  2. Merge on APN (normalized string)
  3. Handle CRS reprojection
  4. Filter duplicates
- **Output**: `frontend/public/parcels_unified.geojson`

### Backend Utilities

#### 1. **features.py** (B2 - Feature Extraction)
- `attach_features(parcels)`: Extract features from GeoJSON parcels
  - Uses planning parameters from frontend if provided
  - Generates synthetic values if missing
  - Returns DataFrame with: `parcel_id`, `lon`, `lat`, `soil_sand_pct`, `soil_clay_pct`, `aqi_mean`, `impervious_mean`
- `rename_features_for_model(df)`: Map frontend keys to model column names using `feature_schema.json`

#### 2. **geojson_output.py** (B4 - GeoJSON Output)
- `build_output_geojson(input_features, predictions)`: Merge predictions back into GeoJSON
  - Preserves original geometry and properties
  - Adds suitability scores to properties
  - Returns FeatureCollection matching frontend's `ParcelGeoJSONExport`

---

## Data Flow

### Complete Request Flow: Parcel Suitability Prediction

```
1. Frontend (HomePage.tsx)
   └─> User selects parcels or loads map
       └─> ParcelMap.tsx loads GeoJSON
           └─> Displays parcels with environmental risk colors

2. Frontend (if user wants suitability scores)
   └─> apiClient.getSuitabilityScores(geojson)
       └─> POST /predict_suitability
           └─> Body: { "parcels": geojson.features }

3. Backend (main.py)
   └─> predict_suitability(request)
       ├─> attach_features(request.parcels)  [B2]
       │   └─> Extract lon, lat, soil params from GeoJSON
       │       └─> Returns DataFrame with features
       │
       ├─> get_agent() → SuitabilityAgent
       │   └─> Loads risk data from parcels_env_risk_clipped.geojson
       │
       ├─> agent.predict(features_df)  [C5]
       │   └─> Look up risk scores by APN
       │       └─> Calculate suitability scores
       │           └─> Returns DataFrame with scores
       │
       └─> build_output_geojson(request.parcels, predictions)  [B4]
           └─> Merge scores into original GeoJSON
               └─> Returns FeatureCollection

4. Frontend
   └─> Receive GeoJSON with scores
       └─> Update suitabilityScores state
           └─> ParcelMap re-renders with new colors
```

### GeoJSON File Flow

```
1. Environment Agent Pipeline
   └─> Generates: backend/agent/environment_agent/data/outputs/parcels_env_risk_clipped.geojson
       └─> Contains: APN, xgb_risk_score, rule_risk_score, hazard flags

2. Zoning Agent Pipeline
   └─> Generates: backend/agent/zoning_agent/data/outputs/parcels_zoning.geojson
       └─> Contains: APN, ZONING_CODE, JURISDICTION, MAX_HEIGHT, etc.

3. Merge Script
   └─> Combines both → frontend/public/parcels_unified.geojson
       └─> Contains: All env + zoning attributes

4. Frontend Consumption
   ├─> HomePage: Uses /parcels_env_risk_clipped.geojson
   └─> LayersPage: Uses /parcels_unified.geojson
```

---

## Key Features & Capabilities

### ✅ Implemented

1. **Map Visualization**
   - Leaflet-based parcel maps
   - Environmental risk color coding
   - Parcel selection & details
   - Zoning filtering

2. **Backend API**
   - Suitability prediction endpoint
   - GeoJSON serving (with fallback to sample data)
   - Zoning RAG placeholder

3. **Data Processing**
   - Environment agent (hazard analysis + XGBoost)
   - Zoning agent (spatial joins)
   - GeoJSON merge pipeline

4. **Frontend UI**
   - Modern dashboard with metrics
   - Multi-page navigation
   - Zoning chat interface
   - Responsive design

### 🚧 Partially Implemented / TODO

1. **API Endpoints** (stubbed in frontend):
   - `/metrics` - Fetch metrics
   - `/zones` - Fetch zones
   - `/optimize` - Run optimization
   - `/agents/zoning` - Zoning agent
   - `/agents/environmental` - Environmental agent
   - `/agents/population` - Population agent

2. **RAG Pipeline**:
   - Currently placeholder
   - Needs: Vector DB, PDF processing, LLM integration

3. **Real Data**:
   - GeoJSON files need to be generated
   - Currently using sample data fallback

4. **Land Use Planning**:
   - Optimization algorithm not implemented
   - Plan generation UI stubbed

---

## Configuration & Environment

### Frontend
- **API URL**: `VITE_API_URL` (default: `http://localhost:8000`)
- **Port**: 3000 (Vite dev server)
- **Build Output**: `frontend/build/`

### Backend
- **Port**: 8000
- **CORS**: Enabled for all origins (⚠️ change in production)
- **Model Path**: `backend/agent/environment_agent/data/outputs/parcels_env_risk_clipped.geojson`

---

## Dependencies

### Frontend (package.json)
- **Core**: react@18.3.1, react-dom@18.3.1
- **Build**: vite@6.3.5, @vitejs/plugin-react-swc@3.10.2
- **Maps**: leaflet@1.9.4, react-leaflet@4.2.1
- **UI**: 48+ shadcn/ui components, tailwindcss
- **Utils**: recharts@2.15.2, sonner@2.0.3, framer-motion

### Backend (pyproject.toml)
- **Framework**: fastapi
- **Data**: geopandas, pandas, numpy
- **ML**: scikit-learn, xgboost
- **Server**: uvicorn

---

## Known Issues & Improvements

### Issues
1. **CORS**: Backend allows all origins (security risk)
2. **Error Handling**: Some endpoints lack comprehensive error handling
3. **Type Safety**: Some `any` types in frontend (ParcelMap props)
4. **Sample Data**: Using sample GeoJSON when real files missing

### Improvements Needed
1. **Authentication**: No auth system
2. **Caching**: No caching strategy
3. **Validation**: Limited input validation
4. **Logging**: Basic logging, needs structured logging
5. **Testing**: No test coverage visible
6. **Documentation**: API docs (FastAPI auto-docs available at `/docs`)

---

## File Locations Reference

### Critical Files
- **Frontend Entry**: `frontend/src/main.tsx`
- **Backend Entry**: `backend/main.py`
- **Map Component**: `frontend/src/components/map/ParcelMap.tsx`
- **API Client**: `frontend/src/utils/api.ts`
- **Environment Agent**: `backend/agent/environment_agent/agent.py`
- **Zoning Agent**: `backend/agent/zoning_agent/main.py`

### Data Files
- **Feature Schema**: `backend/data/feature_schema.json`
- **Env Risk GeoJSON**: `frontend/public/parcels_env_risk_clipped.geojson` (or backend output)
- **Unified GeoJSON**: `frontend/public/parcels_unified.geojson`
- **Zoning GeoJSON**: `backend/agent/zoning_agent/data/outputs/parcels_zoning.geojson`

---

## Development Workflow

### Running Frontend
```bash
cd frontend
npm install
npm run dev  # Starts on http://localhost:3000
```

### Running Backend
```bash
cd backend
poetry install  # or pip install
python main.py  # Starts on http://localhost:8000
# Or: uvicorn main:app --reload
```

### Generating GeoJSON Files
```bash
# Environment agent
cd backend/agent/environment_agent
python main.py --output-geojson data/outputs/parcels_env_risk_clipped.geojson

# Zoning agent
cd backend/agent/zoning_agent
python main.py --output-geojson data/outputs/parcels_zoning.geojson

# Merge outputs
python merge_outputs.py
```

---

## Summary

**GeoVision** is a well-structured AI-powered GIS platform with:
- ✅ Modern React frontend with Leaflet maps
- ✅ FastAPI backend with ML agents
- ✅ GeoJSON-based data flow
- ✅ Environmental risk + Zoning analysis
- 🚧 RAG pipeline (placeholder)
- 🚧 Optimization algorithms (stubbed)

The codebase is production-ready for core features but needs:
- Real data generation
- RAG pipeline implementation
- Authentication & security hardening
- Testing & documentation

---

*Generated: 2024-12-02*
*Last Scanned: Full codebase analysis*

