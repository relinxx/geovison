// Main application layout
import { ReactNode } from 'react';
import { Sidebar } from '../components/navigation/Sidebar';
import { ViewType } from '../types';

interface MainLayoutProps {
  children: ReactNode;
  activeView: ViewType;
  onViewChange: (view: ViewType) => void;
}

export function MainLayout({
  children,
  activeView,
  onViewChange,
}: MainLayoutProps) {
  return (
    <div className="h-screen w-screen bg-[#0A1630] text-[#D8E2F0] flex overflow-hidden">
      <Sidebar activeView={activeView} onViewChange={onViewChange} />
      {children}
    </div>
  );
}
