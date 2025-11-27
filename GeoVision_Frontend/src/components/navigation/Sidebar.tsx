import { Home, Layers, Users, Shield, Settings } from 'lucide-react';
import { ViewType } from '../../types';

interface SidebarProps {
  activeView: ViewType;
  onViewChange: (view: ViewType) => void;
}

export function Sidebar({ activeView, onViewChange }: SidebarProps) {
  const navItems: Array<{ id: ViewType; icon: typeof Home; label: string }> = [
    { id: 'home', icon: Home, label: 'Home' },
    { id: 'layers', icon: Layers, label: 'Layers' },
    { id: 'agents', icon: Users, label: 'Agents' },
    { id: 'constraints', icon: Shield, label: 'Constraints' },
    { id: 'settings', icon: Settings, label: 'Settings' },
  ];

  return (
    <div className="w-20 bg-[#0F1F3D] border-r border-[#1a2f4d] flex flex-col items-center py-6 gap-4">
      {navItems.map((item) => {
        const Icon = item.icon;
        const isActive = activeView === item.id;

        return (
          <button
            key={item.id}
            onClick={() => onViewChange(item.id)}
            className={`
              relative w-14 h-14 rounded-2xl flex items-center justify-center
              transition-all duration-300 group
              ${
                isActive
                  ? 'bg-[#4FFFA7]/10 shadow-[0_0_20px_rgba(79,255,167,0.3)]'
                  : 'hover:bg-[#1a2f4d] hover:shadow-[0_0_15px_rgba(59,199,245,0.2)]'
              }
            `}
            aria-label={item.label}
          >
            <Icon
              className={`w-6 h-6 transition-colors ${
                isActive
                  ? 'text-[#4FFFA7]'
                  : 'text-[#D8E2F0] group-hover:text-[#3BC7F5]'
              }`}
            />
            {isActive && (
              <div className="absolute -right-1 w-1 h-8 bg-[#4FFFA7] rounded-l-full shadow-[0_0_10px_rgba(79,255,167,0.6)]" />
            )}
          </button>
        );
      })}
    </div>
  );
}
