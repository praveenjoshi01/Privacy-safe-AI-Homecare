import { ApiError } from './api/client'

/** A plain message and a way forward for an error from the server. */
export function explain(e: unknown): string {
  if (!(e instanceof ApiError)) return (e as Error)?.message ?? 'Something went wrong. Try again.'
  switch (e.kind) {
    case 'ModelUnavailable':
      return 'The language model cannot be reached right now. Choose another model above, or try again in a moment.'
    case 'ModelError':
      return 'The model answered, but not in a usable way. Try again, or choose another model.'
    case 'SpeechUnavailable':
      return 'Speech recognition is not available. Type the dictation instead.'
    case 'SpeechError':
      return 'The recording could not be turned into text. Record again, choose another file, or type the dictation instead.'
    case 'Timeout':
      return 'The server took too long to answer. Check the list of entries for this visit before trying again, since a draft may have been saved.'
    case 'Network':
      return 'The server cannot be reached. Check the connection and try again.'
    case 'InvalidState':
      if (/empty/i.test(e.detail))
        return 'Nothing was recognised in the dictation. Record again, choose another file, or type the dictation instead.'
      if (/language/i.test(e.detail)) return 'This language is not supported. Choose another spoken language.'
      return e.detail
    default:
      if (e.status >= 500)
        return 'The server could not do this (an internal error). Try again; if it keeps failing, tell the person running the demo.'
      return e.detail || 'Something went wrong. Try again.'
  }
}
