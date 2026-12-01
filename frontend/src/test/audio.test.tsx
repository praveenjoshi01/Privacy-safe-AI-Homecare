import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as api from '../api/client'
import { ApiError } from '../api/client'
import { Compare } from '../components/Compare'
import { Dictate } from '../components/Dictate'
import { Recorder } from '../components/Recorder'
import { explain } from '../errors'
import { groupVisits } from '../pages/Visits'
import type { VisitItem } from '../api/client'

vi.mock('../api/client', async (original) => ({
  ...(await original<typeof import('../api/client')>()),
  getLanguages: vi.fn(),
  getModels: vi.fn(),
  dictateText: vi.fn(),
  dictateAudio: vi.fn(),
}))
vi.mock('../auth', () => ({
  useAuth: () => ({ user: { id: 'n-01', name: 'ana', role: 'nurse', language: 'ro' } }),
}))
const m = vi.mocked(api)

class FakeRecorder {
  static last: FakeRecorder
  mimeType = 'audio/webm;codecs=opus'
  ondataavailable: ((e: { data: Blob }) => void) | null = null
  onstop: (() => void) | null = null
  constructor() {
    FakeRecorder.last = this
  }
  start() {}
  stop() {
    this.ondataavailable?.({ data: new Blob(['abc'], { type: this.mimeType }) })
    this.onstop?.()
  }
}

beforeEach(() => {
  vi.clearAllMocks()
  URL.createObjectURL = vi.fn(() => 'blob:x')
  URL.revokeObjectURL = vi.fn()
  m.getLanguages.mockResolvedValue({ languages: [{ code: 'ro', name: 'Română' }] })
  m.getModels.mockResolvedValue({ models: [{ name: 'fake', available: true }], default: 'fake' })
})

describe('recorder', () => {
  it('records with MediaRecorder and sends the blob unchanged', async () => {
    const stop = vi.fn()
    vi.stubGlobal('MediaRecorder', FakeRecorder)
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop }] }) },
    })
    const submit = vi.fn()
    render(<Recorder onSubmit={submit} />)
    await userEvent.click(screen.getByRole('button', { name: 'Start recording' }))
    expect(await screen.findByText('Recording…')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Stop recording' }))
    expect(stop).toHaveBeenCalled()
    await userEvent.click(await screen.findByRole('button', { name: 'Create draft from audio' }))
    const blob = submit.mock.calls[0][0] as Blob
    expect(blob.type).toBe('audio/webm;codecs=opus')
    expect(blob.size).toBe(3)
  })

  it('says so when the microphone is refused', async () => {
    vi.stubGlobal('MediaRecorder', FakeRecorder)
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia: vi.fn().mockRejectedValue(new Error('denied')) },
    })
    render(<Recorder onSubmit={vi.fn()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Start recording' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('microphone cannot be used')
  })

  it('sends a chosen audio file through the same path', async () => {
    vi.stubGlobal('MediaRecorder', undefined)
    const submit = vi.fn()
    render(<Recorder onSubmit={submit} />)
    expect(screen.getByText(/cannot record audio/)).toBeInTheDocument()
    const file = new File(['riff'], 'clip.mp4', { type: 'audio/mp4' })
    await userEvent.upload(screen.getByLabelText('or choose an audio file'), file)
    await userEvent.click(screen.getByRole('button', { name: 'Create draft from audio' }))
    expect(submit).toHaveBeenCalledWith(file)
  })
})

