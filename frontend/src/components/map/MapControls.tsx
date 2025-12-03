import { motion } from 'motion/react';
import { LandUseZone } from '../../types';
import { ZONE_TYPES } from '../../config/constants';

interface MapControlsProps {
  zoomLevel: number;
  setZoomLevel: (zoom: number) => void;
  zones: LandUseZone[];
}

export function MapControls({ zoomLevel, setZoomLevel, zones }: MapControlsProps) {
  const selectedZone = zones.find((z) => z.selected);

  return (
    <>
      {/* Zoom Controls */}
      <div className="absolute bottom-4 right-4 flex flex-col gap-2">
        <button
          className="w-10 h-10 bg-[#0F1F3D] border border-[#1a2f4d] rounded-xl hover:bg-[#1a2f4d] hover:border-[#4FFFA7]/30 transition-all duration-300 flex items-center justify-center text-[#D8E2F0]"
          onClick={() => setZoomLevel(zoomLevel + 1)}
        >
          +
        </button>
        <button
          className="w-10 h-10 bg-[#0F1F3D] border border-[#1a2f4d] rounded-xl hover:bg-[#1a2f4d] hover:border-[#4FFFA7]/30 transition-all duration-300 flex items-center justify-center text-[#D8E2F0]"
          onClick={() => setZoomLevel(zoomLevel - 1)}
        >
          −
        </button>
      </div>

      {/* Info tooltip for selected zone */}
      {selectedZone && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="absolute top-20 right-4 bg-[#0A1630]/95 backdrop-blur-md rounded-xl p-4 border border-[#4FFFA7]/30 shadow-[0_0_30px_rgba(79,255,167,0.2)]"
        >
          <h4 className="text-sm text-[#4FFFA7] mb-2">Zone Details</h4>
          <div className="space-y-1 text-xs">
            <div className="flex justify-between gap-4">
              <span className="text-[#D8E2F0]/60">Type:</span>
              <span className="text-[#D8E2F0]">
                {ZONE_TYPES[selectedZone.type].label}
              </span>
            </div>
            {selectedZone.population && (
              <div className="flex justify-between gap-4">
                <span className="text-[#D8E2F0]/60">Population:</span>
                <span className="text-[#D8E2F0]">{selectedZone.population}</span>
              </div>
            )}
            <div className="flex justify-between gap-4">
              <span className="text-[#D8E2F0]/60">Compliance:</span>
              <span className="text-[#4FFFA7]">{selectedZone.compliance}%</span>
            </div>
          </div>
        </motion.div>
      )}
    </>
  );
}
