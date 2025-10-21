import { Map } from 'lucide-react'
import { cn } from '@/lib/utils'

export default function MapPlaceholder({ className, title = "Map View" }) {
  return (
    <div 
      className={cn(
        'bg-gradient-to-br from-slate-100 to-slate-200 rounded-xl border-2 border-dashed border-slate-300 flex flex-col items-center justify-center p-8',
        className
      )}
    >
      <Map className="w-16 h-16 text-slate-400 mb-4" />
      <p className="text-slate-600 font-medium">{title}</p>
      <p className="text-sm text-slate-500 mt-2">GIS Integration Placeholder</p>
    </div>
  )
}
