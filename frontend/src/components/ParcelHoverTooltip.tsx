import React, { useState, useEffect, useRef } from 'react';
import { Input } from './ui/input';
import { Label } from './ui/label';
import { Button } from './ui/button';
import { PlanningParameters, Parcel, ParcelSuitabilityScores, LandUseAssignment } from '../types';
import { X, Home, Building, Factory, Leaf } from 'lucide-react';

interface ParcelHoverTooltipProps {
  parcel: Parcel;
  svgId: string;
  onParamsChange: (parcelId: string, params: PlanningParameters) => void;
  defaultParams?: PlanningParameters;
  /** Optional suitability scores - if provided, show land use info instead of parameters */
  suitabilityScores?: ParcelSuitabilityScores;
  /** Optional land use assignment - if provided, show assigned land use */
  landUseAssignment?: LandUseAssignment;
}

/**
 * Hover tooltip component that shows:
 * - Land use info and suitability scores (when results are available)
 * - Editable planning parameters (when no results yet)
 */
export function ParcelHoverTooltip({
  parcel,
  svgId,
  onParamsChange,
  defaultParams,
  suitabilityScores,
  landUseAssignment,
}: ParcelHoverTooltipProps) {
  const [isVisible, setIsVisible] = useState(false);
  const [position, setPosition] = useState({ x: 0, y: 0 });
  const tooltipRef = useRef<HTMLDivElement>(null);

  const [params, setParams] = useState<PlanningParameters>({
    soil_sand_pct: parcel.planningParams?.soil_sand_pct ?? defaultParams?.soil_sand_pct ?? 45,
    soil_clay_pct: parcel.planningParams?.soil_clay_pct ?? defaultParams?.soil_clay_pct ?? 20,
    aqi_mean: parcel.planningParams?.aqi_mean ?? defaultParams?.aqi_mean ?? 75,
    impervious_mean: parcel.planningParams?.impervious_mean ?? defaultParams?.impervious_mean ?? 0.5,
  });

  useEffect(() => {
    const svgElement = document.getElementById(svgId);
    if (!svgElement) return;

    const polygon = svgElement.querySelector(`polygon[id="${parcel.id}"]`) as SVGPolygonElement;
    if (!polygon) return;

    const handleMouseEnter = (e: MouseEvent) => {
      // Get polygon bounding box
      const bbox = polygon.getBBox();
      const svgRect = svgElement.getBoundingClientRect();
      
      // Position tooltip above the polygon centroid
      setPosition({
        x: svgRect.left + bbox.x + bbox.width / 2,
        y: svgRect.top + bbox.y - 10,
      });
      
      setIsVisible(true);
      polygon.setAttribute('stroke', '#4FFFA7');
      polygon.setAttribute('stroke-width', '3');
    };

    const handleMouseLeave = () => {
      setIsVisible(false);
      polygon.setAttribute('stroke', '#555');
      polygon.setAttribute('stroke-width', '2');
    };

    polygon.addEventListener('mouseenter', handleMouseEnter);
    polygon.addEventListener('mouseleave', handleMouseLeave);

    return () => {
      polygon.removeEventListener('mouseenter', handleMouseEnter);
      polygon.removeEventListener('mouseleave', handleMouseLeave);
    };
  }, [parcel.id, svgId]);

  // Update params when parcel changes
  useEffect(() => {
    setParams({
      soil_sand_pct: parcel.planningParams?.soil_sand_pct ?? defaultParams?.soil_sand_pct ?? 45,
      soil_clay_pct: parcel.planningParams?.soil_clay_pct ?? defaultParams?.soil_clay_pct ?? 20,
      aqi_mean: parcel.planningParams?.aqi_mean ?? defaultParams?.aqi_mean ?? 75,
      impervious_mean: parcel.planningParams?.impervious_mean ?? defaultParams?.impervious_mean ?? 0.5,
    });
  }, [parcel.planningParams, defaultParams]);

  const handleChange = (key: keyof PlanningParameters, value: string) => {
    const numValue = parseFloat(value);
    if (isNaN(numValue)) return;

    const newParams = { ...params, [key]: numValue };
    setParams(newParams);
    onParamsChange(parcel.id, newParams);
  };

  const handleReset = () => {
    const resetParams: PlanningParameters = {
      soil_sand_pct: defaultParams?.soil_sand_pct ?? 45,
      soil_clay_pct: defaultParams?.soil_clay_pct ?? 20,
      aqi_mean: defaultParams?.aqi_mean ?? 75,
      impervious_mean: defaultParams?.impervious_mean ?? 0.5,
    };
    setParams(resetParams);
    onParamsChange(parcel.id, resetParams);
  };

  // Determine if we should show land use info or parameter editor
  const hasResults = suitabilityScores !== undefined || landUseAssignment !== undefined;
  
  // Get the land use type (from assignment or dominant from scores)
  const getLandUseType = (): { type: LandUseAssignment; label: string; icon: React.ComponentType<any>; color: string } | null => {
    if (landUseAssignment) {
      const types = {
        residential: { label: 'Residential', icon: Home, color: '#22c55e' },
        commercial: { label: 'Commercial', icon: Building, color: '#3b82f6' },
        industrial: { label: 'Industrial', icon: Factory, color: '#ef4444' },
        green: { label: 'Green Space', icon: Leaf, color: '#10b981' },
      };
      return { type: landUseAssignment, ...types[landUseAssignment] };
    }
    
    if (suitabilityScores) {
      const scores = [
        { type: 'residential' as LandUseAssignment, value: suitabilityScores.residential },
        { type: 'commercial' as LandUseAssignment, value: suitabilityScores.commercial },
        { type: 'industrial' as LandUseAssignment, value: suitabilityScores.industrial },
        { type: 'green' as LandUseAssignment, value: suitabilityScores.green },
      ];
      const dominant = scores.reduce((max, current) => 
        current.value > max.value ? current : max
      );
      
      const types = {
        residential: { label: 'Residential', icon: Home, color: '#22c55e' },
        commercial: { label: 'Commercial', icon: Building, color: '#3b82f6' },
        industrial: { label: 'Industrial', icon: Factory, color: '#ef4444' },
        green: { label: 'Green Space', icon: Leaf, color: '#10b981' },
      };
      return { type: dominant.type, ...types[dominant.type] };
    }
    
    return null;
  };

  const landUseInfo = getLandUseType();

  if (!isVisible) return null;

  return (
    <div
      ref={tooltipRef}
      className="fixed z-50 w-80 bg-[#0F1F3D] border border-[#1a2f4d] rounded-lg shadow-xl p-4"
      style={{
        left: `${position.x}px`,
        top: `${position.y}px`,
        transform: 'translate(-50%, -100%)',
        marginTop: '-10px',
      }}
      onMouseEnter={() => setIsVisible(true)}
      onMouseLeave={() => setIsVisible(false)}
    >
      <div className="flex items-center justify-between mb-3">
        <h4 className="font-semibold text-[#4FFFA7] text-sm">Parcel {parcel.id}</h4>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => setIsVisible(false)}
          className="h-6 w-6 text-[#D8E2F0]/70 hover:text-[#D8E2F0]"
        >
          <X className="h-4 w-4" />
        </Button>
      </div>

      {hasResults && landUseInfo ? (
        // Show land use info and suitability scores
        <div className="space-y-3">
          {/* Land Use Type */}
          <div className="flex items-center gap-2 p-2 rounded-lg bg-[#0A1630] border border-[#1a2f4d]">
            <landUseInfo.icon className="w-5 h-5" style={{ color: landUseInfo.color }} />
            <div className="flex-1">
              <div className="text-xs text-[#D8E2F0]/70">Land Use Type</div>
              <div className="text-sm font-semibold" style={{ color: landUseInfo.color }}>
                {landUseInfo.label}
              </div>
            </div>
          </div>

          {/* Color Meaning */}
          <div className="space-y-1">
            <Label className="text-xs text-[#D8E2F0]/70">Color Meaning</Label>
            <div className="text-xs text-[#D8E2F0]">
              This parcel is colored <span style={{ color: landUseInfo.color }} className="font-semibold">{landUseInfo.label.toLowerCase()}</span> because it has the highest suitability for this land use type.
            </div>
          </div>

          {/* Suitability Scores */}
          {suitabilityScores && (
            <div className="space-y-2">
              <Label className="text-xs text-[#D8E2F0]/70">Suitability Scores (%)</Label>
              
              {/* Residential */}
              <div className="flex items-center justify-between p-2 rounded bg-[#0A1630] border border-[#1a2f4d]">
                <div className="flex items-center gap-2">
                  <Home className="w-4 h-4 text-[#22c55e]" />
                  <span className="text-xs text-[#D8E2F0]">Residential</span>
                </div>
                <span className="text-sm font-semibold text-[#22c55e]">
                  {(suitabilityScores.residential * 100).toFixed(1)}%
                </span>
              </div>

              {/* Commercial */}
              <div className="flex items-center justify-between p-2 rounded bg-[#0A1630] border border-[#1a2f4d]">
                <div className="flex items-center gap-2">
                  <Building className="w-4 h-4 text-[#3b82f6]" />
                  <span className="text-xs text-[#D8E2F0]">Commercial</span>
                </div>
                <span className="text-sm font-semibold text-[#3b82f6]">
                  {(suitabilityScores.commercial * 100).toFixed(1)}%
                </span>
              </div>

              {/* Industrial */}
              <div className="flex items-center justify-between p-2 rounded bg-[#0A1630] border border-[#1a2f4d]">
                <div className="flex items-center gap-2">
                  <Factory className="w-4 h-4 text-[#ef4444]" />
                  <span className="text-xs text-[#D8E2F0]">Industrial</span>
                </div>
                <span className="text-sm font-semibold text-[#ef4444]">
                  {(suitabilityScores.industrial * 100).toFixed(1)}%
                </span>
              </div>

              {/* Green */}
              <div className="flex items-center justify-between p-2 rounded bg-[#0A1630] border border-[#1a2f4d]">
                <div className="flex items-center gap-2">
                  <Leaf className="w-4 h-4 text-[#10b981]" />
                  <span className="text-xs text-[#D8E2F0]">Green Space</span>
                </div>
                <span className="text-sm font-semibold text-[#10b981]">
                  {(suitabilityScores.green * 100).toFixed(1)}%
                </span>
              </div>
            </div>
          )}
        </div>
      ) : (
        // Show parameter editor (original behavior)
        <div className="space-y-3">
          {/* Location (read-only) */}
          <div className="space-y-1">
            <Label className="text-xs text-[#D8E2F0]/70">Location (read-only)</Label>
            <div className="text-xs text-[#D8E2F0]">
              Lon: {parcel.centroid.x.toFixed(2)}, Lat: {parcel.centroid.y.toFixed(2)}
            </div>
          </div>

          {/* Soil Sand Percentage */}
          <div className="space-y-1">
            <Label htmlFor={`sand-${parcel.id}`} className="text-xs text-[#D8E2F0]">
              Soil Sand (%)
            </Label>
            <Input
              id={`sand-${parcel.id}`}
              type="number"
              min="10"
              max="80"
              step="0.1"
              value={params.soil_sand_pct ?? ''}
              onChange={(e) => handleChange('soil_sand_pct', e.target.value)}
              className="h-7 bg-[#0A1630] border-[#1a2f4d] text-[#D8E2F0] text-xs"
            />
          </div>

          {/* Soil Clay Percentage */}
          <div className="space-y-1">
            <Label htmlFor={`clay-${parcel.id}`} className="text-xs text-[#D8E2F0]">
              Soil Clay (%)
            </Label>
            <Input
              id={`clay-${parcel.id}`}
              type="number"
              min="5"
              max="40"
              step="0.1"
              value={params.soil_clay_pct ?? ''}
              onChange={(e) => handleChange('soil_clay_pct', e.target.value)}
              className="h-7 bg-[#0A1630] border-[#1a2f4d] text-[#D8E2F0] text-xs"
            />
          </div>

          {/* Air Quality Index */}
          <div className="space-y-1">
            <Label htmlFor={`aqi-${parcel.id}`} className="text-xs text-[#D8E2F0]">
              Air Quality Index (AQI)
            </Label>
            <Input
              id={`aqi-${parcel.id}`}
              type="number"
              min="20"
              max="200"
              step="1"
              value={params.aqi_mean ?? ''}
              onChange={(e) => handleChange('aqi_mean', e.target.value)}
              className="h-7 bg-[#0A1630] border-[#1a2f4d] text-[#D8E2F0] text-xs"
            />
          </div>

          {/* Impervious Surface */}
          <div className="space-y-1">
            <Label htmlFor={`impervious-${parcel.id}`} className="text-xs text-[#D8E2F0]">
              Impervious Surface (0-1)
            </Label>
            <Input
              id={`impervious-${parcel.id}`}
              type="number"
              min="0"
              max="1"
              step="0.01"
              value={params.impervious_mean ?? ''}
              onChange={(e) => handleChange('impervious_mean', e.target.value)}
              className="h-7 bg-[#0A1630] border-[#1a2f4d] text-[#D8E2F0] text-xs"
            />
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={handleReset}
            className="w-full mt-2 border-[#1a2f4d] text-[#D8E2F0] hover:bg-[#1a2f4d] text-xs h-7"
          >
            Reset to Defaults
          </Button>
        </div>
      )}
    </div>
  );
}

