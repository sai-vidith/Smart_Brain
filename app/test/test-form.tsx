'use client'

import { useState } from 'react'
import { Check } from 'lucide-react'
import { Field, Problem, SubmitButton, useStart } from '@/components/form'
import { Avatar } from '@/components/person'
import { useInfo } from '@/lib/api'
import { cn } from '@/lib/utils'

export function TestForm(given: { url: string; task: string; goal: string; allowed: boolean }) {
    const { info, problem: offline } = useInfo()
    const { start, busy, problem } = useStart('test')
    const [people, setPeople] = useState(['lakshmi', 'arjun', 'joseph'])
    const [allowed, setAllowed] = useState(given.allowed)

    function submit(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault()
        const form = new FormData(event.currentTarget)
        const url = String(form.get('url'))
        start('/api/tests', { url, task: form.get('task'), goal_text: form.get('goal_text'), people, allowed }, url.replace(/^https?:\/\//, ''))
    }

    function toggle(id: string) {
        setPeople((now) => (now.includes(id) ? now.filter((p) => p !== id) : [...now, id]))
    }

    return (
        <form onSubmit={submit} className="space-y-8">
            <div className="glass-card grid gap-5 rounded-2xl p-6 md:grid-cols-2">
                <Field label="Your website" name="url" required inputMode="url" placeholder="https://yourshop.in" defaultValue={given.url} className="md:col-span-2" />
                <Field label="What should they try to do?" name="task" required minLength={5} maxLength={300} placeholder="Find the price of a haircut and book one" defaultValue={given.task} />
                <Field label="Words that show it worked (optional)" name="goal_text" maxLength={200} placeholder="Your booking is confirmed" defaultValue={given.goal}
                    hint="With this, Axon checks success on the page itself instead of trusting the AI." />
            </div>

            <fieldset>
                <legend className="mb-3 text-lg font-semibold">Who should visit?</legend>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {info?.people.map((p) => {
                        const on = people.includes(p.id)
                        return (
                            <label key={p.id} className={cn('glass-card flex cursor-pointer items-center gap-3 rounded-2xl p-4 transition-colors has-focus-visible:ring-2 has-focus-visible:ring-primary', on && 'glow-border')}>
                                <input type="checkbox" className="sr-only" checked={on} onChange={() => toggle(p.id)} />
                                <Avatar id={p.id} name={p.name} />
                                <span className="min-w-0 flex-1">
                                    <span className="block font-medium">{p.name}</span>
                                    <span className="block text-sm text-muted-foreground">{p.about}</span>
                                </span>
                                <span className={cn('flex size-6 items-center justify-center rounded-full border border-[#5A5A72]', on && 'border-primary bg-primary')}>
                                    {on && <Check className="size-4" />}
                                </span>
                            </label>
                        )
                    })}
                    {!info && !offline && [1, 2, 3].map((n) => <div key={n} className="glass-card h-20 animate-pulse rounded-2xl" />)}
                </div>
            </fieldset>

            <label className="flex cursor-pointer items-start gap-3">
                <input type="checkbox" checked={allowed} onChange={(e) => setAllowed(e.target.checked)} className="mt-0.5 size-6 shrink-0 accent-[#7350FF]" />
                <span>This is my website, or I have permission to test it.</span>
            </label>

            {info && !info.ai_ready && <Problem>Test users need an AI key, and this server has none yet. Set GROQ_API_KEY and restart it.</Problem>}
            <Problem>{problem || offline}</Problem>
            <SubmitButton busy={busy} disabled={!allowed || !people.length || !info?.ai_ready}>
                Send {people.length} test {people.length === 1 ? 'user' : 'users'}
            </SubmitButton>
        </form>
    )
}
