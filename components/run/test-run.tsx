'use client'

import { useState } from 'react'
import { AlertTriangle, ChevronLeft, ChevronRight, Loader2, Ruler } from 'lucide-react'
import { Avatar } from '@/components/person'
import { API, type Ending, type Person, type Report, type Run, type RunEvent, type Step, useEventsOf } from '@/lib/api'
import { cn } from '@/lib/utils'

const ENDINGS: Record<string, { label: string; tone: 'good' | 'bad' | 'plain' }> = {
    reached: { label: 'Finished', tone: 'good' },
    says_done: { label: 'Says it is done', tone: 'good' },
    stopped_safely: { label: 'Stopped before paying', tone: 'good' },
    not_confirmed: { label: 'Thought it was done', tone: 'bad' },
    gave_up: { label: 'Left the site', tone: 'bad' },
    out_of_patience: { label: 'Ran out of patience', tone: 'bad' },
    blocked: { label: 'Could not get in', tone: 'bad' },
    error: { label: 'Axon had a problem', tone: 'plain' },
}
const TONES = {
    good: 'border-emerald-400/30 bg-emerald-500/10 text-emerald-300',
    bad: 'border-amber-400/30 bg-amber-500/10 text-amber-200',
    plain: 'border-border bg-white/5 text-muted-foreground',
}
const FEELINGS = { fine: 'Feels fine', unsure: 'Feels unsure', frustrated: 'Feels frustrated' }

