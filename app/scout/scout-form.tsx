'use client'

import { useState } from 'react'
import { MessageCircleQuestion, Table2 } from 'lucide-react'
import { boxStyle, Field, Problem, SubmitButton, useStart } from '@/components/form'
import { useInfo } from '@/lib/api'
import { cn } from '@/lib/utils'

const MODES = [
    { id: 'ask', label: 'Ask a question', icon: MessageCircleQuestion },
    { id: 'collect', label: 'Collect a table', icon: Table2 },
] as const

export function ScoutForm() {
    const { info, problem: offline } = useInfo()
    const [mode, setMode] = useState<'ask' | 'collect'>('ask')
    const { start, busy, problem } = useStart(mode)

    function submit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        if (mode === 'ask') {
            const question = String(form.get('question'))
            start('/api/questions', { question, thorough: form.has('thorough') }, question)
            return
        }
        const url = String(form.get('url'))
        const fields = String(form.get('fields')).split(',').map((f) => f.trim()).filter(Boolean)
        start('/api/collections', { url, fields, max_pages: Number(form.get('max_pages')) }, url.replace(/^https?:\/\//, ''))
    }

    return (
        <form onSubmit={submit} className="space-y-6">
            <div role="group" aria-label="What to do" className="inline-flex gap-1 rounded-2xl border border-border bg-card p-1">
                {MODES.map(({ id, label, icon: Icon }) => (
                    <button key={id} type="button" aria-pressed={mode === id} onClick={() => setMode(id)}
                        className={cn('flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium transition-colors',
                            mode === id ? 'bg-primary/25 text-white' : 'text-muted-foreground hover:text-foreground')}>
                        <Icon className="size-4" />{label}
                    </button>
                ))}
            </div>

            {mode === 'ask' ? (
                <div className="glass-card rounded-2xl p-6">
                    <label htmlFor="question" className="mb-1.5 block text-sm font-medium">Your question</label>
                    <textarea id="question" name="question" required minLength={5} maxLength={500} rows={3}
                        placeholder="Which Indian cities have free public health clinics, and what do they treat?"
                        className={cn(boxStyle, 'h-auto resize-y py-3')} />
                    <label className="mt-4 flex cursor-pointer items-start gap-3">
                        <input type="checkbox" name="thorough" className="mt-0.5 size-6 shrink-0 accent-[#7350FF]" />
                        <span>Search thoroughly<span className="block text-sm text-muted-foreground">Opens up to 60 pages instead of 15. Takes a few minutes.</span></span>
                    </label>
                    {info && <p className="mt-4 text-sm text-muted-foreground">Searches {info.sources.join(', ')}, then follows links from the pages it opens.</p>}
                </div>
            ) : (
                <div className="glass-card grid gap-5 rounded-2xl p-6 md:grid-cols-[1fr_9rem]">
                    <Field label="Start page" name="url" required inputMode="url" placeholder="https://example.com/shop" />
                    <Field label="Most pages" name="max_pages" type="number" min={1} max={20} defaultValue={5} />
                    <Field label="What to collect" name="fields" required placeholder="name, price, rating" className="md:col-span-2"
                        hint="Up to 8 columns, with commas between them. Scout follows next pages and obeys the site’s robots.txt." />
                </div>
            )}
            {info && !info.ai_ready && (
                <p className="text-sm text-muted-foreground">
                    This server has no AI key yet. Scout still works, but it shows the best quotes instead of a written answer, and reads only tables and built-in page data.
                </p>
            )}
            <Problem>{problem || offline}</Problem>
            <SubmitButton busy={busy}>{mode === 'ask' ? 'Find the answer' : 'Collect'}</SubmitButton>
        </form>
    )
}
