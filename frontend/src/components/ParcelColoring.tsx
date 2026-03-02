import { useEffect } from 'react';
import { ParcelSuitabilityScores, LandUseAssignment } from '../types';

interface ParcelColoringProps {
  svgId: string;
  scores: Map<string, ParcelSuitabilityScores>;
  colorMode: 'residential' | 'commercial' | 'industrial' | 'green' | 'best' | 'dominant' | 'land_use_plan' | 'environmental_risk';
  landUsePlan?: Map<string, LandUseAssignment>;
}

/**
 * D3 - Component to color-code parcels based on suitability scores.
 * 
 * Color modes:
 * - 'dominant': D3 - Color gradient showing dominant (highest) suitability score per parcel
 * - 'residential': Color by residential suitability (green = high, red = low)
 * - 'commercial': Color by commercial suitability
 * - 'industrial': Color by industrial suitability
 * - 'green': Color by green space suitability
 * - 'best': Color by the highest suitability score (multi-color)
 */
export function ParcelColoring({
  svgId,
  scores,
  colorMode,
  landUsePlan,
}: ParcelColoringProps) {
  useEffect(() => {
    const svgElement = document.getElementById(svgId);
    if (!svgElement) return;

    const polygons = svgElement.querySelectorAll('polygon');

    polygons.forEach((poly) => {
      const id = poly.getAttribute('id') || '';
      if (!id) return;

      // Land use plan mode: color by assigned land use type
      if (colorMode === 'land_use_plan' && landUsePlan) {
        const assignment = landUsePlan.get(id);
        if (assignment) {
          let fillColor: string;
          let strokeColor: string;
          switch (assignment) {
            case 'residential':
              fillColor = '#22c55e'; // Green
              strokeColor = '#16a34a';
              break;
            case 'commercial':
              fillColor = '#3b82f6'; // Blue
              strokeColor = '#2563eb';
              break;
            case 'industrial':
              fillColor = '#ef4444'; // Red
              strokeColor = '#dc2626';
              break;
            case 'green':
              fillColor = '#10b981'; // Emerald green
              strokeColor = '#059669';
              break;
            default:
              fillColor = '#808080';
              strokeColor = '#555';
          }
          poly.setAttribute('fill', fillColor);
          poly.setAttribute('stroke', strokeColor);
          poly.setAttribute('stroke-width', '2');
          poly.setAttribute('opacity', '0.9');
          return;
        }
      }

      const parcelScores = scores.get(id);
      if (!parcelScores) {
        // No scores available - use default gray
        poly.setAttribute('fill', '#808080');
        poly.setAttribute('stroke', '#555');
        poly.setAttribute('stroke-width', '2');
        poly.setAttribute('opacity', '0.5');
        return;
      }

      let fillColor: string;
      let strokeColor: string;
      let strokeWidth: string;
      let opacity: string;
      let dominantType: string = '';

      if (colorMode === 'dominant') {
        // D3: Find the dominant (highest) suitability type and its score
        const { residential, commercial, industrial, green } = parcelScores;
        const scores = [
          { type: 'residential', value: residential },
          { type: 'commercial', value: commercial },
          { type: 'industrial', value: industrial },
          { type: 'green', value: green },
        ];
        
        // Find the dominant type (highest score)
        const dominant = scores.reduce((max, current) => 
          current.value > max.value ? current : max
        );
        
        dominantType = dominant.type;
        const dominantScore = dominant.value;
        
        // D3: Use color gradient based on dominant type and score intensity
        // Higher scores = brighter/more saturated colors
        // Lower scores = darker/more muted colors
        switch (dominantType) {
          case 'residential':
            // Green gradient: light green (high) to dark green (low)
            fillColor = getGradientColor(dominantScore, '#86efac', '#166534', '#065f46');
            strokeColor = '#22c55e';
            break;
          case 'commercial':
            // Blue gradient: light blue (high) to dark blue (low)
            fillColor = getGradientColor(dominantScore, '#93c5fd', '#1e3a8a', '#1e40af');
            strokeColor = '#3b82f6';
            break;
          case 'industrial':
            // Orange gradient: light orange (high) to dark orange (low)
            fillColor = getGradientColor(dominantScore, '#fbbf24', '#78350f', '#92400e');
            strokeColor = '#f59e0b';
            break;
          case 'green':
            // Emerald gradient: light emerald (high) to dark emerald (low)
            fillColor = getGradientColor(dominantScore, '#6ee7b7', '#064e3b', '#065f46');
            strokeColor = '#10b981';
            break;
          default:
            fillColor = '#808080';
            strokeColor = '#555';
        }
        
        // Store dominant type as data attribute for tooltips/legends
        poly.setAttribute('data-dominant-type', dominantType);
        poly.setAttribute('data-dominant-score', dominantScore.toFixed(3));
        
        strokeWidth = '2';
        opacity = String(0.7 + dominantScore * 0.3); // Opacity: 0.7 to 1.0 based on score
      } else if (colorMode === 'best') {
        // Find the best (highest) suitability score
        const { residential, commercial, industrial, green } = parcelScores;
        const maxScore = Math.max(residential, commercial, industrial, green);
        
        if (maxScore === residential) {
          fillColor = getColorForScore(residential, '#4ade80', '#ef4444'); // green to red
          strokeColor = '#22c55e';
        } else if (maxScore === commercial) {
          fillColor = getColorForScore(commercial, '#3b82f6', '#1e40af'); // blue shades
          strokeColor = '#2563eb';
        } else if (maxScore === industrial) {
          fillColor = getColorForScore(industrial, '#f59e0b', '#92400e'); // orange shades
          strokeColor = '#d97706';
        } else {
          fillColor = getColorForScore(green, '#10b981', '#065f46'); // green shades
          strokeColor = '#059669';
        }
        strokeWidth = '2';
        opacity = '0.9';
      } else {
        // Single mode: color by specific suitability type
        const score: number = (() => {
          switch (colorMode) {
            case 'residential':
              return parcelScores.residential;
            case 'commercial':
              return parcelScores.commercial;
            case 'industrial':
              return parcelScores.industrial;
            case 'green':
              return parcelScores.green;
            case 'environmental_risk':
              // If environmental risk is part of parcelScores, use it; otherwise fallback to 0
              return (parcelScores as any).environmental_risk ?? 0;
            default:
              return 0;
          }
        })();
        
        switch (colorMode) {
          case 'residential':
            fillColor = getColorForScore(score, '#4ade80', '#ef4444'); // green to red
            strokeColor = '#22c55e';
            break;
          case 'commercial':
            fillColor = getColorForScore(score, '#3b82f6', '#1e40af'); // blue shades
            strokeColor = '#2563eb';
            break;
          case 'industrial':
            fillColor = getColorForScore(score, '#f59e0b', '#92400e'); // orange shades
            strokeColor = '#d97706';
            break;
          case 'green':
            fillColor = getColorForScore(score, '#10b981', '#065f46'); // green shades
            strokeColor = '#059669';
            break;
          case 'environmental_risk':
            // High risk (1.0) = Red, Low risk (0.0) = Green
            fillColor = getColorForScore(score, '#ef4444', '#22c55e'); 
            strokeColor = '#b91c1c';
            break;
          default:
            fillColor = '#808080';
            strokeColor = '#555';
        }
        strokeWidth = '2';
        opacity = String(0.6 + score * 0.4); // Opacity based on score (0.6 to 1.0)
      }

      poly.setAttribute('fill', fillColor);
      poly.setAttribute('stroke', strokeColor);
      poly.setAttribute('stroke-width', strokeWidth);
      poly.setAttribute('opacity', opacity);
      poly.style.transition = 'fill 0.3s ease, opacity 0.3s ease';
    });
  }, [svgId, scores, colorMode, landUsePlan]);

  return null; // This component doesn't render anything directly
}

