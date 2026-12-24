import { useEffect, useState } from 'react'
import { Link } from 'react-router'
import { useAuth } from '@/auth/useAuth'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { getMembers, removeMember, setMemberRole, type ClubMember, type Page } from '@/lib/club-api'
import { errorMessage } from '@/lib/problem'

const PAGE_SIZE = 20

interface MembersSectionProps {
  clubId: string
  /** Yönetici işlemleri yalnızca kulüp yöneticisine gösterilir (FR-15.4); backend de reddeder. */
  canManage: boolean
  version: number
  onChanged: (message: string) => void
}

/** Üye listesi: önce yöneticiler (FR-15, FR-17). Yönetici rol verir, rolü geri alır, üye çıkarır. */
export default function MembersSection({ clubId, canManage, version, onChanged }: MembersSectionProps) {
  const { user: me } = useAuth()
  const [page, setPage] = useState(1)
  const [list, setList] = useState<Page<ClubMember> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [confirmRemove, setConfirmRemove] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    getMembers(clubId, page)
      .then((result) => {
        if (!active) return
        setList(result)
      })
      .catch((caught: unknown) => active && setError(errorMessage(caught)))
    return () => {
      active = false
    }
  }, [clubId, page, version])

  async function run(action: () => Promise<string>) {
    setBusy(true)
    setError(null)
    try {
      onChanged(await action())
    } catch (caught) {
      // LAST_ADMIN: "A club needs at least one administrator…" (FR-15.5)
      setError(errorMessage(caught))
    }
    setBusy(false)
    setConfirmRemove(null)
  }

  const changeRole = (member: ClubMember, role: ClubMember['role']) =>
    run(async () => {
      await setMemberRole(clubId, member.user.id, role)
      return role === 'admin'
        ? `${member.user.displayName} is now an administrator.`
        : `${member.user.displayName} is now a regular member.`
    })

  const remove = (member: ClubMember) =>
    run(async () => {
      await removeMember(clubId, member.user.id)
      return `${member.user.displayName} was removed from the club.`
    })

  const pages = list ? Math.max(1, Math.ceil(list.totalItems / PAGE_SIZE)) : 1
  // FR-15.5: son yönetici rolünü bırakamaz, kendini çıkaramaz. Liste önce yöneticileri verir:
  // ilk sayfada tek yönetici varsa kulübün tek yöneticisi odur. Backend yine LAST_ADMIN döner.
  const adminsOnPage = list?.items.filter((member) => member.role === 'admin').length ?? 0
  const isOnlyAdmin = (member: ClubMember) =>
    member.user.id === me?.id && member.role === 'admin' && page === 1 && adminsOnPage === 1

  return (
    <section aria-labelledby="club-members" className="grid gap-3">
      <h3 id="club-members" className="text-lg font-bold">
        Members
      </h3>
      {error && <Alert>{error}</Alert>}
      {!list && !error && <p className="text-sm text-muted-foreground">Loading…</p>}
      {list && (
        <ul aria-label="Members" className="grid gap-2">
          {list.items.map((member) => {
            const name = member.user.id === me?.id ? `${member.user.displayName} (you)` : member.user.displayName
            const onlyAdmin = isOnlyAdmin(member)
            const hintId = `last-admin-${member.user.id}`
            return (
              <li key={member.user.id} className="grid gap-2 rounded-xl border px-4 py-2 text-sm">
                <span className="flex flex-wrap items-center gap-2">
                  <Link to={`/users/${member.user.id}`} className="font-semibold hover:underline">
                    {name}
                  </Link>
                  <span className="rounded-full bg-muted px-2.5 py-0.5 text-xs font-semibold">
                    {member.role === 'admin' ? 'Admin' : 'Member'}
                  </span>
                </span>
                {canManage &&
                  (confirmRemove === member.user.id ? (
                    <span className="flex flex-wrap items-center gap-2">
                      <span>Remove {member.user.displayName} from the club?</span>
                      <Button size="sm" disabled={busy} onClick={() => remove(member)}>
                        Confirm removal
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setConfirmRemove(null)}>
                        Cancel
                      </Button>
                    </span>
                  ) : (
                    <span className="flex flex-wrap items-center gap-2">
                      {member.role === 'member' ? (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy}
                          aria-label={`Make ${member.user.displayName} an administrator`}
                          onClick={() => changeRole(member, 'admin')}
                        >
                          Make admin
                        </Button>
                      ) : (
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy || onlyAdmin}
                          aria-describedby={onlyAdmin ? hintId : undefined}
                          aria-label={`Make ${member.user.displayName} a regular member`}
                          onClick={() => changeRole(member, 'member')}
                        >
                          Make member
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={busy || onlyAdmin}
                        aria-describedby={onlyAdmin ? hintId : undefined}
                        aria-label={`Remove ${member.user.displayName}`}
                        onClick={() => setConfirmRemove(member.user.id)}
                      >
                        Remove
                      </Button>
                      {onlyAdmin && (
                        <span id={hintId} className="text-xs text-muted-foreground">
                          You are the only administrator. Make another member an administrator first.
                        </span>
                      )}
                    </span>
                  ))}
              </li>
            )
          })}
        </ul>
      )}
      {pages > 1 && (
        <nav aria-label="Members pagination" className="flex items-center gap-3 text-sm">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span className="text-muted-foreground">
            Page {page} of {pages}
          </span>
          <Button variant="outline" size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
    </section>
  )
}
