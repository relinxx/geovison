import { useState, useEffect, useRef } from 'react';

interface ParcelSelectionProps {
  onSelectionChange?: (selectedIds: string[]) => void;
  svgId?: string;
  hasSuitabilityScores?: boolean; // If true, don't override colors (coloring is handled by ParcelColoring)
}

export function ParcelSelection({ onSelectionChange, svgId = 'parcel-svg', hasSuitabilityScores = false }: ParcelSelectionProps) {
  const [selected, setSelected] = useState<string[]>([]);
  const handlersRef = useRef<Map<string, (e: Event) => void>>(new Map());

  useEffect(() => {
    const svgElement = document.getElementById(svgId);
    if (!svgElement) return;

    const polygons = svgElement.querySelectorAll('polygon');
    
    // Set default gray fill for all polygons and add click handlers
    polygons.forEach((poly) => {
      const id = poly.getAttribute('id') || '';
      if (!id) return;

      // Set default styling
      poly.setAttribute('fill', 'gray');
      poly.setAttribute('stroke', '#555');
      poly.setAttribute('stroke-width', '2');
      poly.style.cursor = 'pointer';
      poly.style.transition = 'fill 0.2s ease';
      
      // Create click handler
      const handleClick = (e: Event) => {
        const target = e.target as SVGPolygonElement;
        const clickedId = target.getAttribute('id') || '';
        
        if (!clickedId) return;

        setSelected((prev) => {
          const isSelected = prev.includes(clickedId);
          let newSelected: string[];

          if (isSelected) {
            // Remove from selection
            newSelected = prev.filter((selectedId) => selectedId !== clickedId);
          } else {
            // Add to selection
            newSelected = [...prev, clickedId];
          }

          // Notify parent component
          if (onSelectionChange) {
            onSelectionChange(newSelected);
          }

          return newSelected;
        });
      };

      // Store handler reference for cleanup
      handlersRef.current.set(id, handleClick);
      poly.addEventListener('click', handleClick);
    });

    // Cleanup on unmount
    return () => {
      polygons.forEach((poly) => {
        const id = poly.getAttribute('id') || '';
        const handler = handlersRef.current.get(id);
        if (handler) {
          poly.removeEventListener('click', handler);
          handlersRef.current.delete(id);
        }
      });
    };
  }, [onSelectionChange, svgId]);

  // Update polygon colors when selection changes
  // Only override colors if suitability scores are not being used
  useEffect(() => {
    if (hasSuitabilityScores) {
      // When suitability scores are active, only change stroke for selected parcels
      const svgElement = document.getElementById(svgId);
      if (!svgElement) return;

      const polygons = svgElement.querySelectorAll('polygon');
      polygons.forEach((poly) => {
        const id = poly.getAttribute('id') || '';
        if (selected.includes(id)) {
          // Highlight selected parcels with thicker stroke, but keep fill color from suitability
          poly.setAttribute('stroke', '#3BC7F5');
          poly.setAttribute('stroke-width', '4');
        } else {
          // Reset stroke for unselected parcels
          poly.setAttribute('stroke-width', '2');
        }
      });
      return;
    }

    // Default behavior: change both fill and stroke
    const svgElement = document.getElementById(svgId);
    if (!svgElement) return;

    const polygons = svgElement.querySelectorAll('polygon');
    polygons.forEach((poly) => {
      const id = poly.getAttribute('id') || '';
      if (selected.includes(id)) {
        poly.setAttribute('fill', 'blue');
        poly.setAttribute('stroke', '#0066cc');
        poly.setAttribute('stroke-width', '3');
      } else {
        poly.setAttribute('fill', 'gray');
        poly.setAttribute('stroke', '#555');
        poly.setAttribute('stroke-width', '2');
      }
    });
  }, [selected, svgId, hasSuitabilityScores]);

  return null; // This component doesn't render anything, it just manages selection
}

