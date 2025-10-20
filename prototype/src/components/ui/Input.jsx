import { cn } from '@/lib/utils'

export function Input({ className, ...props }) {
  return (
    <input
      className={cn(
        'w-full px-4 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-transparent transition-all',
        className
      )}
      {...props}
    />
  )
}

export function Label({ children, className, htmlFor, ...props }) {
  return (
    <label
      htmlFor={htmlFor}
      className={cn('block text-sm font-medium text-slate-700 mb-1', className)}
      {...props}
    >
      {children}
    </label>
  )
}

export function Select({ children, className, ...props }) {
  return (
    <select
      className={cn(
        'w-full px-4 py-2 rounded-lg border border-slate-300 focus:outline-none focus:ring-2 focus:ring-teal-500 focus:border-transparent transition-all bg-white',
        className
      )}
      {...props}
    >
      {children}
    </select>
  )
}
