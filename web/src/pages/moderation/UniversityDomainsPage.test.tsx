import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import type { UniversityDomain } from '@/lib/moderation-api'
import { jsonResponse, problem, renderApp, startSignedIn, stubApi, USER } from '@/test/utils'

// Kabul senaryoları: tests/features/t05_school_email_verification.feature (US-41).

const MODERATOR = { ...USER, isModerator: true }
const ITU = { id: '99999999-9999-4999-8999-999999999991', name: 'Istanbul Technical University' }
const EXAMPLE: UniversityDomain = { id: 'd-example', domain: 'example.edu', university: ITU }
const ITU_DOMAIN: UniversityDomain = { id: 'd-itu', domain: 'itu.edu.tr', university: ITU }

function setup(initial: UniversityDomain[], extra: Parameters<typeof stubApi>[0] = {}) {
  startSignedIn()
  const state = { domains: [...initial] }
  const sent: unknown[] = []
  stubApi({
    'GET /users/me': jsonResponse(MODERATOR),
    'GET /moderation/university-domains': () => jsonResponse({ items: state.domains }),
    'GET /universities': jsonResponse({ items: [{ ...ITU, domains: ['itu.edu.tr'] }] }),
    'POST /moderation/university-domains': (init) => {
      const body = JSON.parse(String(init?.body)) as { domain: string; universityId?: string; universityName?: string }
      sent.push(body)
      const university = body.universityId ? ITU : { id: 'new-uni', name: body.universityName! }
      const added = { id: `d-${body.domain}`, domain: body.domain, university }
      state.domains = [...state.domains, added]
      return jsonResponse(added, 201)
    },
    ...extra,
  })
  return { state, sent }
}

async function openPage() {
  renderApp('/moderation/domains')
  await screen.findByRole('heading', { name: 'University domains' })
}

const table = () => screen.getByRole('table')

describe('US-41: üniversite alan adları', () => {
  it('US-41-S1: listede olmayan alan adını mevcut üniversiteye ekler', async () => {
    const { sent } = setup([ITU_DOMAIN])
    await openPage()
    expect(within(await screen.findByRole('table')).getByText('itu.edu.tr')).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Domain'), ' @BOUN.edu.tr ')
    await userEvent.selectOptions(screen.getByLabelText('Choose university'), ITU.id)
    await userEvent.click(screen.getByRole('button', { name: 'Add domain' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'boun.edu.tr added for Istanbul Technical University.',
    )
    expect(sent).toEqual([{ domain: 'boun.edu.tr', universityId: ITU.id }])
    expect(await within(table()).findByText('boun.edu.tr')).toBeInTheDocument()
    expect(screen.getByLabelText('Domain')).toHaveValue('')
  })

  it('US-41-S1: yeni bir üniversitenin ilk alan adını adıyla ekler', async () => {
    const { sent } = setup([])
    await openPage()
    expect(await screen.findByText('No domains yet.')).toBeInTheDocument()

    await userEvent.click(screen.getByLabelText('New university'))
    await userEvent.type(screen.getByLabelText('Domain'), 'boun.edu.tr')
    await userEvent.type(screen.getByLabelText('University name'), 'Boğaziçi University')
    await userEvent.click(screen.getByRole('button', { name: 'Add domain' }))

    expect(await screen.findByRole('status')).toHaveTextContent('boun.edu.tr added for Boğaziçi University.')
    expect(sent).toEqual([{ domain: 'boun.edu.tr', universityName: 'Boğaziçi University' }])
  })

  it('eksik alanlarda istek gönderilmez', async () => {
    const { sent } = setup([])
    await openPage()

    await userEvent.click(screen.getByRole('button', { name: 'Add domain' }))

    expect(screen.getByText('Enter a domain, e.g. boun.edu.tr.')).toBeInTheDocument()
    expect(screen.getByText('Choose a university.')).toBeInTheDocument()
    expect(sent).toEqual([])
  })

  it('listede olan alan adı için sunucunun mesajını gösterir (409)', async () => {
    setup([ITU_DOMAIN], {
      'POST /moderation/university-domains': problem(409, 'ALREADY_EXISTS', 'This domain is already on the list.'),
    })
    await openPage()

    await userEvent.type(screen.getByLabelText('Domain'), 'itu.edu.tr')
    await userEvent.selectOptions(screen.getByLabelText('Choose university'), ITU.id)
    await userEvent.click(screen.getByRole('button', { name: 'Add domain' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('This domain is already on the list.')
  })

  it('US-41-S2: listedeki alan adını kaldırır', async () => {
    const { state } = setup([ITU_DOMAIN, EXAMPLE], {
      'DELETE /moderation/university-domains/d-example': () => {
        state.domains = state.domains.filter((item) => item.id !== EXAMPLE.id)
        return new Response(null, { status: 204 })
      },
    })
    await openPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Remove example.edu' }))

    expect(await screen.findByRole('status')).toHaveTextContent(
      'example.edu removed. New verifications with it are refused.',
    )
    expect(within(table()).queryByText('example.edu')).not.toBeInTheDocument()
    expect(within(table()).getByText('itu.edu.tr')).toBeInTheDocument()
  })
})
