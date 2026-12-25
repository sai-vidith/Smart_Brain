import { useMemo, useSyncExternalStore } from 'react'

// Axon has no sign-up. Links to your runs are kept only in your own browser.
export type Recent = { id: string; kind: string; label: string; at: number }
const KEY = 'axon-recent'

export function remember(item: Omit<Recent, 'at'>) {
    const others = read(localStorage.getItem(KEY)).filter((r) => r.id !== item.id)
    localStorage.setItem(KEY, JSON.stringify([{ ...item, at: Date.now() }, ...others].slice(0, 20)))
}

function read(saved: string | null): Recent[] {
    try {
        const list = JSON.parse(saved || '[]')
        return Array.isArray(list) ? list : []
    } catch {
        return []
    }
}

function listen(changed: () => void) {
    window.addEventListener('storage', changed)
    return () => window.removeEventListener('storage', changed)
}

export function useRecent(): Recent[] {
    const saved = useSyncExternalStore(listen, () => localStorage.getItem(KEY), () => null)
    return useMemo(() => read(saved), [saved])
}
