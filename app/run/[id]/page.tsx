import { Shell } from '@/components/shell'
import { RunView } from '@/components/run/run-view'

export const metadata = { title: 'Run | Axon', robots: { index: false } }

export default async function RunPage({ params }: { params: Promise<{ id: string }> }) {
    const { id } = await params
    return <Shell><RunView key={id} id={id} /></Shell>
}
