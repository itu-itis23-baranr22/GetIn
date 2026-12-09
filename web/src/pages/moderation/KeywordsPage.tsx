import { useEffect, useState, type FormEvent } from 'react'
import { Pager, Select } from '@/components/moderation/parts'
import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  addKeyword,
  getKeywords,
  KEYWORD_CATEGORIES,
  reasonLabel,
  removeKeyword,
  type Keyword,
  type KeywordCategory,
  type Page,
} from '@/lib/moderation-api'
import { errorMessage, fieldErrorMap, toProblem } from '@/lib/problem'

const PAGE_SIZE = 50

/** Moderasyon anahtar kelimeleri (FR-46): yapay zekâ çalışmadığında kullanılan liste. */
export default function KeywordsPage() {
  const [page, setPage] = useState(1)
  const [version, setVersion] = useState(0)
  const [list, setList] = useState<Page<Keyword> | null>(null)
  const [keyword, setKeyword] = useState('')
  const [category, setCategory] = useState<KeywordCategory>('spam')
  const [fieldError, setFieldError] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    getKeywords(page, PAGE_SIZE)
      .then((result) => active && setList(result))
      .catch((caught: unknown) => active && setError(errorMessage(caught)))
    return () => {
      active = false
    }
  }, [page, version])

  async function handleAdd(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setMessage(null)
    const text = keyword.trim()
    if (text.length < 2) {
      setFieldError('Enter a word or phrase of at least 2 characters.')
      return
    }
    setFieldError(null)
    setBusy(true)
    try {
      await addKeyword(text, category)
      setMessage(`“${text}” added. It is used from the next check on.`)
      setKeyword('')
      setVersion((current) => current + 1)
    } catch (caught) {
      const fields = fieldErrorMap(toProblem(caught))
      if (fields.keyword) setFieldError(fields.keyword)
      else setError(errorMessage(caught))
    }
    setBusy(false)
  }

  async function handleRemove(item: Keyword) {
    setError(null)
    setMessage(null)
    try {
      await removeKeyword(item.id)
      setMessage(`“${item.keyword}” removed.`)
      setVersion((current) => current + 1)
    } catch (caught) {
      setError(errorMessage(caught))
    }
  }

  return (
    <section aria-labelledby="keywords-title" className="grid content-start gap-4 rounded-card border bg-card p-6 text-card-foreground">
      <div className="grid gap-1">
        <h2 id="keywords-title" className="font-display text-2xl font-bold">
          Moderation keywords
        </h2>
        <p className="text-sm text-muted-foreground">
          Used to flag content when the AI check is not available.
        </p>
      </div>

      <form noValidate onSubmit={handleAdd} className="grid items-end gap-3 sm:grid-cols-[1fr_14rem_auto]">
        <label className="grid gap-1.5 text-sm font-semibold">
          Keyword
          <Input
            value={keyword}
            maxLength={100}
            aria-invalid={fieldError !== null}
            onChange={(event) => setKeyword(event.target.value)}
          />
        </label>
        <div className="grid gap-1.5">
          <label htmlFor="keyword-category" className="text-sm font-semibold">
            Category
          </label>
          <Select id="keyword-category" value={category} onChange={(event) => setCategory(event.target.value as KeywordCategory)}>
            {KEYWORD_CATEGORIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </Select>
        </div>
        <Button type="submit" disabled={busy}>
          Add keyword
        </Button>
      </form>
      {fieldError && <p className="text-xs font-semibold text-primary">{fieldError}</p>}
      {message && (
        <p role="status" className="rounded-xl bg-muted px-4 py-3 text-sm font-semibold">
          {message}
        </p>
      )}
      {error && <Alert>{error}</Alert>}

      {list && list.items.length === 0 && <p className="text-sm text-muted-foreground">No keywords yet.</p>}
      {list && list.items.length > 0 && (
        <ul className="grid gap-2">
          {list.items.map((item) => (
            <li key={item.id} className="flex items-center justify-between gap-3 rounded-xl border px-4 py-2 text-sm">
              <span>
                <span className="font-semibold">{item.keyword}</span>{' '}
                <span className="text-muted-foreground">· {reasonLabel(item.category)}</span>
              </span>
              <Button variant="outline" size="sm" aria-label={`Remove ${item.keyword}`} onClick={() => handleRemove(item)}>
                Remove
              </Button>
            </li>
          ))}
        </ul>
      )}
      {list && <Pager page={page} pageSize={PAGE_SIZE} totalItems={list.totalItems} onPage={setPage} />}
    </section>
  )
}
