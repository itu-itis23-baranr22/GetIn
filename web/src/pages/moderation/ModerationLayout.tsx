import { NavLink, Outlet } from 'react-router'
import { cn } from '@/lib/utils'

const TABS = [
  { to: '/moderation', label: 'Queue', end: true },
  { to: '/moderation/suspended', label: 'Suspended users', end: false },
  { to: '/moderation/domains', label: 'Domains', end: false },
  { to: '/moderation/keywords', label: 'Keywords', end: false },
  { to: '/moderation/audit-log', label: 'Audit log', end: false },
]

/** Moderasyon paneli iskeleti (UI-09): başlık ve sekmeler. */
export default function ModerationLayout() {
  return (
    <section className="grid gap-6 py-10">
      <div className="grid gap-1">
        <h1 className="font-display text-4xl font-bold tracking-tight">Moderation</h1>
        <p className="text-muted-foreground">
          Reports, AI flags, club requests and attendance disputes.
        </p>
      </div>
      <nav aria-label="Moderation sections" className="flex flex-wrap gap-2 border-b pb-3">
        {TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) =>
              cn(
                'rounded-xl px-4 py-2 text-sm font-semibold transition-colors',
                isActive ? 'bg-primary/10 text-primary' : 'text-muted-foreground hover:bg-muted',
              )
            }
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </section>
  )
}
