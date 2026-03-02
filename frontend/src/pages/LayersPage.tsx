import { useState } from 'react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ParcelMap } from '../components/map/ParcelMap';
import { Metrics, LandUseZone } from '../types';
import { ZoningChatPanel } from '../components/chat/ZoningChatPanel';
import { ParcelInfoSidebar } from '../components/sidebar/ParcelInfoSidebar';
import { toast } from 'sonner';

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
  const [autoQueryTrigger, setAutoQueryTrigger] = useState<number>(0);

  return (
    <DashboardLayout
      metrics={metrics}
      simulationTime={simulationTime}
      zones={zones}
      selectedRegion={selectedRegion}
    >
      <div className="flex-1 flex flex-col min-h-0 overflow-hidden">
        <div className="bg-[#0F1F3D] rounded-2xl border border-[#1a2f4d] p-4 shadow-[0_0_30px_rgba(0,0,0,0.3)] flex-1 flex flex-col min-h-0 overflow-hidden" style={{ position: 'relative', zIndex: 1 }}>
          <div className="flex-shrink-0 mb-4">
            <h3 className="text-lg text-[#D8E2F0] mb-1">Layers & Zoning Assistant</h3>
            <p className="text-sm text-[#D8E2F0]/70">
              Click parcels on the map to get instant zoning information in the chat.
            </p>
          </div>

          {/* Split View: 50% Map, 50% Chat */}
          <div className="flex-1 flex gap-4 min-h-0 overflow-hidden">
            {/* Map Section - 50% */}
            <div className="flex-1 flex flex-col min-w-0 min-h-0">
              <div className="flex-shrink-0 mb-2">
                <h4 className="text-sm font-semibold text-[#4FFFA7] flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-[#4FFFA7]"></span>
                  Parcel Map
                </h4>
              </div>
              <div className="flex-1 min-h-0 border border-[#1a2f4d] rounded-xl overflow-hidden bg-[#0B1E39]">
                <ParcelMap
                  geoJsonUrl="/parcels_unified.geojson"
                  scoresById={new Map()}
                  colorMode={"environmental_risk" as any}
                  selectedParcelIds={selectedParcelApn ? [selectedParcelApn] : []}
                  onlyWithZoning={true}
                  zoningProperty="ZONING_CODE"
                  zoningExcludeValues={["", "UNKNOWN", null, undefined]}
                  onParcelSelect={(apn, props) => {
                    setSelectedParcelApn(apn);
                    setSelectedParcelProps(props);
                    
                    // Show toast notification
                    toast.success(`Parcel ${apn} tagged`, {
                      description: 'Zoning information available in chat',
                      duration: 2000,
                    });
                    
                    // Trigger auto-query in ZoningChatPanel
                    setAutoQueryTrigger(prev => prev + 1);
                  }}
                />
              </div>
            </div>

            {/* Chat Section - 50% */}
            <div className="flex-1 flex flex-col min-w-0 min-h-0">
              <div className="flex-shrink-0 mb-2">
                <h4 className="text-sm font-semibold text-[#3BC7F5] flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-[#3BC7F5]"></span>
                  Zoning RAG Assistant
                </h4>
              </div>
              <div className="flex-1 min-h-0 border border-[#1a2f4d] rounded-xl overflow-hidden bg-[#0B1E39]">
                <ZoningChatPanel 
                  selectedApn={selectedParcelApn} 
                  selectedProps={selectedParcelProps}
                  autoQueryTrigger={autoQueryTrigger}
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
