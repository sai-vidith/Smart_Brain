'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { motion } from 'framer-motion'
import { Globe, Users } from 'lucide-react'
import { AxonIcon } from '@/components/ui/icons'
import { useRecent } from '@/lib/recent'
import { cn } from '@/lib/utils'

const PLACES = [
    { href: '/test', label: 'Test users', icon: Users },
    { href: '/scout', label: 'Web scout', icon: Globe },
]

/** The frame around every working page: a sidebar on a computer, a top bar on a phone. */
export function Shell({ children }: { children: React.ReactNode }) {
    const pathname = usePathname()
    const recent = useRecent()

    return (
        <div className="min-h-screen md:flex">
            <aside className="sticky top-0 z-40 shrink-0 border-border bg-card/90 backdrop-blur-xl max-md:border-b md:flex md:h-screen md:w-64 md:flex-col md:border-r">
                <div className="pointer-events-none absolute inset-x-0 top-0 h-32 bg-gradient-to-b from-primary/10 to-transparent" />
                <div className="relative flex items-center gap-2 px-4 max-md:h-14 md:contents">
                    <Link href="/" className="flex items-center gap-3 md:h-16 md:border-b md:border-border md:px-5">
                        <AxonIcon size={34} />
                        <span className="text-lg font-bold tracking-tight max-sm:sr-only">Axon</span>
                    </Link>
                    <nav aria-label="Main" className="flex gap-1 max-md:ml-auto md:flex-col md:px-3 md:py-4">
                        {PLACES.map(({ href, label, icon: Icon }) => {
                            const active = pathname === href
                            return (
                                <Link key={href} href={href} aria-current={active ? 'page' : undefined}
                                    className={cn('relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors',
                                        active ? 'text-white' : 'text-muted-foreground hover:bg-white/[0.04] hover:text-foreground')}>
                                    {active && (
                                        <motion.span layoutId="place" transition={{ type: 'spring', bounce: 0.2, duration: 0.5 }}
                                            className="absolute inset-0 rounded-xl border border-primary/30 bg-gradient-to-r from-primary/25 to-primary/5" />
                                    )}
                                    <Icon className={cn('relative size-5 shrink-0', active && 'text-[#A594FF]')} />
                                    <span className="relative">{label}</span>
                                </Link>
                            )
                        })}
                    </nav>
                </div>
                {recent.length > 0 && (
                    <div className="relative min-h-0 flex-1 overflow-y-auto px-3 pb-4 max-md:hidden">
                        <h2 className="px-3 py-2 text-xs font-medium text-muted-foreground">Your recent runs</h2>
                        {recent.map((r) => (
                            <Link key={r.id} href={`/run/${r.id}`} title={r.label}
                                className={cn('flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-white/[0.04]',
                                    pathname === `/run/${r.id}` ? 'bg-white/[0.06] text-foreground' : 'text-muted-foreground')}>
                                {r.kind === 'test' ? <Users className="size-3.5 shrink-0" /> : <Globe className="size-3.5 shrink-0" />}
                                <span className="truncate">{r.label}</span>
                            </Link>
                        ))}
                    </div>
                )}
            </aside>
            <main className="min-w-0 flex-1 px-4 py-8 sm:px-8 lg:px-12">
                <div className="mx-auto max-w-5xl">{children}</div>
            </main>
        </div>
    )
}
