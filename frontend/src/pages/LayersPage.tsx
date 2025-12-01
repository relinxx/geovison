import { useState } from 'react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ParcelMap } from '../components/map/ParcelMap';
import { Metrics, LandUseZone } from '../types';
import { ZoningChatPanel } from '../components/chat/ZoningChatPanel';

interface LayersPageProps {
  metrics: Metrics;
  simulationTime: number;
  zones: LandUseZone[];
  selectedRegion: string;
}

export function LayersPage({
  metrics,
  simulationTime,
  zones,
  selectedRegion,
}: LayersPageProps) {
  const [selectedParcelApn, setSelectedParcelApn] = useState<string | null>(null);
  const [selectedParcelProps, setSelectedParcelProps] = useState<any | null>(null);
  const [activeTab, setActiveTab] = useState<'map' | 'chat'>('map');

  return (
    <DashboardLayout
      metrics={metrics}
      simulationTime={simulationTime}
      zones={zones}
      selectedRegion={selectedRegion}
    >
      <div className="flex-1 flex flex-col h-full">
        <div className="bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] p-4 shadow-[0_0_30px_rgba(0,0,0,0.3)] h-full flex flex-col" style={{ position: 'relative', zIndex: 1 }}>
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-lg text-[#D8E2F0]">Layers</h3>
              <p className="text-sm text-[#D8E2F0]/70">
                Unified parcel layer combining environmental risk and zoning attributes.
              </p>
            </div>
            <div className="flex gap-2">
              <button
                className={`px-3 py-1 rounded-lg border ${activeTab === 'map' ? 'border-[#4FFFA7] text-[#4FFFA7]' : 'border-[#1a2f4d] text-[#D8E2F0]/80'}`}
                onClick={() => setActiveTab('map')}
              >
                Map
              </button>
              <button
                className={`px-3 py-1 rounded-lg border ${activeTab === 'chat' ? 'border-[#4FFFA7] text-[#4FFFA7]' : 'border-[#1a2f4d] text-[#D8E2F0]/80'}`}
                onClick={() => setActiveTab('chat')}
              >
                Zoning Chat
              </button>
            </div>
          </div>

          {activeTab === 'map' && (
            <div className="relative flex-1 min-h-0">
              <div className="w-full h-full border border-[#1a2f4d] rounded-xl overflow-hidden bg-[#0B1E39]">
                <ParcelMap
                  geoJsonUrl="/parcels_unified.geojson"
                  scoresById={new Map()}
                  colorMode={"environmental_risk" as any}
                  onlyWithZoning={true}
                  zoningProperty="ZONING_CODE"
                  zoningExcludeValues={["", "UNKNOWN", null, undefined]}
                  onParcelSelect={(apn, props) => {
                    setSelectedParcelApn(apn);
                    setSelectedParcelProps(props);
                  }}
                />
              </div>
            </div>
          )}

          {activeTab === 'chat' && (
            <div className="relative flex-1 min-h-0">
              <div className="w-full h-full border border-[#1a2f4d] rounded-xl overflow-hidden bg-[#0B1E39]">
                <ZoningChatPanel selectedApn={selectedParcelApn} selectedProps={selectedParcelProps} />
              </div>
            </div>
          )}

          {selectedParcelApn && selectedParcelProps && (
            <div className="mt-4 p-3 rounded-xl bg-[#0B1E39] border border-[#1a2f4d] text-xs text-[#D8E2F0]/80">
              <div className="font-semibold text-[#4FFFA7] mb-1">Selected Parcel</div>
              <div>APN: <span className="text-[#3BC7F5] font-mono">{selectedParcelApn}</span></div>

              <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1">
                <span>Rule risk: {selectedParcelProps.rule_risk_score ?? '—'}</span>
                <span>XGB risk: {selectedParcelProps.xgb_risk_score ?? '—'}</span>
                <span>Flood: {selectedParcelProps.has_flood ? 'Yes' : 'No'}</span>
                <span>Fault: {selectedParcelProps.has_fault ? 'Yes' : 'No'}</span>
                <span>Liquefaction: {selectedParcelProps.has_liquefaction ? 'Yes' : 'No'}</span>
                <span>Steep slope: {selectedParcelProps.is_steep ? 'Yes' : 'No'}</span>
                <span>Fire zone: {selectedParcelProps.is_fire_zone ? 'Yes' : 'No'}</span>
                <span>ESA: {selectedParcelProps.in_esa ? 'Yes' : 'No'}</span>
                <span>MSCP: {selectedParcelProps.in_mscp ? 'Yes' : 'No'}</span>
              </div>

              <div className="mt-3 border-t border-[#1a2f4d] pt-2 grid grid-cols-2 gap-x-4 gap-y-1">
                <span>Zoning code: {selectedParcelProps.ZONING_CODE ?? '—'}</span>
                <span>Jurisdiction: {selectedParcelProps.JURISDICTION ?? '—'}</span>
                <span>Max height: {selectedParcelProps.MAX_HEIGHT ?? '—'}</span>
                <span>Min lot size: {selectedParcelProps.MIN_LOT_SIZE ?? '—'}</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}