export function TestRun({ run, events, ended }: { run: Run; events: RunEvent[]; ended: boolean }) {
    const people = useEventsOf<{ people: Person[] }>(events, 'start')[0]?.people ?? []
    const steps = useEventsOf<Step>(events, 'step')
    const endings = useEventsOf<Ending>(events, 'ending')
    const report = useEventsOf<Report>(events, 'report')[0]
    const [showing, setShowing] = useState<Record<string, number>>({}) // which step each card shows; live by default
    const nameOf = Object.fromEntries(people.map((p) => [p.id, p.name]))

    function jumpTo(who: string, step: number) {
        setShowing((now) => ({ ...now, [who]: step }))
        document.getElementById(`person-${who}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }

    return (
        <>
            <header>
                <p className="text-sm break-all text-muted-foreground">{run.input.url}</p>
                <h1 className="mt-1 text-2xl font-bold tracking-tight sm:text-3xl">{run.input.task}</h1>
                <p role="status" className="mt-3 text-lg">
                    {report
                        ? <><strong className={report.finished === report.visitors ? 'text-emerald-300' : 'text-amber-200'}>{report.finished} of {report.visitors}</strong> test users finished the task.</>
                        : !ended && people.length > 0 && <span className="flex items-center gap-2 text-muted-foreground"><Loader2 className="size-4 animate-spin" />{people.length - endings.length} still on your site</span>}
                </p>
            </header>

            <section aria-label="Visits" className="grid items-start gap-5 lg:grid-cols-2">
                {people.map((p) => (
                    <Visit key={p.id} run={run.id} person={p} steps={steps.filter((s) => s.who === p.id)}
                        ending={endings.find((e) => e.who === p.id)} ended={ended}
                        chosen={showing[p.id]} choose={(step) => setShowing((now) => ({ ...now, [p.id]: step }))} />
                ))}
            </section>

            {report && (
                <section>
                    <h2 className="mb-1 text-xl font-semibold">Where they got stuck</h2>
                    <p className="mb-4 text-sm text-muted-foreground">What the AI test users said. Press one to see the exact moment.</p>
                    {report.struggles.length === 0 && <p className="glass-card rounded-2xl p-5">Nobody reported a problem on this task.</p>}
                    <ul className="space-y-3">
                        {report.struggles.map((s) => (
                            <li key={`${s.who}-${s.step}`}>
                                <button onClick={() => jumpTo(s.who, s.step)} className="glass-card flex w-full items-start gap-4 rounded-2xl p-4 text-left transition-colors hover:border-primary/40">
                                    <AlertTriangle className={cn('mt-0.5 size-5 shrink-0', s.feeling === 'frustrated' ? 'text-red-300' : 'text-amber-200')} />
                                    <span>
                                        <span className="block">{s.problem}</span>
                                        <span className="mt-1 block text-sm text-muted-foreground">{nameOf[s.who]}, step {s.step}{s.page && `, on “${s.page}”`}</span>
                                    </span>
                                </button>
                            </li>
                        ))}
                    </ul>
                </section>
            )}

            {report && (
                <section>
                    <h2 className="mb-1 text-xl font-semibold">Measured on the pages</h2>
                    <p className="mb-4 text-sm text-muted-foreground">These are numbers from the browser, not AI opinions.</p>
                    {report.measured.length === 0 && <p className="glass-card rounded-2xl p-5">No problems found by the automatic checks on the pages they opened.</p>}
                    <ul className="grid gap-3 md:grid-cols-2">
                        {report.measured.map((m) => (
                            <li key={m.rule} className="glass-card rounded-2xl p-5">
                                <div className="flex items-start gap-3">
                                    <Ruler className="mt-0.5 size-5 shrink-0 text-[#A594FF]" />
                                    <div className="min-w-0">
                                        <h3 className="font-medium">{m.title}</h3>
                                        <p className="text-sm text-muted-foreground">{m.count} {m.count === 1 ? 'place' : 'places'} on {m.pages} {m.pages === 1 ? 'page' : 'pages'}. {m.source}</p>
                                        <ul className="mt-3 space-y-1.5 text-sm">
                                            {m.examples.map((e, i) => (
                                                <li key={i} className="break-words">{e.what && <span>“{e.what}” </span>}<span className="text-muted-foreground">{e.measured}</span></li>
                                            ))}
                                        </ul>
                                    </div>
                                </div>
                            </li>
                        ))}
                    </ul>
                </section>
            )}
            {report && (
                <p className="text-sm text-muted-foreground">
                    AI test users find likely problems fast. They can miss things and imagine others, so confirm big decisions with real people.
                </p>
            )}
        </>
    )
}

function Visit({ run, person, steps, ending, ended, chosen, choose }: {
    run: string; person: Person; steps: Step[]; ending?: Ending; ended: boolean; chosen?: number; choose: (step: number) => void
}) {
    const step = steps.find((s) => s.step === chosen) ?? steps.at(-1)
    const result = ending && ENDINGS[ending.ending]
    const position = step ? steps.indexOf(step) : -1

    return (
        <article id={`person-${person.id}`} className="glass-card overflow-hidden rounded-2xl">
            <div className="flex items-center gap-3 p-4">
                <Avatar id={person.id} name={person.name} />
                <div className="min-w-0 flex-1">
                    <h2 className="font-semibold">{person.name}</h2>
                    <p className="truncate text-sm text-muted-foreground">{person.about}</p>
                </div>
                {result
                    ? <span className={cn('shrink-0 rounded-full border px-3 py-1 text-xs font-medium', TONES[result.tone])}>{result.label}</span>
                    : !ended && <Loader2 aria-label="Still visiting" className="size-4 animate-spin text-muted-foreground" />}
            </div>

            <div className="flex h-80 items-center justify-center bg-[#0B0B16] p-4">
                {step
                    ? <Screen key={step.shot} src={`${API}/api/runs/${run}/shots/${step.shot}`} step={step} name={person.name} />
                    : <p className="text-sm text-muted-foreground">{ending ? 'No picture: the page never opened.' : 'Opening your site'}</p>}
            </div>

            <div className="min-h-36 space-y-2 p-4">
                {step?.thought && <p className="italic">“{step.thought}”</p>}
                {step && <p className="text-sm text-muted-foreground">{step.did}{step.note && `, but ${step.note}`}. {step.thought && `${FEELINGS[step.feeling]}.`}</p>}
                {step?.problem && <p className="flex gap-2 text-sm text-amber-200"><AlertTriangle className="mt-0.5 size-4 shrink-0" />{step.problem}</p>}
                {ending && ending.ending !== 'reached' && position === steps.length - 1 && ending.why !== step?.problem && ending.why !== step?.thought && (
                    <p className="text-sm text-amber-200">{ending.why}</p>
                )}
            </div>

            {steps.length > 1 && step && (
                <div className="flex items-center gap-2 border-t border-border p-2">
                    <button aria-label="Previous step" disabled={position === 0} onClick={() => choose(steps[position - 1].step)} className="rounded-lg p-2 hover:bg-white/5 disabled:opacity-40"><ChevronLeft className="size-5" /></button>
                    <input type="range" aria-label={`${person.name}’s steps`} min={0} max={steps.length - 1} value={position}
                        onChange={(e) => choose(steps[Number(e.target.value)].step)} className="h-6 min-w-0 flex-1 accent-[#7350FF]" />
                    <button aria-label="Next step" disabled={position === steps.length - 1} onClick={() => choose(steps[position + 1].step)} className="rounded-lg p-2 hover:bg-white/5 disabled:opacity-40"><ChevronRight className="size-5" /></button>
                    <span className="w-14 text-center text-sm text-muted-foreground tabular-nums">{position + 1} of {steps.length}</span>
                </div>
            )}
        </article>
    )
}

/** The screenshot, with a ring around the thing they pressed. */
function Screen({ src, step, name }: { src: string; step: Step; name: string }) {
    const [width, height] = step.view
    const box = step.box
    return (
        <div className={cn('relative overflow-hidden rounded-xl border border-white/10', width > height ? 'w-full' : 'h-full')} style={{ aspectRatio: `${width} / ${height}` }}>
            {/* eslint-disable-next-line @next/next/no-img-element -- it comes from the API, already the right size */}
            <img src={src} alt={`What ${name} saw at step ${step.step}`} className="size-full object-cover object-top" />
            {box && (
                <span className="absolute animate-scale-in rounded-md border-2 border-[#B638FF] shadow-[0_0_0_4px_rgba(182,56,255,0.35)]"
                    style={{ left: `${(box[0] / width) * 100}%`, top: `${(box[1] / height) * 100}%`, width: `${(box[2] / width) * 100}%`, height: `${(box[3] / height) * 100}%` }} />
            )}
        </div>
    )
}
