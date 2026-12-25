'use client'

import Image from 'next/image'
import Link from 'next/link'
import { motion } from 'framer-motion'
import { useRouter } from 'next/navigation'
import { ArrowRight, Eye, Globe, Keyboard, Languages, Quote, Ruler, ShieldCheck, Table2, Timer } from 'lucide-react'
import { boxStyle } from '@/components/form'
import { Avatar } from '@/components/person'
import { GlowingEffect } from '@/components/ui/glowing-effect'
import { GradientButton } from '@/components/ui/gradient-button'
import { AxonIcon } from '@/components/ui/icons'
import ShaderBackground from '@/components/ui/shader-background'
import { cn } from '@/lib/utils'

const ease = [0.16, 1, 0.3, 1] as const
const rise = (delay = 0) => ({
    initial: { opacity: 0, y: 24 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true }, transition: { delay, duration: 0.7, ease },
})

export function Navbar() {
    return (
        <nav aria-label="Main" className="fixed inset-x-0 top-0 z-50 px-4 py-4">
            <div className="glass mx-auto flex max-w-6xl items-center gap-2 rounded-2xl px-4 py-2.5 sm:gap-6 sm:px-6">
                <Link href="/" className="mr-auto flex items-center gap-2.5">
                    <AxonIcon size={32} />
                    <span className="text-xl font-semibold tracking-tight">Axon</span>
                </Link>
                <Link href="/scout" className="px-2 py-2 text-sm text-muted-foreground hover:text-foreground">Web scout</Link>
                <Link href="/test" className="btn-primary rounded-xl px-5 py-2.5 text-sm font-medium">Test a site</Link>
            </div>
        </nav>
    )
}

export function HeroSection() {
    const router = useRouter()

    function go(event: React.FormEvent<HTMLFormElement>) {
        event.preventDefault()
        const url = String(new FormData(event.currentTarget).get('url'))
        router.push(`/test?${new URLSearchParams({ url })}`)
    }

    return (
        <section className="relative flex min-h-screen items-center overflow-hidden pt-28 pb-16">
            <div className="absolute inset-0 opacity-60 mix-blend-screen"><ShaderBackground /></div>
            <div className="relative z-10 mx-auto grid w-full max-w-6xl items-center gap-12 px-4 sm:px-6 lg:grid-cols-[1.15fr_1fr]">
                <div>
                    <motion.h1 {...rise()} className="tracking-tight-heading text-hero-glow text-4xl leading-[1.08] font-bold sm:text-5xl lg:text-6xl">
                        Watch people <span className="gradient-text-animated">get stuck</span> on your website, before real ones do.
                    </motion.h1>
                    <motion.p {...rise(0.1)} className="mt-6 max-w-lg text-lg text-[#C4C4CF]">
                        AI test users open your site in a real browser and try one task. One reads mostly Telugu. One has weak eyesight. One can only use a keyboard.
                    </motion.p>
                    <motion.form {...rise(0.2)} onSubmit={go} className="mt-8 flex max-w-lg flex-col gap-3 sm:flex-row">
                        <input name="url" required inputMode="url" aria-label="Your website link" placeholder="https://yourshop.in" className={cn(boxStyle, 'h-14 bg-[#0A0A18]/90')} />
                        <GradientButton size="lg" className="shrink-0">Test it<ArrowRight className="ml-2 size-4" /></GradientButton>
                    </motion.form>
                    <motion.p {...rise(0.3)} className="mt-4 text-sm text-[#C4C4CF]">
                        No sign-up. <Link href="/test?sample=1" className="underline underline-offset-4 hover:text-white">Try it on our sample clinic</Link>
                    </motion.p>
                </div>
                <motion.div {...rise(0.25)}><ExampleVisit /></motion.div>
            </div>
        </section>
    )
}

/** A hand-written example on the sample clinic in public/sample, and labelled as one. */
function ExampleVisit() {
    return (
        <figure className="perspective-container mx-auto max-w-sm">
            <div className="glow-border overflow-hidden rounded-2xl bg-[#0F0F1A] lg:[transform:rotateY(-10deg)_rotateX(4deg)]">
                <div className="flex items-center gap-3 p-4">
                    <Avatar id="lakshmi" name="Lakshmi" />
                    <div><p className="font-semibold">Lakshmi</p><p className="text-sm text-muted-foreground">First smartphone, reads Telugu</p></div>
                </div>
                <div className="relative mx-auto w-52 overflow-hidden rounded-xl border border-white/10">
                    <Image src="/example-visit.jpg" alt="The sample clinic’s home page on a phone" width={360} height={740} priority />
                    <motion.span aria-hidden className="absolute rounded-md border-2 border-[#B638FF]"
                        style={{ left: '5.6%', top: '48.4%', width: '54.7%', height: '6.9%' }}
                        animate={{ boxShadow: ['0 0 0 2px rgba(182,56,255,.5)', '0 0 0 12px rgba(182,56,255,0)'] }} transition={{ duration: 1.6, repeat: Infinity }} />
                </div>
                <p className="p-4 italic">“I want to see a doctor. What is Initiate consultation?”</p>
            </div>
            <figcaption className="mt-4 text-center text-sm text-[#C4C4CF]">An example, on our sample clinic</figcaption>
        </figure>
    )
}

