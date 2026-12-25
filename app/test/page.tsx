import type { Metadata } from 'next'
import { headers } from 'next/headers'
import { Shell } from '@/components/shell'
import { TestForm } from './test-form'

export const metadata: Metadata = { title: 'Test users | Axon' }

export default async function TestPage({ searchParams }: { searchParams: Promise<{ url?: string; sample?: string }> }) {
    const { url = '', sample } = await searchParams
    const site = `${(await headers()).get('x-forwarded-proto') ?? 'http'}://${(await headers()).get('host')}`
    const start = sample
        ? { url: `${site}/sample/index.html`, task: 'Book a visit with a doctor', goal: 'Your visit is booked', allowed: true }
        : { url: String(url), task: '', goal: '', allowed: false }
    return (
        <Shell>
            <h1 className="text-3xl font-bold tracking-tight">Send test users to your website</h1>
            <p className="mt-2 mb-8 max-w-2xl text-muted-foreground">
                Each one opens your site in a real browser, tries to do one task, and shows you where it got hard.
            </p>
            <TestForm {...start} />
        </Shell>
    )
}
