import { useEffect, useRef, useState } from 'react'

type Props = {
  disabled?: boolean
  onSubmit: (audio: Blob) => void
}

/**
 * Records with the browser's MediaRecorder, or takes an audio file the nurse picks.
 * Both end in one Blob that is sent as it is. Nothing is stored in the browser or on the server.
 */
export function Recorder({ disabled, onSubmit }: Props) {
  const recorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const [recording, setRecording] = useState(false)
  const [clip, setClip] = useState<Blob | null>(null)
  const [url, setUrl] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const canRecord = typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia

  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url)
    },
    [url],
  )

  function keep(blob: Blob | null) {
    setClip(blob)
    setUrl(blob ? URL.createObjectURL(blob) : null)
  }

  async function start() {
    setProblem(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const media = new MediaRecorder(stream)
      chunks.current = []
      media.ondataavailable = (e) => chunks.current.push(e.data)
      media.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        keep(new Blob(chunks.current, { type: media.mimeType }))
      }
      recorder.current = media
      media.start()
      keep(null)
      setRecording(true)
    } catch {
      setProblem('The microphone cannot be used. Allow access in the browser, or choose an audio file, or type instead.')
    }
  }

  function stop() {
    recorder.current?.stop()
    setRecording(false)
  }

  return (
    <div className="recorder">
      {canRecord ? (
        !recording ? (
          <button type="button" onClick={start} disabled={disabled}>
            {clip ? 'Record again' : 'Start recording'}
          </button>
        ) : (
          <button type="button" className="danger" onClick={stop}>
            Stop recording
          </button>
        )
      ) : (
        <p className="hint">This browser cannot record audio. Choose an audio file or type instead.</p>
      )}
      {recording && <p role="status">Recording…</p>}
      <label className="file">
        or choose an audio file
        <input
          type="file"
          accept="audio/*"
          disabled={disabled || recording}
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) keep(file)
            e.target.value = ''
          }}
        />
      </label>
      {url && (
        <>
          <audio controls src={url} />
          <button type="button" className="primary" disabled={disabled} onClick={() => clip && onSubmit(clip)}>
            Create draft from audio
          </button>
        </>
      )}
      {problem && (
        <p role="alert" className="error">
          {problem}
        </p>
      )}
    </div>
  )
}
