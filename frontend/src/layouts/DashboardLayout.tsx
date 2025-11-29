// Dashboard layout for home view
import { ReactNode } from 'react';
import { MetricsPanel } from '../components/panels/MetricsPanel';
import { StatusBar } from '../components/navigation/StatusBar';
import { Metrics } from '../types';

interface DashboardLayoutProps {
  metrics: Metrics;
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
    <>
      <MetricsPanel metrics={metrics} simulationTime={simulationTime} />
      <div className="flex-1 flex flex-col">
        {children}
        <StatusBar
          selectedRegion={selectedRegion}
          zones={zones}
        />
      </div>
    </>
  );
}
