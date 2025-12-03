import { LandUseZone } from '../../types';
import { MapCanvas } from './MapCanvas';
import { MapLegend } from './MapLegend';
import { MapControls } from './MapControls';

interface MapPanelProps {
  zones: LandUseZone[];
  onZoneSelect: (zoneId: string) => void;
  enabledLayers: string[];
  zoomLevel: number;
  setZoomLevel: (zoom: number) => void;
}

export function MapPanel({
  zones,
  onZoneSelect,
  enabledLayers,
  zoomLevel,
  setZoomLevel,
}: MapPanelProps) {
  return (
    <div className="flex-1 p-6 flex flex-col">
      {/* Map Display Area */}
      <div className="flex-1 bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] shadow-[0_0_40px_rgba(0,0,0,0.3)] overflow-hidden relative">
        <MapCanvas
          zones={zones}
          onZoneSelect={onZoneSelect}
          isPlaying={false}
          enabledLayers={enabledLayers}
        />
        <MapLegend isPlaying={false} />
        <MapControls zoomLevel={zoomLevel} setZoomLevel={setZoomLevel} zones={zones} />
      </div>
    </div>
  );
}