const LIMITS = [
    { icon: Languages, title: 'Long English is hidden', text: 'Lakshmi never receives long English text, so she cannot pretend to understand it.' },
    { icon: Eye, title: 'Small text is unreadable', text: 'Joseph sees “text too small to read” in place of anything under 14 pixels.' },
    { icon: Keyboard, title: 'No mouse means no mouse', text: 'Meera can only use what the Tab key reaches. A button that needs a click stops her.' },
    { icon: Timer, title: 'Patience runs out', text: 'Arjun is on a phone and gets seven steps. If your page is slow or unclear, he leaves.' },
]

export function PeopleSection() {
    return (
        <section className="mx-auto max-w-6xl px-4 py-24 sm:px-6">
            <motion.h2 {...rise()} className="tracking-tight-heading max-w-2xl text-3xl font-bold sm:text-4xl">Their limits are enforced by code, not acted out by AI</motion.h2>
            <motion.p {...rise(0.05)} className="mt-4 max-w-2xl text-lg text-muted-foreground">
                Ask an AI to act confused and it still understands everything. Axon removes what the person could not see or use before the AI gets it.
            </motion.p>
            <div className="mt-12 grid gap-4 sm:grid-cols-2">
                {LIMITS.map(({ icon: Icon, title, text }, i) => (
                    <motion.div key={title} {...rise(i * 0.06)} className="glass-card relative rounded-2xl p-6">
                        <GlowingEffect disabled={false} proximity={60} spread={30} borderWidth={2} />
                        <Icon className="size-6 text-[#A594FF]" />
                        <h3 className="mt-4 text-lg font-semibold">{title}</h3>
                        <p className="mt-1.5 text-muted-foreground">{text}</p>
                    </motion.div>
                ))}
            </div>
            <motion.div {...rise()} className="mt-4 grid gap-4 sm:grid-cols-2">
                <p className="flex gap-3 rounded-2xl border border-border p-5"><Ruler className="size-5 shrink-0 text-[#A594FF]" />Contrast, text size, tap size and missing names are measured in the browser, with the WCAG rule beside each.</p>
                <p className="flex gap-3 rounded-2xl border border-border p-5"><ShieldCheck className="size-5 shrink-0 text-[#A594FF]" />Test users type made-up details, stay on your site, and stop before any pay or delete-account button.</p>
            </motion.div>
        </section>
    )
}

export function ScoutSection() {
    return (
        <section className="relative overflow-hidden border-y border-border bg-[#07071A]">
            <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-24 sm:px-6 lg:grid-cols-2">
                <motion.div {...rise()}>
                    <Globe className="size-8 text-[#A594FF]" />
                    <h2 className="tracking-tight-heading mt-5 text-3xl font-bold sm:text-4xl">Web scout reads the live web and shows its proof</h2>
                    <p className="mt-4 text-lg text-muted-foreground">
                        It searches open indexes, news in many languages and research papers together, then opens the best pages itself. If a page has disappeared, it looks for an archived copy.
                    </p>
                    <GradientButton asChild className="mt-8"><Link href="/scout">Open web scout<ArrowRight className="ml-2 size-4" /></Link></GradientButton>
                </motion.div>
                <motion.ul {...rise(0.1)} className="space-y-4">
                    <li className="glass-card flex gap-4 rounded-2xl p-6"><Quote className="size-6 shrink-0 text-[#A594FF]" /><div><h3 className="text-lg font-semibold">Ask a question</h3><p className="mt-1 text-muted-foreground">Each line of the answer has a quote. If the quote is not word for word on the page, the line is removed.</p></div></li>
                    <li className="glass-card flex gap-4 rounded-2xl p-6"><Table2 className="size-6 shrink-0 text-[#A594FF]" /><div><h3 className="text-lg font-semibold">Collect a table</h3><p className="mt-1 text-muted-foreground">Name the columns, and scout goes through one website page by page and gives you a CSV.</p></div></li>
                </motion.ul>
            </div>
        </section>
    )
}

export function Footer() {
    return (
        <footer className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-8 gap-y-4 px-4 py-10 text-sm text-muted-foreground sm:px-6">
            <span className="mr-auto flex items-center gap-2.5"><AxonIcon size={26} />Axon</span>
            <a href="https://github.com/sai-vidith/smart_brain" className="py-1 hover:text-foreground">Code on GitHub</a>
            <Link href="/test" className="py-1 hover:text-foreground">Test a site</Link>
            <Link href="/scout" className="py-1 hover:text-foreground">Web scout</Link>
        </footer>
    )
}
