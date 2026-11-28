import { Link } from 'react-router'
import ThemeToggle from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'

export default function Navbar() {
  return (
    <header className="sticky top-0 z-10 border-b bg-background/85 backdrop-blur">
      <nav
        aria-label="Main navigation"
        className="mx-auto flex max-w-6xl items-center gap-2 px-6 py-3"
      >
        <Link to="/" className="font-display text-2xl font-bold tracking-tight">
          Get<span className="text-primary">In</span>
        </Link>
        <span className="flex-1" />
        <ThemeToggle />
        <Button asChild variant="outline" size="sm">
          <Link to="/login">Sign in</Link>
        </Button>
        <Button asChild size="sm">
          <Link to="/register">Sign up</Link>
        </Button>
      </nav>
    </header>
  )
}
