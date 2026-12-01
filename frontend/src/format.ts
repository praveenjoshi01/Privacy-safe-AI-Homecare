import type { Client, Finding, SourceRef } from './api/client'

export const clientName = (c: Client) => `${c.given_name} ${c.family_name}`

export function formatTime(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime())
    ? iso
    : d.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })
}

export function formatDate(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-GB', { dateStyle: 'medium' })
}

export const KIND_LABEL: Record<SourceRef['kind'], string> = {
  dictation: 'Dictation',
  finding: 'Finding',
  entry: 'Earlier entry',
  task: 'Open task',
  nurse: 'Typed by the nurse',
}

export function payloadText(payload: Record<string, unknown>): string {
  return Object.entries(payload)
    .map(([k, v]) => `${k.replaceAll('_', ' ')}: ${String(v)}`)
    .join('; ')
}

export const findingTitle = (f: Finding) => (f.type === 'wound' ? 'Wound finding' : 'Sensor finding')

/**
 * Indexes of the sentences grouped by section, in the order of the template.
 * Sections the template does not know follow in the order they first appear.
 */
export function sectionOrder(sentences: { section: string }[], template: string[]): number[] {
  const rank = new Map<string, number>(template.map((t, i) => [t, i]))
  for (const s of sentences) if (!rank.has(s.section)) rank.set(s.section, rank.size)
  return sentences
    .map((s, i) => ({ i, r: rank.get(s.section) ?? 0 }))
    .sort((a, b) => a.r - b.r || a.i - b.i)
    .map((x) => x.i)
}
