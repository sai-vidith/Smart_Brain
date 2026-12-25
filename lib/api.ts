import { useEffect, useMemo, useState } from 'react'

export const API = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export type Person = { id: string; name: string; about: string; width: number; height: number; phone: boolean }
export type Info = { ai_ready: boolean; people: Person[]; sources: string[] }
export type RunEvent = { seq: number; type: string; data: unknown }
export type Run = {
    id: string
    kind: 'test' | 'ask' | 'collect'
    status: 'queued' | 'running' | 'done' | 'failed'
    input: { url?: string; task?: string; goal_text?: string; question?: string; fields?: string[]; people?: string[] }
}

export type Step = {
    who: string; step: number; thought: string; feeling: 'fine' | 'unsure' | 'frustrated'; problem: string | null
    did: string; note: string; shot: string; box: [number, number, number, number] | null; view: [number, number]; page: string
}
export type Ending = { who: string; ending: string; why: string }
export type Report = {
    finished: number; visitors: number; endings: Record<string, string>
    struggles: { who: string; step: number; problem: string; feeling: string; shot: string; page: string }[]
    measured: {
        rule: string; title: string; source: string; count: number; pages: number
        examples: { what: string; measured: string; page: string }[]
    }[]
}
export type Claim = { text: string; quote: string; url: string; title: string }

/** Turn any failed request into one sentence a person can act on. */
async function readError(reply: Response): Promise<string> {
    const body = await reply.json().catch(() => null)
    if (typeof body?.detail === 'string') return body.detail
    const field = body?.detail?.[0]?.loc?.at(-1)
    return field ? `Please check the "${String(field).replace('_', ' ')}" box.` : 'Something went wrong. Please try again.'
}

export async function request<T>(path: string, body?: object): Promise<T> {
    let reply: Response
    try {
        reply = await fetch(`${API}${path}`, body && {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
        })
    } catch {
        throw new Error('Axon’s server is not answering. Please try again in a minute.')
    }
    if (!reply.ok) throw new Error(await readError(reply))
    return reply.json()
}

export function useInfo() {
    const [info, setInfo] = useState<Info | null>(null)
    const [problem, setProblem] = useState('')
    useEffect(() => {
        request<Info>('/api/info').then(setInfo, (error: Error) => setProblem(error.message))
    }, [])
    return { info, problem }
}

/** Load a run and follow it live. The browser reconnects by itself and continues where it stopped. */
export function useRun(id: string) {
    const [run, setRun] = useState<Run | null>(null)
    const [events, setEvents] = useState<RunEvent[]>([])
    const [ended, setEnded] = useState(false)
    const [problem, setProblem] = useState('')

    useEffect(() => {
        let source: EventSource | undefined
        let closed = false
        request<Run>(`/api/runs/${id}`).then((loaded) => {
            if (closed) return
            setRun(loaded)
            source = new EventSource(`${API}/api/runs/${id}/events`)
            source.onmessage = (message) => {
                const event: RunEvent = JSON.parse(message.data)
                setEvents((old) => (old.length && old[old.length - 1].seq >= event.seq ? old : [...old, event]))
            }
            source.addEventListener('end', () => {
                source?.close()
                setEnded(true)
            })
        }, (error: Error) => setProblem(error.message))
        return () => {
            closed = true
            source?.close()
        }
    }, [id])

    return { run, events, ended, problem }
}

export function useEventsOf<T>(events: RunEvent[], type: string): T[] {
    return useMemo(() => events.filter((e) => e.type === type).map((e) => e.data as T), [events, type])
}
