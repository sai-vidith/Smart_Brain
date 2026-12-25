'use client'

import Link from 'next/link'
import { Loader2 } from 'lucide-react'
import { Problem } from '@/components/form'
import { useEventsOf, useRun } from '@/lib/api'
import { AskRun } from './ask-run'
import { CollectRun } from './collect-run'
import { TestRun } from './test-run'

export function RunView({ id }: { id: string }) {
    const { run, events, ended, problem } = useRun(id)
    const failures = useEventsOf<{ message: string }>(events, 'error')

    if (problem) return <div className="space-y-4"><Problem>{problem}</Problem><Link href="/test" className="underline">Start a new one</Link></div>
    if (!run) return <p className="flex items-center gap-2 text-muted-foreground"><Loader2 className="size-4 animate-spin" />Opening this run</p>

    const View = { test: TestRun, ask: AskRun, collect: CollectRun }[run.kind]
    return (
        <div className="space-y-8">
            <View run={run} events={events} ended={ended} />
            {!ended && events.length === 0 && (
                <p role="status" className="flex items-center gap-2 text-muted-foreground"><Loader2 className="size-4 animate-spin" />Waiting for a free place in the queue</p>
            )}
            <Problem>{failures.at(-1)?.message ?? ''}</Problem>
        </div>
    )
}
