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
    // Load SVG from public folder
    fetch('/parcels.svg')
      .then((response) => response.text())
      .then((svgText) => {
        const parser = new DOMParser();
        const svgDoc = parser.parseFromString(svgText, 'image/svg+xml');
        const svgElement = svgDoc.documentElement;
        
        // Get the container and inject the SVG
        const container = document.getElementById(svgContainerId);
        if (container) {
          container.innerHTML = '';
          container.appendChild(svgElement);
          
          // Set ID for ParcelSelection to find it
          svgElement.setAttribute('id', svgElementId);
          
          // Notify parent of SVG ID for coloring
          if (onSvgIdChange) {
            onSvgIdChange(svgElementId);
          }
          
          // Extract parcel data
          const polygonElements = svgElement.querySelectorAll("polygon");
          const result: Parcel[] = [];

          polygonElements.forEach((poly) => {
            const id = poly.getAttribute("id") || "";

            const rawPoints = poly
              .getAttribute("points")!
              .trim()
              .split(" ")
              .map((pair) => pair.split(",").map(Number) as [number, number]);

            const centroid = computeCentroid(rawPoints);
            result.push({ id, polygon: rawPoints, centroid });
          });

          setSvgLoaded(true);
          
          if (onParcelsChange) {
            onParcelsChange(result);
          }
        }
      })
      .catch((error) => {
        console.error('Error loading SVG:', error);
      });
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
