import { useMemo } from 'react';
import { 
  MapPin, 
  AlertTriangle, 
  Droplets, 
  Activity, 
  Mountain, 
  Flame, 
  TreePine,
  Shield,
  TrendingUp,
  CheckCircle2,
  XCircle
} from 'lucide-react';

interface ParcelInfoSidebarProps {
  apn: string | null;
  properties: any | null;
}

export function ParcelInfoSidebar({ apn, properties }: ParcelInfoSidebarProps) {
  const parcelInfo = useMemo(() => {
    if (!apn || !properties) return null;

    return {
      apn,
      ruleRisk: properties.rule_risk_score ?? null,
      xgbRisk: properties.xgb_risk_score ?? null,
      flood: properties.has_flood ?? false,
      fault: properties.has_fault ?? false,
      liquefaction: properties.has_liquefaction ?? false,
      steepSlope: properties.is_steep ?? false,
      fireZone: properties.is_fire_zone ?? false,
      esa: properties.in_esa ?? false,
      mscp: properties.in_mscp ?? false,
    };
  }, [apn, properties]);

  if (!parcelInfo) {
    return (
      <div className="w-96 bg-[#0B1E39] border-l border-[#1a2f4d] flex items-center justify-center">
        <div className="text-center p-8">
          <div className="w-20 h-20 rounded-full bg-[#1a2f4d] flex items-center justify-center mx-auto mb-4">
            <MapPin className="w-10 h-10 text-[#1a2f4d]" />
          </div>
          <p className="text-base font-medium text-[#D8E2F0]/70 mb-2">No parcel selected</p>
          <p className="text-sm text-[#D8E2F0]/40">Click on a parcel on the map to view details</p>
        </div>
      </div>
    );
  }

  const getRiskColor = (value: number | null) => {
    if (value === null) return 'text-[#D8E2F0]/40';
    if (value <= 10) return 'text-[#4ade80]';
    if (value <= 20) return 'text-[#4ade80]';
    if (value <= 30) return 'text-[#eab308]';
    if (value <= 40) return 'text-[#f97316]';
    return 'text-[#ef4444]';
  };

  const getRiskBgColor = (value: number | null) => {
    if (value === null) return 'bg-[#1a2f4d]/50';
    if (value <= 10) return 'bg-[#166534]/20';
    if (value <= 20) return 'bg-[#4ade80]/20';
    if (value <= 30) return 'bg-[#eab308]/20';
    if (value <= 40) return 'bg-[#f97316]/20';
    return 'bg-[#ef4444]/20';
  };

  const getRiskBarColor = (value: number | null) => {
    if (value === null) return 'bg-[#1a2f4d]';
    if (value <= 10) return 'bg-[#4ade80]';
    if (value <= 20) return 'bg-[#4ade80]';
    if (value <= 30) return 'bg-[#eab308]';
    if (value <= 40) return 'bg-[#f97316]';
    return 'bg-[#ef4444]';
  };

  return (
    <div className="w-96 bg-[#0B1E39] border-l border-[#1a2f4d] overflow-y-auto custom-scrollbar">
      <div className="p-6 space-y-6">
        {/* Header Tile */}
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-[#0F1F3D] to-[#0A1630] border border-[#1a2f4d] p-6 shadow-lg">
          <div className="absolute top-0 right-0 w-32 h-32 bg-[#4FFFA7]/5 rounded-full -mr-16 -mt-16"></div>
          <div className="relative">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-12 h-12 rounded-xl bg-[#4FFFA7]/20 flex items-center justify-center">
                <MapPin className="w-6 h-6 text-[#4FFFA7]" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-[#D8E2F0]">Selected Parcel</h2>
                <p className="text-xs text-[#D8E2F0]/50">Parcel Information</p>
              </div>
            </div>
            <div className="mt-4">
              <div className="text-xs font-medium text-[#D8E2F0]/60 mb-2 uppercase tracking-wider">APN</div>
              <div className="text-2xl font-mono font-bold text-[#3BC7F5] bg-[#0B1E39] px-4 py-3 rounded-xl border border-[#3BC7F5]/30 backdrop-blur-sm">
                {parcelInfo.apn}
              </div>
            </div>
          </div>
        </div>

        {/* Risk Scores Tiles */}
        <div className="space-y-3">
          <div className="flex items-center gap-2 px-1">
            <TrendingUp className="w-4 h-4 text-[#4FFFA7]" />
            <h3 className="text-sm font-semibold text-[#4FFFA7] uppercase tracking-wider">Risk Scores</h3>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {/* Rule Risk Tile */}
            {parcelInfo.ruleRisk !== null && (
              <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${getRiskBgColor(parcelInfo.ruleRisk)} border-[#1a2f4d]`}>
                <div className="flex items-start justify-between mb-2">
                  <AlertTriangle className={`w-5 h-5 ${getRiskColor(parcelInfo.ruleRisk)}`} />
                  <div className={`text-2xl font-bold ${getRiskColor(parcelInfo.ruleRisk)}`}>
                    {parcelInfo.ruleRisk.toFixed(1)}
                  </div>
                </div>
                <div className="text-xs font-medium text-[#D8E2F0]/70">Rule Risk</div>
                <div className="mt-2 h-1.5 bg-[#1a2f4d] rounded-full overflow-hidden">
                  <div 
                    className={`h-full transition-all ${getRiskBarColor(parcelInfo.ruleRisk)}`}
                    style={{ width: `${Math.min(parcelInfo.ruleRisk, 100)}%` }}
                  ></div>
                </div>
              </div>
            )}

            {/* XGB Risk Tile */}
            {parcelInfo.xgbRisk !== null && (
              <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${getRiskBgColor(parcelInfo.xgbRisk)} border-[#1a2f4d]`}>
                <div className="flex items-start justify-between mb-2">
                  <AlertTriangle className={`w-5 h-5 ${getRiskColor(parcelInfo.xgbRisk)}`} />
                  <div className={`text-2xl font-bold ${getRiskColor(parcelInfo.xgbRisk)}`}>
                    {parcelInfo.xgbRisk.toFixed(1)}
                  </div>
                </div>
                <div className="text-xs font-medium text-[#D8E2F0]/70">XGB Risk</div>
                <div className="mt-2 h-1.5 bg-[#1a2f4d] rounded-full overflow-hidden">
                  <div 
                    className={`h-full transition-all ${getRiskBarColor(parcelInfo.xgbRisk)}`}
                    style={{ width: `${Math.min(parcelInfo.xgbRisk, 100)}%` }}
                  ></div>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Environmental Hazards Tiles */}
        <div className="space-y-3">
          <div className="flex items-center gap-2 px-1">
            <Shield className="w-4 h-4 text-[#4FFFA7]" />
            <h3 className="text-sm font-semibold text-[#4FFFA7] uppercase tracking-wider">Environmental Hazards</h3>
          </div>
          <div className="grid grid-cols-2 gap-3">
            {/* Flood Tile */}
            <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${
              parcelInfo.flood 
                ? 'bg-[#ef4444]/10 border-[#ef4444]/30' 
                : 'bg-[#0F1F3D] border-[#1a2f4d]'
            }`}>
              <div className="flex items-center justify-between mb-2">
                <Droplets className={`w-5 h-5 ${parcelInfo.flood ? 'text-[#ef4444]' : 'text-[#D8E2F0]/30'}`} />
                {parcelInfo.flood ? (
                  <XCircle className="w-5 h-5 text-[#ef4444]" />
                ) : (
                  <CheckCircle2 className="w-5 h-5 text-[#4FFFA7]" />
                )}
              </div>
              <div className="text-xs font-medium text-[#D8E2F0]/70 mb-1">Flood</div>
              <div className={`text-xs font-semibold ${parcelInfo.flood ? 'text-[#ef4444]' : 'text-[#4FFFA7]'}`}>
                {parcelInfo.flood ? 'Yes' : 'No'}
              </div>
            </div>

            {/* Fault Tile */}
            <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${
              parcelInfo.fault 
                ? 'bg-[#ef4444]/10 border-[#ef4444]/30' 
                : 'bg-[#0F1F3D] border-[#1a2f4d]'
            }`}>
              <div className="flex items-center justify-between mb-2">
                <Activity className={`w-5 h-5 ${parcelInfo.fault ? 'text-[#ef4444]' : 'text-[#D8E2F0]/30'}`} />
                {parcelInfo.fault ? (
                  <XCircle className="w-5 h-5 text-[#ef4444]" />
                ) : (
                  <CheckCircle2 className="w-5 h-5 text-[#4FFFA7]" />
                )}
              </div>
              <div className="text-xs font-medium text-[#D8E2F0]/70 mb-1">Fault</div>
              <div className={`text-xs font-semibold ${parcelInfo.fault ? 'text-[#ef4444]' : 'text-[#4FFFA7]'}`}>
                {parcelInfo.fault ? 'Yes' : 'No'}
              </div>
            </div>

            {/* Liquefaction Tile */}
            <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${
              parcelInfo.liquefaction 
                ? 'bg-[#ef4444]/10 border-[#ef4444]/30' 
                : 'bg-[#0F1F3D] border-[#1a2f4d]'
            }`}>
              <div className="flex items-center justify-between mb-2">
                <Mountain className={`w-5 h-5 ${parcelInfo.liquefaction ? 'text-[#ef4444]' : 'text-[#D8E2F0]/30'}`} />
                {parcelInfo.liquefaction ? (
                  <XCircle className="w-5 h-5 text-[#ef4444]" />
                ) : (
                  <CheckCircle2 className="w-5 h-5 text-[#4FFFA7]" />
                )}
              </div>
              <div className="text-xs font-medium text-[#D8E2F0]/70 mb-1">Liquefaction</div>
              <div className={`text-xs font-semibold ${parcelInfo.liquefaction ? 'text-[#ef4444]' : 'text-[#4FFFA7]'}`}>
                {parcelInfo.liquefaction ? 'Yes' : 'No'}
              </div>
            </div>

            {/* Steep Slope Tile */}
            <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${
              parcelInfo.steepSlope 
                ? 'bg-[#ef4444]/10 border-[#ef4444]/30' 
                : 'bg-[#0F1F3D] border-[#1a2f4d]'
            }`}>
              <div className="flex items-center justify-between mb-2">
                <Mountain className={`w-5 h-5 ${parcelInfo.steepSlope ? 'text-[#ef4444]' : 'text-[#D8E2F0]/30'}`} />
                {parcelInfo.steepSlope ? (
                  <XCircle className="w-5 h-5 text-[#ef4444]" />
                ) : (
                  <CheckCircle2 className="w-5 h-5 text-[#4FFFA7]" />
                )}
              </div>
              <div className="text-xs font-medium text-[#D8E2F0]/70 mb-1">Steep Slope</div>
              <div className={`text-xs font-semibold ${parcelInfo.steepSlope ? 'text-[#ef4444]' : 'text-[#4FFFA7]'}`}>
                {parcelInfo.steepSlope ? 'Yes' : 'No'}
              </div>
            </div>

            {/* Fire Zone Tile */}
            <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${
              parcelInfo.fireZone 
                ? 'bg-[#ef4444]/10 border-[#ef4444]/30' 
                : 'bg-[#0F1F3D] border-[#1a2f4d]'
            }`}>
              <div className="flex items-center justify-between mb-2">
                <Flame className={`w-5 h-5 ${parcelInfo.fireZone ? 'text-[#ef4444]' : 'text-[#D8E2F0]/30'}`} />
                {parcelInfo.fireZone ? (
                  <XCircle className="w-5 h-5 text-[#ef4444]" />
                ) : (
                  <CheckCircle2 className="w-5 h-5 text-[#4FFFA7]" />
                )}
              </div>
              <div className="text-xs font-medium text-[#D8E2F0]/70 mb-1">Fire Zone</div>
              <div className={`text-xs font-semibold ${parcelInfo.fireZone ? 'text-[#ef4444]' : 'text-[#4FFFA7]'}`}>
                {parcelInfo.fireZone ? 'Yes' : 'No'}
              </div>
            </div>

            {/* ESA Tile */}
            <div className={`group relative overflow-hidden rounded-xl border p-4 transition-all hover:scale-[1.02] ${
              parcelInfo.esa 
                ? 'bg-[#3BC7F5]/10 border-[#3BC7F5]/30' 
                : 'bg-[#0F1F3D] border-[#1a2f4d]'
            }`}>
              <div className="flex items-center justify-between mb-2">
                <TreePine className={`w-5 h-5 ${parcelInfo.esa ? 'text-[#3BC7F5]' : 'text-[#D8E2F0]/30'}`} />
                {parcelInfo.esa ? (
                  <CheckCircle2 className="w-5 h-5 text-[#3BC7F5]" />
                ) : (
                  <XCircle className="w-5 h-5 text-[#D8E2F0]/30" />
                )}
              </div>
              <div className="text-xs font-medium text-[#D8E2F0]/70 mb-1">ESA</div>
              <div className={`text-xs font-semibold ${parcelInfo.esa ? 'text-[#3BC7F5]' : 'text-[#D8E2F0]/50'}`}>
                {parcelInfo.esa ? 'Yes' : 'No'}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

