import { useEffect, useRef, useState } from 'react'

type Props = {
  disabled?: boolean
  onSubmit: (audio: Blob) => void
}

/** Records with the browser's MediaRecorder. The blob is sent as it is; nothing is stored. */
export function Recorder({ disabled, onSubmit }: Props) {
  const recorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const [recording, setRecording] = useState(false)
  const [clip, setClip] = useState<Blob | null>(null)
  const [url, setUrl] = useState<string | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const supported = typeof MediaRecorder !== 'undefined' && !!navigator.mediaDevices?.getUserMedia

  useEffect(() => () => {
    if (url) URL.revokeObjectURL(url)
  }, [url])

  async function start() {
    setProblem(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const media = new MediaRecorder(stream)
      chunks.current = []
      media.ondataavailable = (e) => chunks.current.push(e.data)
      media.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(chunks.current, { type: media.mimeType })
        setClip(blob)
        setUrl(URL.createObjectURL(blob))
      }
      recorder.current = media
      media.start()
      setClip(null)
      setUrl(null)
      setRecording(true)
    } catch {
      setProblem('The microphone cannot be used. Allow access in the browser, or type instead.')
    }
  }

  function stop() {
    recorder.current?.stop()
    setRecording(false)
  }

  if (!supported)
    return <p className="hint">This browser cannot record audio. Type the dictation instead.</p>

  return (
    <div className="recorder">
      {!recording ? (
        <button type="button" onClick={start} disabled={disabled}>
          {clip ? 'Record again' : 'Start recording'}
        </button>
      ) : (
        <button type="button" className="danger" onClick={stop}>
          Stop recording
        </button>
      )}
      {recording && <p role="status">Recording…</p>}
      {url && (
        <>
          <audio controls src={url} />
          <button type="button" className="primary" disabled={disabled} onClick={() => clip && onSubmit(clip)}>
            Create draft from recording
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
