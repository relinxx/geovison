import { LucideIcon } from 'lucide-react';

interface PlaceholderPageProps {
  icon: LucideIcon;
  title: string;
  description: string;
  color: string;
}

export function PlaceholderPage({
  icon: Icon,
  title,
  description,
  color,
}: PlaceholderPageProps) {
  return (
    <div className="flex-1 flex items-center justify-center">
      <div className="text-center space-y-4">
        <Icon className="w-16 h-16 mx-auto" style={{ color }} />
        <h2 className="text-2xl" style={{ color }}>
          {title}
        </h2>
        <p className="text-[#D8E2F0]/60">{description}</p>
      </div>
    </div>
  );
}
