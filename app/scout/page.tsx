import type { Metadata } from 'next'
import { Shell } from '@/components/shell'
import { ScoutForm } from './scout-form'

export const metadata: Metadata = { title: 'Web scout | Axon' }

export default function ScoutPage() {
    return (
        <Shell>
            <h1 className="text-3xl font-bold tracking-tight">Scout the live web</h1>
            <p className="mt-2 mb-8 max-w-2xl text-muted-foreground">
                Ask a question and get an answer where every line is backed by a quote. Or collect a table from one website.
            </p>
            <ScoutForm />
        </Shell>
    )
}
