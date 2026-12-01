import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api/client'
import type { Entry, EntryView, Handover as HandoverData } from '../api/client'
import Audit from '../pages/Audit'
import Handover from '../pages/Handover'
import Login from '../pages/Login'
import Review from '../pages/Review'
import Visits from '../pages/Visits'

vi.mock('../api/client')
const signIn = vi.fn()
vi.mock('../auth', () => ({
  useAuth: () => ({
    user: { id: 'n-01', name: 'ana', role: 'nurse', language: 'ro' },
    ready: true,
    signIn,
    signOut: vi.fn(),
  }),
}))
const m = vi.mocked(api)

const client = { id: 'c-01', given_name: 'Hilde', family_name: 'Musterfrau', birth_date: '1941-03-14' }

function entry(over: Partial<Entry> = {}): Entry {
  return {
    id: 'e-1',
    visit_id: 'v-01',
    client_id: 'c-01',
    author_id: 'n-01',
    status: 'draft',
    sentences: [
      { section: 'Allgemeinzustand', text: 'Die Klientin schlief schlecht.', sources: [{ kind: 'dictation', id: 'd-1' }], preliminary: false },
      { section: 'Beobachtungen', text: 'Nächtliche Aktivität erhöht.', sources: [{ kind: 'finding', id: 'f-1' }], preliminary: true },
    ],
    created_at: '2026-12-01T10:00:00Z',
    language: 'de',
    dictation_id: 'd-1',
    transcript: 'Doamna a dormit prost.',
    transcript_language: 'ro',
    back_translation: ['Doamna a dormit prost.', 'Activitate nocturnă crescută.'],
    back_translation_language: 'ro',
    model: 'fake',
    approved_by: null,
    approved_at: null,
    ...over,
  }
}

function view(over: Partial<Entry> = {}): EntryView {
  return {
    entry: entry(over),
    client,
    sources: [
      { kind: 'dictation', id: 'd-1', label: 'Dictation', text: 'Doamna a dormit prost.' },
      { kind: 'finding', id: 'f-1', label: 'Sensor finding, not yet reviewed', text: 'change percent: 40' },
    ],
    rejected: [],
  }
}

