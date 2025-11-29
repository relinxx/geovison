
  # GeoVision AI - Land-Use Planning Dashboard

An AI-powered land-use planning platform with real-time simulation, GIS integration, and intelligent agent-based analysis.

## Features

- **Real-time Simulation**: Dynamic land-use simulation with adjustable speed controls
- **AI Agents**: Environmental, Zoning, and Population agents for intelligent analysis
- **GIS Integration**: GeoJSON import/export, map visualization, and layer management
- **Interactive Dashboard**: Real-time metrics, charts, and zone management
- **Constraint Layers**: Flood zones, soil data, zoning laws, and population targets

## Tech Stack

- **Frontend**: React 18 + TypeScript + Vite
- **UI Components**: shadcn/ui + Radix UI
- **Styling**: Tailwind CSS
- **Charts**: Recharts
- **Animation**: Framer Motion
- **State Management**: React Hooks

## Project Structure

```
src/
├── components/     # Reusable UI components
├── config/         # Configuration and constants
├── hooks/          # Custom React hooks
├── layouts/        # Layout components
├── pages/          # Page components
├── types/          # TypeScript definitions
├── utils/          # Utility functions
└── styles/         # Global styles
```

See [PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md) for detailed architecture documentation.

## Getting Started

### Prerequisites

- Node.js 18+ 
- npm or yarn

### Installation

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build
```

The app will be available at `http://localhost:3000`

## Future Integration

This codebase is prepared for integration with:

### Backend API (FastAPI/Node.js)
- API client ready in `src/utils/api.ts`
- All endpoints documented with TODO comments
- Easy to connect to REST or GraphQL APIs

### AI Agents
- Zoning Agent - Land-type compliance analysis
- Environmental Agent - Risk assessment and heatmaps
- Population Agent - Density optimization

### GIS/Map Services
- GeoJSON import/export utilities
- Support for Mapbox, Leaflet, or other map libraries
- Coordinate system conversion ready

### Database (PostGIS/MongoDB)
- Type definitions match backend models
- Data transformation utilities in place
- Ready for real-time data sync

## Key Files

- `src/App.tsx` - Main application
- `src/config/constants.ts` - Configuration
- `src/utils/api.ts` - API integration layer
- `src/types/index.ts` - Type definitions

## Development Guidelines

### Adding New Features

1. **New Component**: Create in appropriate `components/` subfolder
2. **New Page**: Add to `pages/` and update routing in `App.tsx`
3. **New API**: Add method to `src/utils/api.ts`
4. **New Type**: Add to `src/types/index.ts`

### Code Style

- Use TypeScript for type safety
- Follow functional component patterns
- Keep components small and focused
- Use custom hooks for shared logic
- Document TODO items for future work

## TODO: Future Work

### Phase 1: Backend Integration
- [ ] Connect to FastAPI backend
- [ ] Implement authentication
- [ ] Add WebSocket for real-time updates
- [ ] Integrate with database

### Phase 2: Map Enhancement
- [ ] Replace mock map with Mapbox/Leaflet
- [ ] Implement GeoJSON loading
- [ ] Add coordinate system support
- [ ] Enable drawing tools

### Phase 3: AI Agents
- [ ] Connect to agent endpoints
- [ ] Implement agent configuration UI
- [ ] Add agent training interface
- [ ] Real-time agent feedback

### Phase 4: Advanced Features
- [ ] Multi-user collaboration
- [ ] Version control for plans
- [ ] Export to PDF/CAD formats
- [ ] Mobile responsive design

## License

MIT

## Contributing

Contributions welcome! Please read the architecture docs before submitting PRs.

  This is a code bundle for AI-Powered GIS Dashboard Design. The original project is available at https://www.figma.com/design/vRQvKZKHVYmVdDbH0hJ9Sh/AI-Powered-GIS-Dashboard-Design.

  ## Running the code

  Run `npm i` to install the dependencies.

  Run `npm run dev` to start the development server.
  