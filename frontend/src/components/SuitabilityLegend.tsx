import { ParcelSuitabilityScores } from '../types';

interface SuitabilityLegendProps {
  colorMode: 'residential' | 'commercial' | 'industrial' | 'green' | 'best' | 'dominant';
  scores?: Map<string, ParcelSuitabilityScores>;
}

/**
 * D3 - Legend component showing color gradient and dominant suitability types.
 */
export function SuitabilityLegend({ colorMode, scores }: SuitabilityLegendProps) {
  if (colorMode !== 'dominant' || !scores || scores.size === 0) {
    return null;
  }

  // Count dominant types
  const typeCounts = {
    residential: 0,
    commercial: 0,
    industrial: 0,
    green: 0,
  };

  scores.forEach((score) => {
    const { residential, commercial, industrial, green } = score;
    const max = Math.max(residential, commercial, industrial, green);
    if (max === residential) typeCounts.residential++;
    else if (max === commercial) typeCounts.commercial++;
    else if (max === industrial) typeCounts.industrial++;
    else if (max === green) typeCounts.green++;
  });

  const typeConfig = {
    residential: {
      label: 'Residential',
      highColor: '#86efac',
      midColor: '#166534',
      lowColor: '#065f46',
      icon: '🏠',
    },
    commercial: {
      label: 'Commercial',
      highColor: '#93c5fd',
      midColor: '#1e3a8a',
      lowColor: '#1e40af',
      icon: '🏢',
    },
    industrial: {
      label: 'Industrial',
      highColor: '#fbbf24',
      midColor: '#78350f',
      lowColor: '#92400e',
      icon: '🏭',
    },
    green: {
      label: 'Green Space',
      highColor: '#6ee7b7',
      midColor: '#064e3b',
      lowColor: '#065f46',
      icon: '🌳',
    },
  };

  return (
    <div className="mt-4 p-4 bg-[#0F1F3D] rounded-xl border border-[#1a2f4d]">
      <h4 className="text-sm font-semibold text-[#D8E2F0] mb-3">D3 - Dominant Suitability Map</h4>
      <p className="text-xs text-[#D8E2F0]/70 mb-4">
        Parcels are colored by their dominant (highest) suitability type. 
        Color intensity shows the score value (bright = high, dark = low).
      </p>
      
      <div className="space-y-3">
        {(Object.keys(typeConfig) as Array<keyof typeof typeConfig>).map((type) => {
          const config = typeConfig[type];
          const count = typeCounts[type];
          const percentage = scores.size > 0 ? ((count / scores.size) * 100).toFixed(1) : '0';

          return (
            <div key={type} className="flex items-center gap-3">
              <div className="flex items-center gap-2 min-w-[120px]">
                <span className="text-lg">{config.icon}</span>
                <span className="text-sm text-[#D8E2F0]">{config.label}</span>
              </div>
              
              {/* Color gradient preview */}
              <div className="flex-1 h-6 rounded overflow-hidden border border-[#1a2f4d]">
                <div
                  className="h-full w-full"
                  style={{
                    background: `linear-gradient(to right, ${config.lowColor}, ${config.midColor}, ${config.highColor})`,
                  }}
                />
              </div>
              
              <div className="text-xs text-[#D8E2F0]/60 min-w-[60px] text-right">
                {count} ({percentage}%)
              </div>
            </div>
          );
        })}
      </div>

      <div className="mt-4 pt-3 border-t border-[#1a2f4d]">
        <div className="flex items-center gap-2 text-xs text-[#D8E2F0]/60">
          <div className="w-3 h-3 rounded border border-[#1a2f4d]" style={{ background: 'linear-gradient(to right, #065f46, #166534, #86efac)' }} />
          <span>Low</span>
          <div className="flex-1 h-px bg-gradient-to-r from-[#065f46] via-[#166534] to-[#86efac]" />
          <span>High</span>
        </div>
      </div>
    </div>
  );
}

