// Dashboard layout for home view
import { ReactNode } from 'react';
import { StatusBar } from '../components/navigation/StatusBar';

interface DashboardLayoutProps {
  metrics: any; // Kept for backward compatibility but not used
  simulationTime: number;
  selectedRegion: string;
  zones: any[];
  children: ReactNode;
}

export function DashboardLayout({
  metrics,
  simulationTime,
  selectedRegion,
  zones,
  children,
}: DashboardLayoutProps) {
  return (
    <div className="flex-1 flex flex-col">
      {children}
      <StatusBar
        selectedRegion={selectedRegion}
        zones={zones}
      />
    </div>
  );
}
