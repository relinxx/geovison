import { ZONE_TYPES } from '../../config/constants';

interface MapLegendProps {
  isPlaying: boolean;
}

export function MapLegend({ isPlaying }: MapLegendProps) {
  return (
    <div className="absolute top-4 right-4 bg-[#0A1630]/90 backdrop-blur-md rounded-xl p-3 border border-[#1a2f4d]">
      <div className="text-xs text-[#D8E2F0]/70 mb-2">Land Use Types</div>
      <div className="space-y-2">
        {Object.entries(ZONE_TYPES).map(([key, { label, color }]) => (
          <div key={key} className="flex items-center gap-2">
            <div
              className="w-3 h-3 rounded-sm"
              style={{
                backgroundColor: color,
                boxShadow: `0 0 8px ${color}40`,
              }}
            />
            <span className="text-xs text-[#D8E2F0]">{label}</span>
          </div>
        ))}
      </div>

      {isPlaying && (
        <div className="mt-3 pt-3 border-t border-[#1a2f4d]">
          <div className="flex items-center gap-2">
            <div className="w-2 h-2 bg-[#4FFFA7] rounded-full animate-pulse" />
            <span className="text-xs text-[#4FFFA7]">Live Simulation</span>
          </div>
        </div>
      )}
    </div>
  );
}
