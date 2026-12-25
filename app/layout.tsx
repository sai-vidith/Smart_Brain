import './globals.css'
import type { Metadata } from 'next'
import { Space_Grotesk, Sora } from 'next/font/google'

const spaceGrotesk = Space_Grotesk({ subsets: ['latin'], variable: '--font-heading', display: 'swap' })
const sora = Sora({ subsets: ['latin'], variable: '--font-sans', display: 'swap' })

const title = 'Axon | Watch AI test users try your website'
const description = 'Paste a link and a task. AI test users open your site in a real browser and show you where people get stuck.'

export const metadata: Metadata = {
    title, description,
    openGraph: { title, description, type: 'website' },
    twitter: { card: 'summary_large_image', title, description },
}

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
    return (
        <html lang="en" className={`dark ${spaceGrotesk.variable} ${sora.variable}`}>
            <body className="noise antialiased">{children}</body>
        </html>
    )
}
