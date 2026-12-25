'use client'

import { useId, useState } from 'react'
import { useRouter } from 'next/navigation'
import { Loader2 } from 'lucide-react'
import { request } from '@/lib/api'
import { remember } from '@/lib/recent'
import { cn } from '@/lib/utils'

export const boxStyle =
    'h-12 w-full rounded-xl border border-[#3A3A52] bg-white/[0.03] px-4 text-base text-foreground placeholder:text-[#8A8A99] focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/50'

export function Field({ label, hint, className, ...box }: { label: string; hint?: string } & React.ComponentProps<'input'>) {
    const id = useId()
    return (
        <div className={className}>
            <label htmlFor={id} className="mb-1.5 block text-sm font-medium">{label}</label>
            <input id={id} aria-describedby={hint ? `${id}-hint` : undefined} className={boxStyle} {...box} />
            {hint && <p id={`${id}-hint`} className="mt-1.5 text-sm text-muted-foreground">{hint}</p>}
        </div>
    )
}

export function SubmitButton({ busy, children, disabled, className }: {
    busy: boolean; children: React.ReactNode; disabled?: boolean; className?: string
}) {
    return (
        <button disabled={busy || disabled}
            className={cn('btn-primary inline-flex h-12 items-center justify-center gap-2 rounded-xl px-7 font-medium disabled:pointer-events-none disabled:opacity-50', className)}>
            {busy && <Loader2 className="size-4 animate-spin" />}
            {children}
        </button>
    )
}

export function Problem({ children }: { children: string }) {
    if (!children) return null
    return <p role="alert" className="rounded-xl border border-red-400/30 bg-red-500/10 px-4 py-3 text-sm text-red-200">{children}</p>
}

/** Start a run on the server, remember its link in this browser, then open it. */
export function useStart(kind: string) {
    const router = useRouter()
    const [busy, setBusy] = useState(false)
    const [problem, setProblem] = useState('')
    async function start(path: string, body: object, label: string) {
        setBusy(true)
        setProblem('')
        try {
            const { id } = await request<{ id: string }>(path, body)
            remember({ id, kind, label })
            router.push(`/run/${id}`)
        } catch (error) {
            setProblem((error as Error).message)
            setBusy(false)
        }
    }
    return { start, busy, problem }
}
