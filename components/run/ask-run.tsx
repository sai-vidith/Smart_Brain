'use client'

import { Archive, Check, ExternalLink, Loader2, Minus, Search } from 'lucide-react'
import { type Claim, type Run, type RunEvent, useEventsOf } from '@/lib/api'

type Plan = { searches: string[]; follow_up?: boolean }
type Found = { source: string; query: string; found: number; failed: boolean }
type Opened = { url: string; title: string; source: string; status: string; words: number; date: string; helpful: boolean }
type Summary = { pages_read: number; helpful: number; last: number; last_helpful: number }
type Answer = Summary & { claims: Claim[]; dropped: number }
type Quotes = Summary & { quotes: Omit<Claim, 'text'>[] }

export const PAGE_STATUS: Record<string, string> = {
    read: 'Read live', browser: 'Read live in a browser', archived: 'Gone, read from the Wayback Machine',
    robots: 'The site asks bots to stay out', summary: 'Could not open, used the search summary', failed: 'Could not open',
}

const NO_SOURCES = 'None of the search sources answered just now. Please try again in a few minutes.'

function site(url: string) {
    try {
        return new URL(url).hostname.replace(/^www\./, '')
    } catch {
        return url
    }
}

/** Links come from strangers' pages, so only real web links are ever made clickable. */
export function SafeLink({ url, children, className }: { url: string; children: React.ReactNode; className?: string }) {
    if (!/^https?:\/\//i.test(url)) return <span className={className}>{children}</span>
    return <a href={url} target="_blank" rel="noopener noreferrer nofollow" className={className}>{children}</a>
}

export function AskRun({ run, events, ended }: { run: Run; events: RunEvent[]; ended: boolean }) {
    const plans = useEventsOf<Plan>(events, 'plan')
    const searches = useEventsOf<Found>(events, 'search')
    const pages = useEventsOf<Opened>(events, 'page')
    const answer = useEventsOf<Answer>(events, 'answer')[0]
    const quotes = useEventsOf<Quotes>(events, 'quotes')[0]
    const read = pages.filter((p) => p.words > 0).length
    const summary = answer ?? quotes
    const shown = [...pages].sort((a, b) => Number(b.helpful) - Number(a.helpful))

    const allFailed = searches.length > 0 && searches.every((s) => s.failed)
    const sources = Object.entries(
        searches.reduce<Record<string, { found: number; failed: boolean }>>((all, s) => {
            const old = all[s.source] ?? { found: 0, failed: true }
            all[s.source] = { found: old.found + s.found, failed: old.failed && s.failed }
            return all
        }, {}),
    )

    return (
        <>
            <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{run.input.question}</h1>

            {answer && (
                <section className="glass-card glow-border space-y-5 rounded-2xl p-6">
                    {answer.claims.length === 0 && <p className="text-lg">{allFailed ? NO_SOURCES : `Scout read ${answer.pages_read} pages and found no answer it could back with a quote. Try asking in a different way.`}</p>}
                    {answer.claims.map((c, i) => (
                        <div key={i}>
                            <p className="text-lg leading-relaxed">{c.text}</p>
                            <blockquote className="mt-2 border-l-2 border-primary/60 pl-4 text-sm text-muted-foreground">
                                “{c.quote}”{' '}
                                <SafeLink url={c.url} className="whitespace-nowrap text-[#B9ACFF] underline underline-offset-4">{site(c.url)}</SafeLink>
                            </blockquote>
                        </div>
                    ))}
                    <p className="border-t border-border pt-4 text-sm text-muted-foreground">
                        Every quote was found word for word on its page.
                        {answer.dropped > 0 && ` ${answer.dropped} ${answer.dropped === 1 ? 'line was' : 'lines were'} removed because the quote was not there.`}
                        {' '}A real quote can still be misread, so open the page for anything important.
                    </p>
                </section>
            )}

            {quotes && (
                <section className="space-y-3">
                    <h2 className="text-xl font-semibold">Best passages</h2>
                    {quotes.quotes.length === 0 && <p className="glass-card rounded-2xl p-5">{allFailed ? NO_SOURCES : 'Scout could not find a page about this. Try different words.'}</p>}
                    {quotes.quotes.map((q, i) => (
                        <blockquote key={i} className="glass-card rounded-2xl p-5">
                            <p>{q.quote}</p>
                            <SafeLink url={q.url} className="mt-3 inline-block text-sm text-[#B9ACFF] underline underline-offset-4">{q.title || site(q.url)}</SafeLink>
                        </blockquote>
                    ))}
                </section>
            )}

            <section className="space-y-4">
                <h2 className="flex items-center gap-2 text-xl font-semibold">
                    {!ended && <Loader2 className="size-5 animate-spin text-primary" />}
                    {ended ? `Read ${read} pages` : pages.length ? 'Reading pages' : 'Searching'}
                </h2>
                {summary && summary.last > 0 && (
                    <p>
                        {summary.helpful} of them helped, and {summary.last_helpful} of the last {summary.last}.{' '}
                        {summary.last_helpful * 4 >= summary.last ? 'Good pages were still turning up, so there is probably more to find.' : 'New pages had mostly stopped helping. This does not prove that nothing is left.'}
                    </p>
                )}
                {plans.length > 0 && (
                    <ul className="flex flex-wrap gap-2">
                        {plans.flatMap((p) => p.searches.map((s) => (
                            <li key={`${p.follow_up}-${s}`} className="flex items-center gap-2 rounded-full border border-border bg-white/[0.03] px-3 py-1.5 text-sm">
                                <Search className="size-3.5 text-[#A594FF]" />{s}{p.follow_up && <span className="text-muted-foreground">(second look)</span>}
                            </li>
                        )))}
                    </ul>
                )}
                {sources.length > 0 && (
                    <p className="text-sm text-muted-foreground">
                        {sources.map(([name, s]) => `${name}: ${s.failed ? 'no answer' : s.found}`).join('  ·  ')}
                    </p>
                )}
                <ul className="divide-y divide-border">
                    {shown.map((p) => (
                        <li key={p.url} className="flex items-center gap-3 py-3">
                            {p.status === 'archived' ? <Archive className="size-4 shrink-0 text-amber-200" />
                                : p.helpful ? <Check className="size-4 shrink-0 text-emerald-300" />
                                    : <Minus className="size-4 shrink-0 text-muted-foreground" />}
                            <div className="min-w-0 flex-1">
                                <SafeLink url={p.url} className="flex items-center gap-1.5 hover:underline"><span className="truncate">{p.title || p.url}</span><ExternalLink className="size-3.5 shrink-0" /></SafeLink>
                                <p className="truncate text-sm text-muted-foreground">{site(p.url)}, from {p.source}{p.date && `, ${p.date}`}. {PAGE_STATUS[p.status]}{p.words > 0 && (p.helpful ? ', helped' : ', did not help')}</p>
                            </div>
                        </li>
                    ))}
                </ul>
            </section>
        </>
    )
}
