import { Footer, HeroSection, Navbar, PeopleSection, ScoutSection } from '@/components/landing/sections'
import { CursorTrail } from '@/components/ui/cursor-trail'

export default function HomePage() {
    return (
        <main className="min-h-screen overflow-x-hidden bg-background">
            <CursorTrail />
            <Navbar />
            <HeroSection />
            <PeopleSection />
            <ScoutSection />
            <Footer />
        </main>
    )
}
