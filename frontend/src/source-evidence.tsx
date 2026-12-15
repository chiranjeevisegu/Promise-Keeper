import { useState } from 'react'
import { api, type PromiseRecord, type SourceEvidence } from './api'
import { Button, ErrorMessage } from './components'

export function ApprovedSource({ item }: { item: PromiseRecord }) {
  const [source, setSource] = useState<SourceEvidence>()
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function toggle() {
    setOpen(!open)
    if (open || source) return
    setBusy(true)
    setError('')
    try { setSource(await api.sourceEvidence(item.id)) }
    catch (failure) { setError((failure as Error).message) }
    finally { setBusy(false) }
  }

  return <section className="approved-source">
    {item.source_changed && <div className="source-warning" role="status">
      <strong>Source changed · review needed</strong>
      <p>The transcript has changed since this commitment was approved. New reminders and follow-up drafts are paused.</p>
      <a className="text-link" href={'#/meetings/' + item.meeting_id}>Review the current transcript</a>
    </div>}
    <Button variant="outline" disabled={busy} aria-expanded={open} onClick={() => void toggle()}>{busy ? 'Loading approved source…' : open ? 'Hide approved source' : 'View approved source'}</Button>
    {open && <div className="source-snapshot">
      <ErrorMessage error={error} />
      {source && <>
        <blockquote>{source.quote}</blockquote>
        <p>{source.speaker ?? 'Unknown speaker'}{source.start !== null && ' · ' + source.start.toFixed(2) + ' s'}</p>
        <small>{source.available ? 'Source revision ' + source.revision?.slice(0, 12) : 'This older approval has no complete source snapshot.'}
          {source.recorded_at && ' · Captured ' + new Date(source.recorded_at).toLocaleString()}</small>
      </>}
    </div>}
  </section>
}
