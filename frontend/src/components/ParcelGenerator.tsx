import React, { useEffect, useState, useId } from "react";
import { ParcelSelection } from "./ParcelSelection";
import { Parcel } from "../types";

interface ParcelGeneratorProps {
  onParcelsChange?: (parcels: Parcel[]) => void;
  onSelectionChange?: (selectedIds: string[]) => void;
  onSvgIdChange?: (svgId: string) => void;
  hasSuitabilityScores?: boolean;
  className?: string;
}

export default function ParcelGenerator({ 
  onParcelsChange,
  onSelectionChange,
  onSvgIdChange,
  hasSuitabilityScores = false,
  className,
}: ParcelGeneratorProps) {
  const [svgLoaded, setSvgLoaded] = useState(false);
  const uniqueId = useId().replace(/:/g, '');
  const svgContainerId = `${uniqueId}-parcel-container`;
  const svgElementId = `${uniqueId}-parcel-svg`;

  useEffect(() => {
    // NOTE: Previously this component loaded parcels from a static SVG at /parcels.svg.
    // That SVG has been deprecated in favor of real, backend-driven parcel data.
    // If no parcels are provided by props, we simply render an empty container.
    if (onSvgIdChange) {
      onSvgIdChange(svgElementId);
    }

    // Mark SVG as loaded so ParcelSelection can attach to the interactive layer
    setSvgLoaded(true);
  }, [onParcelsChange, onSvgIdChange, svgContainerId, svgElementId]);

  function computeCentroid(points: [number, number][]): { x: number; y: number } {
    let x = 0, y = 0;
    points.forEach(([px, py]) => { x += px; y += py; });
    return { x: x / points.length, y: y / points.length };
  }

  return (
    <div className={className}>
      <div
        id={svgContainerId}
        className="w-full h-full"
      />
      
      {svgLoaded && (
        <ParcelSelection
          svgId={svgElementId}
          onSelectionChange={onSelectionChange}
          hasSuitabilityScores={hasSuitabilityScores}
        />
      )}
    </div>
  );
}