describe('dictate screen', () => {
  function renderDictate() {
    return render(
      <MemoryRouter>
        <Dictate visitId="v-01" />
      </MemoryRouter>,
    )
  }

  it('locks the form and shows the waiting state while drafting', async () => {
    m.dictateText.mockReturnValue(new Promise(() => {}))
    renderDictate()
    await userEvent.type(screen.getByLabelText('What happened during the visit?'), 'Bine.')
    await userEvent.click(screen.getByRole('button', { name: 'Create draft' }))
    expect(await screen.findByText(/Drafting. This usually takes about a minute/)).toBeInTheDocument()
    expect(screen.getByLabelText('What happened during the visit?')).toBeDisabled()
    expect(screen.getByLabelText('Model')).toBeDisabled()
  })

  it('unlocks with a way forward when the model is down', async () => {
    m.dictateText.mockRejectedValue(new ApiError(503, 'ModelUnavailable', 'gemma is down'))
    renderDictate()
    await userEvent.type(screen.getByLabelText('What happened during the visit?'), 'Bine.')
    await userEvent.click(screen.getByRole('button', { name: 'Create draft' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Choose another model')
    await waitFor(() => expect(screen.getByLabelText('Model')).toBeEnabled())
  })

  it('uploads a chosen file as audio', async () => {
    vi.stubGlobal('MediaRecorder', undefined)
    m.dictateAudio.mockReturnValue(new Promise(() => {}))
    renderDictate()
    await userEvent.click(screen.getByRole('button', { name: 'Record audio' }))
    const file = new File(['x'], 'a.webm', { type: 'audio/webm' })
    await userEvent.upload(screen.getByLabelText('or choose an audio file'), file)
    await userEvent.click(screen.getByRole('button', { name: 'Create draft from audio' }))
    await waitFor(() => expect(m.dictateAudio).toHaveBeenCalledWith('v-01', file, 'ro', 'fake'))
  })
})

describe('compare models', () => {
  const entry = { id: 'e-1', model: 'gemma', transcript: 'Bine.', transcript_language: 'ro' } as never

  it('drafts the same dictation again with another available model', async () => {
    m.getModels.mockResolvedValue({
      models: [
        { name: 'gemma', available: true },
        { name: 'claude', available: false },
        { name: 'qwen', available: true },
      ],
      default: 'gemma',
    })
    m.dictateText.mockResolvedValue({ entry: { id: 'e-2' } } as never)
    const created = vi.fn()
    render(<Compare visitId="v-01" entry={entry} onCreated={created} />)
    expect(await screen.findByRole('option', { name: 'qwen' })).toBeInTheDocument()
    expect(screen.queryByRole('option', { name: 'claude' })).toBeNull()
    await userEvent.click(screen.getByRole('button', { name: 'Compare models' }))
    await waitFor(() => expect(created).toHaveBeenCalledWith('e-2'))
    expect(m.dictateText).toHaveBeenCalledWith('v-01', 'Bine.', 'ro', 'qwen')
  })

  it('says so when there is no other model', async () => {
    m.getModels.mockResolvedValue({ models: [{ name: 'gemma', available: true }], default: 'gemma' })
    render(<Compare visitId="v-01" entry={entry} onCreated={vi.fn()} />)
    expect(await screen.findByText(/No other model/)).toBeInTheDocument()
  })
})

describe('error messages', () => {
  it.each([
    [503, 'ModelUnavailable', 'another model'],
    [502, 'ModelError', 'Try again'],
    [503, 'SpeechUnavailable', 'Type the dictation'],
    [422, 'SpeechError', 'Record again'],
    [409, 'InvalidState', 'not supported'],
    [409, 'InvalidState', 'Nothing was recognised'],
  ])('%s %s gives a way forward', (status, kind, expected) => {
    const detail =
      expected === 'Nothing was recognised'
        ? 'the dictation is empty'
        : kind === 'InvalidState'
          ? "the language 'xx' is not supported"
          : 'x'
    expect(explain(new ApiError(status, kind, detail))).toContain(expected)
  })
})

describe('visit grouping', () => {
  const now = new Date('2026-12-01T12:00:00')
  const item = (id: string, at: string, statuses: ('draft' | 'approved')[] = []): VisitItem => ({
    visit: { id, client_id: 'c', nurse_id: 'n', started_at: at, ended_at: null },
    client: { id: 'c', given_name: 'A', family_name: 'B', birth_date: '1940-01-01' },
    entries: statuses.map((s, i) => ({ id: `${id}-${i}`, status: s, author_id: 'n' })),
  })

  it('puts drafts first, then today unfinished, then the rest', () => {
    const groups = groupVisits(
      [
        item('old', '2026-11-20T09:00:00'),
        item('old-done', '2026-11-21T09:00:00', ['approved']),
        item('soon', '2026-12-03T09:00:00'),
        item('today-done', '2026-12-01T08:00:00', ['approved']),
        item('today-open', '2026-12-01T15:00:00'),
        item('drafted', '2026-12-01T10:00:00', ['draft']),
      ],
      now,
    )
    expect(groups.map((g) => [g.title, g.items.map((i) => i.visit.id)])).toEqual([
      ['Drafts waiting for your approval', ['drafted']],
      ['Today, still to do', ['today-open']],
      ['Today, done', ['today-done']],
      ['Upcoming', ['soon']],
      ['Earlier, without an approved entry', ['old']],
      ['Earlier, done', ['old-done']],
    ])
  })
})
