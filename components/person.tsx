import { cn } from '@/lib/utils'

const COLOURS: Record<string, string> = {
    lakshmi: 'from-fuchsia-500 to-purple-700',
    arjun: 'from-sky-500 to-indigo-700',
    joseph: 'from-amber-500 to-orange-700',
    meera: 'from-emerald-500 to-teal-700',
    ravi: 'from-rose-500 to-pink-700',
}

export function Avatar({ id, name, className }: { id: string; name: string; className?: string }) {
    return (
        <span aria-hidden className={cn('flex size-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br text-sm font-bold text-white', COLOURS[id], className)}>
            {name[0]}
        </span>
    )
}
