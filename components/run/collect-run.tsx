'use client'

import { Download, Loader2 } from 'lucide-react'
import { type Run, type RunEvent, useEventsOf } from '@/lib/api'
import { PAGE_STATUS, SafeLink } from './ask-run'

type Rows = { url: string; rows: (string | null)[][] }
type Opened = { url: string; title: string; status: string; rows: number; how: string }
type Collected = { rows: number; pages: number; removed: number; more: boolean }

/** A cell that starts with = + - @ can run as a formula in Excel, so it gets a quote mark in front. */
export function toCsv(lines: (string | null)[][]): string {
    const cell = (value: string | null) => {
        let text = value ?? ''
        if (/^[=+\-@\t\r]/.test(text) && !/^-?[\d.,]+$/.test(text)) text = `'${text}`
        return /[",\n\r]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text
    }
    return lines.map((line) => line.map(cell).join(',')).join('\r\n')
}

export function CollectRun({ run, events, ended }: { run: Run; events: RunEvent[]; ended: boolean }) {
    const batches = useEventsOf<Rows>(events, 'rows')
    const pages = useEventsOf<Opened>(events, 'page')
    const summary = useEventsOf<Collected>(events, 'collected')[0]
    const fields = run.input.fields ?? []
    const rows = batches.flatMap((b) => b.rows.map((values) => ({ values, url: b.url })))

    function download() {
        const csv = toCsv([[...fields, 'page'], ...rows.map((r) => [...r.values, r.url])])
        const link = document.createElement('a')
        link.href = URL.createObjectURL(new Blob(['\ufeff' + csv], { type: 'text/csv' }))
        link.download = 'axon-table.csv'
        link.click()
        URL.revokeObjectURL(link.href)
    }

    return (
        <>
            <header className="flex flex-wrap items-end justify-between gap-4">
                <div className="min-w-0">
                    <p className="text-sm break-all text-muted-foreground">{run.input.url}</p>
                    <h1 role="status" className="mt-1 flex items-center gap-3 text-2xl font-bold tracking-tight sm:text-3xl">
                        {!ended && <Loader2 className="size-6 animate-spin text-primary" />}
                        {rows.length} {rows.length === 1 ? 'row' : 'rows'} from {pages.length} {pages.length === 1 ? 'page' : 'pages'}
                    </h1>
                </div>
                {rows.length > 0 && <button onClick={download} className="btn-primary flex h-11 items-center gap-2 rounded-xl px-5 font-medium"><Download className="size-4" />Download CSV</button>}
            </header>

            {rows.length > 0 && (
                <div className="glass-card max-h-[32rem] overflow-auto rounded-2xl" tabIndex={0} aria-label="Collected rows">
                    <table className="w-full text-left text-sm">
                        <thead className="sticky top-0 bg-[#12121F]"><tr>{fields.map((f) => <th key={f} className="px-4 py-3 font-medium">{f}</th>)}<th className="px-4 py-3 font-medium">Page</th></tr></thead>
                        <tbody className="divide-y divide-border">
                            {rows.map((r, i) => (
                                <tr key={i}>
                                    {r.values.map((v, j) => <td key={j} className="max-w-xs px-4 py-3 break-words">{v ?? <span className="text-muted-foreground">not found</span>}</td>)}
                                    <td className="px-4 py-3"><SafeLink url={r.url} className="text-[#B9ACFF] underline underline-offset-4">Open</SafeLink></td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
            {summary && rows.length === 0 && <p className="glass-card rounded-2xl p-5">No matching items were found. Try a page that lists the items, or simpler column names.</p>}
            {summary && (
                <p className="text-sm text-muted-foreground">
                    {summary.removed > 0 && `${summary.removed} ${summary.removed === 1 ? 'value was' : 'values were'} removed because they were not on the page. `}
                    {summary.more && 'There are more pages. Raise “Most pages” to read them.'}
                </p>
            )}
            <section>
                <h2 className="mb-2 text-xl font-semibold">Pages</h2>
                <ul className="divide-y divide-border">
                    {pages.map((p) => (
                        <li key={p.url} className="py-3">
                            <SafeLink url={p.url} className="block truncate hover:underline">{p.title || p.url}</SafeLink>
                            <p className="text-sm text-muted-foreground">{PAGE_STATUS[p.status]}. {p.rows} new {p.rows === 1 ? 'row' : 'rows'}{p.how && `, from ${p.how === 'AI model' ? 'the AI model, checked against the page' : p.how === 'table' ? 'a table' : 'data built into the page'}`}</p>
                        </li>
                    ))}
                </ul>
            </section>
        </>
    )
}