/**
 * D3 - Get gradient color for dominant suitability score.
 * Uses a three-color gradient: high (bright) -> mid -> low (dark)
 * This creates a more visually distinct gradient.
 */
function getGradientColor(
  score: number,
  highColor: string,  // Bright color for high scores (0.8-1.0)
  midColor: string,   // Medium color for mid scores (0.4-0.8)
  lowColor: string    // Dark color for low scores (0.0-0.4)
): string {
  const clampedScore = Math.max(0, Math.min(1, score));

  const highRgb = hexToRgb(highColor);
  const midRgb = hexToRgb(midColor);
  const lowRgb = hexToRgb(lowColor);

  if (!highRgb || !midRgb || !lowRgb) {
    return '#808080';
  }

  let r: number, g: number, b: number;

  if (clampedScore >= 0.6) {
    // High range: interpolate between mid and high
    const t = (clampedScore - 0.6) / 0.4; // Normalize to [0, 1] for high range
    r = Math.round(midRgb.r + (highRgb.r - midRgb.r) * t);
    g = Math.round(midRgb.g + (highRgb.g - midRgb.g) * t);
    b = Math.round(midRgb.b + (highRgb.b - midRgb.b) * t);
  } else {
    // Low to mid range: interpolate between low and mid
    const t = clampedScore / 0.6; // Normalize to [0, 1] for low-mid range
    r = Math.round(lowRgb.r + (midRgb.r - lowRgb.r) * t);
    g = Math.round(lowRgb.g + (midRgb.g - lowRgb.g) * t);
    b = Math.round(lowRgb.b + (midRgb.b - lowRgb.b) * t);
  }

  return `rgb(${r}, ${g}, ${b})`;
}

/**
 * Helper function to interpolate color based on score (0-1).
 * Returns a color between lowColor (score=0) and highColor (score=1).
 */
function getColorForScore(
  score: number,
  highColor: string,
  lowColor: string
): string {
  // Clamp score to [0, 1]
  const clampedScore = Math.max(0, Math.min(1, score));

  // Convert hex colors to RGB
  const highRgb = hexToRgb(highColor);
  const lowRgb = hexToRgb(lowColor);

  if (!highRgb || !lowRgb) {
    return '#808080'; // Fallback gray
  }

  // Interpolate between low and high colors
  const r = Math.round(lowRgb.r + (highRgb.r - lowRgb.r) * clampedScore);
  const g = Math.round(lowRgb.g + (highRgb.g - lowRgb.g) * clampedScore);
  const b = Math.round(lowRgb.b + (highRgb.b - lowRgb.b) * clampedScore);

  return `rgb(${r}, ${g}, ${b})`;
}

/**
 * Convert hex color to RGB.
 */
function hexToRgb(hex: string): { r: number; g: number; b: number } | null {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  return result
    ? {
        r: parseInt(result[1], 16),
        g: parseInt(result[2], 16),
        b: parseInt(result[3], 16),
      }
    : null;
}

