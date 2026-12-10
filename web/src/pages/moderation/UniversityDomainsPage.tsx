import { useEffect, useState, type FormEvent } from 'react'
import { Select } from '@/components/moderation/parts'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  addDomain,
  getDomains,
  getUniversities,
  removeDomain,
  type University,
  type UniversityDomain,
} from '@/lib/moderation-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

type Mode = 'existing' | 'new'

/** Üniversite e-posta alan adları (US-41, FR-52): listele, ekle, kaldır. */
export default function UniversityDomainsPage() {
  const [domains, setDomains] = useState<UniversityDomain[] | null>(null)
  const [universities, setUniversities] = useState<University[]>([])
  const [loadError, setLoadError] = useState<string | null>(null)
  const [version, setVersion] = useState(0)

  const [domain, setDomain] = useState('')
  const [mode, setMode] = useState<Mode>('existing')
  const [universityId, setUniversityId] = useState('')
  const [universityName, setUniversityName] = useState('')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    Promise.all([getDomains(), getUniversities()])
      .then(([nextDomains, nextUniversities]) => {
        if (!active) return
        setDomains(nextDomains)
        setUniversities(nextUniversities)
        setLoadError(null)
      })
      .catch((caught: unknown) => active && setLoadError(errorMessage(caught)))
    return () => {
      active = false
    }
  }, [version])

  async function handleAdd(event: FormEvent) {
    event.preventDefault()
    const errors: Record<string, string> = {}
    const value = domain.trim().toLowerCase().replace(/^@/, '')
    if (!value) errors.domain = 'Enter a domain, e.g. boun.edu.tr.'
    if (mode === 'existing' && !universityId) errors.universityId = 'Choose a university.'
    if (mode === 'new' && universityName.trim().length < 2) {
      errors.universityName = 'Enter the university name.'
    }
    setFieldErrors(errors)
    setError(null)
    setMessage(null)
    if (Object.keys(errors).length > 0) return

    setBusy(true)
    try {
      const added = await addDomain(
        mode === 'existing'
          ? { domain: value, universityId }
          : { domain: value, universityName: universityName.trim() },
      )
      setMessage(`${added.domain} added for ${added.university.name}.`)
      setDomain('')
      setUniversityName('')
      setVersion((current) => current + 1)
    } catch (caught) {
      const fields = fieldErrorMap(toProblem(caught))
      if (Object.keys(fields).length > 0) setFieldErrors(fields)
      else setError(errorMessage(caught))
    }
    setBusy(false)
  }

  async function handleRemove(item: UniversityDomain) {
    setError(null)
    setMessage(null)
    try {
      await removeDomain(item.id)
      setMessage(`${item.domain} removed. New verifications with it are refused.`)
      setVersion((current) => current + 1)
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
      <section aria-labelledby="domains-title" className="grid content-start gap-4 rounded-card border bg-card p-6 text-card-foreground">
        <h2 id="domains-title" className="font-display text-2xl font-bold">
          University domains
        </h2>
        {message && (
          <p role="status" className="rounded-xl bg-muted px-4 py-3 text-sm font-semibold">
            {message}
          </p>
        )}
        {error && <Alert>{error}</Alert>}
        {loadError && <Alert>{loadError}</Alert>}
        {!domains && !loadError && <p className="text-sm text-muted-foreground">Loading…</p>}
        {domains && domains.length === 0 && (
          <p className="text-sm text-muted-foreground">No domains yet.</p>
        )}
        {domains && domains.length > 0 && (
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-[0.12em] text-muted-foreground">
              <tr>
                <th className="py-2 font-bold">Domain</th>
                <th className="py-2 font-bold">University</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody>
              {domains.map((item) => (
                <tr key={item.id} className="border-t">
                  <td className="py-2 font-semibold">{item.domain}</td>
                  <td className="py-2">{item.university.name}</td>
                  <td className="py-2 text-right">
                    <Button
                      variant="outline"
                      size="sm"
                      aria-label={`Remove ${item.domain}`}
                      onClick={() => handleRemove(item)}
                    >
                      Remove
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <form
        aria-labelledby="add-domain-title"
        noValidate
        onSubmit={handleAdd}
        className="grid content-start gap-4 rounded-card border bg-card p-6 text-card-foreground"
      >
        <h2 id="add-domain-title" className="font-display text-2xl font-bold">
          Add a domain
        </h2>
        <label className="grid gap-1.5 text-sm font-semibold">
          Domain
          <Input
            value={domain}
            placeholder="boun.edu.tr"
            aria-invalid={Boolean(fieldErrors.domain)}
            onChange={(event) => setDomain(event.target.value)}
          />
          {fieldErrors.domain && <span className="text-xs text-primary">{fieldErrors.domain}</span>}
        </label>

        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-semibold">University</legend>
          <label className="flex items-center gap-2 text-sm">
            <input type="radio" name="mode" checked={mode === 'existing'} onChange={() => setMode('existing')} />
            Existing university
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input type="radio" name="mode" checked={mode === 'new'} onChange={() => setMode('new')} />
            New university
          </label>
        </fieldset>

        {mode === 'existing' ? (
          <div className="grid gap-1.5">
            <label htmlFor="domain-university" className="text-sm font-semibold">
              Choose university
            </label>
            <Select
              id="domain-university"
              value={universityId}
              aria-invalid={Boolean(fieldErrors.universityId)}
              onChange={(event) => setUniversityId(event.target.value)}
            >
              <option value="">Select…</option>
              {universities.map((university) => (
                <option key={university.id} value={university.id}>
                  {university.name}
                </option>
              ))}
            </Select>
            {fieldErrors.universityId && (
              <span className="text-xs text-primary">{fieldErrors.universityId}</span>
            )}
          </div>
        ) : (
          <label className="grid gap-1.5 text-sm font-semibold">
            University name
            <Input
              value={universityName}
              maxLength={120}
              aria-invalid={Boolean(fieldErrors.universityName)}
              onChange={(event) => setUniversityName(event.target.value)}
            />
            {fieldErrors.universityName && (
              <span className="text-xs text-primary">{fieldErrors.universityName}</span>
            )}
          </label>
        )}

        <Button type="submit" disabled={busy} className="justify-self-start">
          Add domain
        </Button>
      </form>
    </div>
  )
}
