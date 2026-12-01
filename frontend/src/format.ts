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
