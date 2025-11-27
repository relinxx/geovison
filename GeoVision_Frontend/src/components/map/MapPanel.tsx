import {
  Play,
  Pause,
  RotateCcw,
  Zap,
  Clock,
  Gauge,
} from 'lucide-react';
import { LandUseZone, SimulationSpeed } from '../../types';
import { MapCanvas } from './MapCanvas';
import { MapLegend } from './MapLegend';
import { MapControls } from './MapControls';

interface MapPanelProps {
  simulationSpeed: SimulationSpeed;
  setSimulationSpeed: (speed: SimulationSpeed) => void;
  isPlaying: boolean;
  setIsPlaying: (playing: boolean) => void;
  zones: LandUseZone[];
  onZoneSelect: (zoneId: string) => void;
  enabledLayers: string[];
  simulationTime: number;
  zoomLevel: number;
  setZoomLevel: (zoom: number) => void;
}

export function MapPanel({
  simulationSpeed,
  setSimulationSpeed,
  isPlaying,
  setIsPlaying,
  zones,
  onZoneSelect,
  enabledLayers,
  simulationTime,
  zoomLevel,
  setZoomLevel,
}: MapPanelProps) {
  const handleReset = () => {
    setIsPlaying(false);
    window.location.reload();
  };

  return (
    <div className="flex-1 p-6 flex flex-col">
      {/* Top Control Bar */}
      <div className="bg-[#0F1F3D] rounded-2xl p-4 mb-4 border border-[#1a2f4d] flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-[#D8E2F0]/70 text-sm">Simulation Control</span>
          <div className="flex gap-2">
            <button
              onClick={() => setIsPlaying(!isPlaying)}
              className={`w-10 h-10 rounded-xl flex items-center justify-center transition-all duration-300 ${
                isPlaying
                  ? 'bg-[#4FFFA7]/20 text-[#4FFFA7] shadow-[0_0_15px_rgba(79,255,167,0.3)]'
                  : 'bg-[#1a2f4d] text-[#D8E2F0] hover:bg-[#4FFFA7]/10'
              }`}
            >
              {isPlaying ? (
                <Pause className="w-5 h-5" />
              ) : (
                <Play className="w-5 h-5" />
              )}
            </button>
            <button
              onClick={handleReset}
              className="w-10 h-10 rounded-xl bg-[#1a2f4d] text-[#D8E2F0] hover:bg-[#3BC7F5]/10 hover:text-[#3BC7F5] flex items-center justify-center transition-all duration-300"
            >
              <RotateCcw className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <span className="text-[#D8E2F0]/70 text-sm">Speed</span>
          <div className="flex gap-2">
            {[
              { speed: 'slow' as const, icon: Clock, label: 'Slow' },
              { speed: 'medium' as const, icon: Gauge, label: 'Medium' },
              { speed: 'fast' as const, icon: Zap, label: 'Fast' },
            ].map(({ speed, icon: Icon, label }) => (
              <button
                key={speed}
                onClick={() => setSimulationSpeed(speed)}
                className={`px-4 py-2 rounded-xl flex items-center gap-2 transition-all duration-300 ${
                  simulationSpeed === speed
                    ? 'bg-[#4FFFA7]/20 text-[#4FFFA7] shadow-[0_0_15px_rgba(79,255,167,0.2)]'
                    : 'bg-[#1a2f4d] text-[#D8E2F0] hover:bg-[#4FFFA7]/10'
                }`}
              >
                <Icon className="w-4 h-4" />
                <span className="text-sm">{label}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Map Display Area */}
      <div className="flex-1 bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] shadow-[0_0_40px_rgba(0,0,0,0.3)] overflow-hidden relative">
        <MapCanvas
          zones={zones}
          onZoneSelect={onZoneSelect}
          isPlaying={isPlaying}
          enabledLayers={enabledLayers}
        />
        <MapLegend isPlaying={isPlaying} />
        <MapControls zoomLevel={zoomLevel} setZoomLevel={setZoomLevel} zones={zones} />
      </div>
    </div>
  );
}