function renderReview(state?: unknown) {
  return render(
    <MemoryRouter initialEntries={[{ pathname: '/entries/e-1', state }]}>
      <Routes>
        <Route path="/entries/:entryId" element={<Review />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  vi.resetAllMocks()
  m.getUser.mockResolvedValue({ id: 'n-01', name: 'ana', role: 'nurse' })
  m.getTemplate.mockResolvedValue({ sections: ['Allgemeinzustand', 'Beobachtungen'] })
  m.getLanguages.mockResolvedValue({ languages: [{ code: 'ro', name: 'Română' }, { code: 'de', name: 'Deutsch' }] })
})

describe('login', () => {
  it('shows the server message for a wrong password', async () => {
    signIn.mockRejectedValue(new Error('wrong user name or password'))
    render(<Login />)
    await userEvent.type(screen.getByLabelText('User name'), 'ana')
    await userEvent.type(screen.getByLabelText('Password'), 'bad')
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('wrong user name or password')
    expect(signIn).toHaveBeenCalledWith('ana', 'bad')
  })
})

describe('visit list', () => {
  it('lists visits with the state of their entries', async () => {
    m.getVisits.mockResolvedValue([
      { visit: { id: 'v-01', client_id: 'c-01', nurse_id: 'n-01', started_at: '2026-12-01T08:30:00Z', ended_at: null }, client, entries: [{ id: 'e-1', status: 'draft', author_id: 'n-01' }] },
    ])
    render(<MemoryRouter><Visits /></MemoryRouter>)
    expect(await screen.findByText('Hilde Musterfrau')).toBeInTheDocument()
    expect(screen.getByText('draft')).toBeInTheDocument()
  })
})

describe('review', () => {
  it('shows German and the nurse language side by side, with sources and removed sentences', async () => {
    m.getEntry.mockResolvedValue(view())
    renderReview({ rejected: [{ text: 'Erfundener Satz.', section: 'Allgemeinzustand', reason: 'no valid source' }] })
    expect(await screen.findByText('Die Klientin schlief schlecht.')).toBeInTheDocument()
    expect(screen.getByText('Doamna a dormit prost.', { selector: 'p' })).toBeInTheDocument()
    expect(screen.getAllByText('preliminary')).toHaveLength(1)
    const removed = screen.getByRole('region', { name: 'Removed sentences' })
    expect(within(removed).getByText('Erfundener Satz.').tagName).toBe('DEL')
    expect(screen.getByText('Sensor finding, not yet reviewed')).toBeInTheDocument()
  })

  it('approves after a confirmation step', async () => {
    m.getEntry.mockResolvedValue(view())
    m.approveEntry.mockResolvedValue(view({ status: 'approved', approved_by: 'n-01', approved_at: '2026-12-01T11:00:00Z' }))
    renderReview()
    await userEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    expect(m.approveEntry).not.toHaveBeenCalled()
    await userEvent.click(screen.getByRole('button', { name: 'Yes, approve' }))
    expect(await screen.findByText(/in the record and cannot be changed/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Approve' })).toBeNull()
  })

  it('discards after a confirmation step', async () => {
    m.getEntry.mockResolvedValue(view())
    m.discardEntry.mockResolvedValue(view({ status: 'discarded' }))
    renderReview()
    await userEvent.click(await screen.findByRole('button', { name: 'Discard' }))
    await userEvent.click(screen.getByRole('button', { name: 'Yes, discard' }))
    expect(await screen.findByText(/was discarded/)).toBeInTheDocument()
  })

  it('blocks approval when the nurse-language version is incomplete and offers to save again', async () => {
    m.getEntry.mockResolvedValue(view({ back_translation: ['Doamna a dormit prost.'] }))
    m.editEntry.mockResolvedValue(view())
    renderReview()
    expect(await screen.findByRole('button', { name: 'Approve' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Save again' }))
    expect(m.editEntry).toHaveBeenCalledWith('e-1', [
      { section: 'Allgemeinzustand', text: 'Die Klientin schlief schlecht.' },
      { section: 'Beobachtungen', text: 'Nächtliche Aktivität erhöht.' },
    ])
    await waitFor(() => expect(screen.getByRole('button', { name: 'Approve' })).toBeEnabled())
  })

  it('sends the edited sentences', async () => {
    m.getEntry.mockResolvedValue(view())
    m.editEntry.mockResolvedValue(view())
    renderReview()
    await userEvent.click(await screen.findByRole('button', { name: 'Edit' }))
    const box = screen.getByLabelText('Sentence 1')
    await userEvent.clear(box)
    await userEvent.type(box, 'Neu.')
    await userEvent.click(screen.getByRole('button', { name: 'Remove sentence 2' }))
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(m.editEntry).toHaveBeenCalledWith('e-1', [{ section: 'Allgemeinzustand', text: 'Neu.' }])
  })

  it('shows a server refusal in the page', async () => {
    m.getEntry.mockResolvedValue(view())
    m.approveEntry.mockRejectedValue(new Error('the version in your language is incomplete'))
    renderReview()
    await userEvent.click(await screen.findByRole('button', { name: 'Approve' }))
    await userEvent.click(screen.getByRole('button', { name: 'Yes, approve' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('incomplete')
  })

  it('is read only for an approved entry', async () => {
    m.getEntry.mockResolvedValue(view({ status: 'approved', approved_by: 'n-01', approved_at: '2026-12-01T11:00:00Z' }))
    renderReview()
    await screen.findByText('Die Klientin schlief schlecht.')
    expect(screen.queryByRole('button', { name: 'Edit' })).toBeNull()
  })
})

describe('review: what was heard and grouping', () => {
  it('opens the transcript for a spoken dictation and folds it for a typed one', async () => {
    m.getEntry.mockResolvedValue(view())
    const { unmount } = renderReview({ spoken: true })
    const heard = (await screen.findByText(/What the system heard/)).closest('details')
    expect(heard).toHaveAttribute('open')
    expect(heard).toHaveTextContent('Doamna a dormit prost.')
    unmount()
    renderReview({ spoken: false })
    expect((await screen.findByText(/What the system heard/)).closest('details')).not.toHaveAttribute('open')
  })

  it('shows each section once, in template order, keeping the translation beside its sentence', async () => {
    const sentences = [
      { section: 'Beobachtungen', text: 'B1', sources: [{ kind: 'dictation' as const, id: 'd-1' }], preliminary: false },
      { section: 'Allgemeinzustand', text: 'A1', sources: [{ kind: 'dictation' as const, id: 'd-1' }], preliminary: false },
      { section: 'Beobachtungen', text: 'B2', sources: [{ kind: 'dictation' as const, id: 'd-1' }], preliminary: false },
      { section: 'Allgemeinzustand', text: 'A2', sources: [{ kind: 'dictation' as const, id: 'd-1' }], preliminary: false },
    ]
    m.getEntry.mockResolvedValue(view({ sentences, back_translation: ['tB1', 'tA1', 'tB2', 'tA2'] }))
    renderReview()
    await screen.findByText('A1')
    expect(screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)).toEqual(['Allgemeinzustand', 'Beobachtungen'])
    const items = screen.getAllByRole('listitem').filter((li) => li.className === '' && li.querySelector('.pair'))
    expect(items.map((li) => li.textContent?.replace(/Sources.*/, ''))).toEqual([
      expect.stringContaining('A1'),
      expect.stringContaining('A2'),
      expect.stringContaining('B1'),
      expect.stringContaining('B2'),
    ])
    const a1 = screen.getByText('A1').closest('.pair')
    expect(a1).toHaveTextContent('tA1')
    expect(screen.getByText('B2').closest('.pair')).toHaveTextContent('tB2')
  })

  it('names the model that wrote the entry and its author', async () => {
    m.getEntry.mockResolvedValue(view({ model: 'qwen3.8-27b' }))
    renderReview()
    expect(await screen.findByText(/by model qwen3.8-27b/)).toHaveTextContent('ana')
  })
})

describe('handover', () => {
  it('can be acknowledged', async () => {
    const open: HandoverData = { id: 'h-1', client_id: 'c-01', created_at: '2026-12-01T10:00:00Z', entry_ids: ['e-1'], changes: ['Wound smaller'], open_items: ['Call the doctor'], watch_items: [], acknowledged_by: null, acknowledged_at: null }
    m.getHandover.mockResolvedValue(open)
    m.getEntry.mockResolvedValue(view({ status: 'approved', approved_at: '2026-12-01T09:00:00Z' }))
    m.getVisits.mockResolvedValue([])
    m.acknowledgeHandover.mockResolvedValue({ ...open, acknowledged_by: 'n-01', acknowledged_at: '2026-12-01T12:00:00Z' })
    render(
      <MemoryRouter initialEntries={['/clients/c-01/handover']}>
        <Routes><Route path="/clients/:clientId/handover" element={<Handover />} /></Routes>
      </MemoryRouter>,
    )
    expect(await screen.findByText('Wound smaller')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'I have read this handover' }))
    expect(await screen.findByText(/Acknowledged by/)).toHaveTextContent('ana')
    expect(screen.getByRole('region', { name: 'Built from' })).toHaveTextContent('ana')
    expect(screen.getByRole('region', { name: 'Still open' })).toHaveTextContent('Call the doctor')
    expect(m.acknowledgeHandover).toHaveBeenCalledWith('h-1')
  })
})

describe('audit', () => {
  it('shows names, newest first, and filters by action', async () => {
    m.getAudit.mockResolvedValue([
      { who: 'n-01', action: 'create', what: 'entry:e-1', when: '2026-12-01T09:00:00Z' },
      { who: 'n-01', action: 'approve', what: 'entry:e-1', when: '2026-12-01T10:00:00Z' },
    ])
    render(<Audit />)
    await screen.findByText('approve', { selector: 'td' })
    const rows = screen.getAllByRole('row').slice(1)
    expect(rows[0]).toHaveTextContent('approve')
    expect(rows[0]).toHaveTextContent('ana')
    await userEvent.selectOptions(screen.getByLabelText('Action'), 'create')
    expect(screen.getAllByRole('row')).toHaveLength(2)
    expect(screen.getByText('1 of 2 records, newest first.')).toBeInTheDocument()
  })
})
