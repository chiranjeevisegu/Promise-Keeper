import { useState } from 'react'
import { Search } from 'lucide-react'
import { api, type Readiness, type User } from './api'
import { Button, ErrorMessage } from './components'

const sections = [
  {
    title: 'Create your first meeting',
    steps: [
      'Open Settings and create a profile with a name and email. Use the same name when assigning transcript speakers and commitment owners.',
      'Open Meetings, choose New meeting, and save its title, date, and owner. The meeting owner organizes the record. Each commitment has its own owner.',
    ],
    href: '#/meetings/new', action: 'Create a meeting',
  },
  {
    title: 'Upload a recording or paste a transcript',
    steps: [
      'Open a saved meeting. In Audio transcription, choose an MP3, WAV, M4A, or MP4 recording, then select Transcribe recording. The limit is 100 MiB and 60 minutes.',
      'Choose English for a known English recording if automatic language detection gives unexpected text. Speaker detection is optional when configured.',
      'Review the transcript and correct speaker names before analysis. Audio segments retain their timestamps.',
      'For written notes, paste speaker-labelled lines into Manual transcript and save. If another editor has saved newer text, compare both versions before choosing what to keep.',
    ],
    href: '#/meetings', action: 'Open meetings',
  },
  {
    title: 'Review the suggested commitments',
    steps: [
      'Under Commitment review, choose Manual transcript or Audio transcript to match the source you saved, then select Analyze saved transcript.',
      'Read each original quote. Select Confirm this commitment for accepted work and correct the owner, task, recipient, and deadline. Leave uncertain details blank.',
      'A suggestion or request needs context to establish whether somebody accepted it. Check conditions and refusals before confirming. A score helps select candidates for review.',
      'Use Add a missed commitment to select an overlooked source line. Finish review saves the selected entries to the Promise Ledger and dismisses the rest.',
      'If automatic analysis is unavailable, choose Review transcript manually and enter the details for the lines you select.',
    ],
    href: '#/meetings', action: 'Review a meeting',
  },
  {
    title: 'Set dates, prerequisites, and completion evidence',
    steps: [
      'Open Promise Ledger and choose Manage commitment. Confirm the calendar date behind wording such as Friday. Reminders use this confirmed date.',
      'Find a prerequisite and link a commitment that must finish first. View dependency graph shows the direction from prerequisite to dependent.',
      'Update progress as work proceeds. To complete an item, finish its prerequisites and attach a note or evidence URL, then explicitly confirm completion.',
      'Evidence review lets a reviewer record whether the submitted evidence supports completion. Profiles are shared workspace labels in this pilot.',
    ],
    href: '#/ledger', action: 'Open Promise Ledger',
  },
  {
    title: 'Find answers in past meetings',
    steps: [
      'Open Memory Explorer. Search for a task or ask a question, such as What did Rahul say about the API? Use meeting or owner filters to narrow the evidence.',
      'Open the cited meeting and check the quoted passage. When an answer cannot be supported, try a narrower question or inspect the search matches.',
      'Keyword search remains available while semantic search is being configured. Corrected source evidence is excluded from current promise retrieval until reviewed again.',
    ],
    href: '#/memory', action: 'Open Memory Explorer',
  },
  {
    title: 'Enable reminders and inspect risks',
    steps: [
      'Open Notifications, choose your profile, and enable the reminders you want. Set the timezone, reminder lead time, and daily summary time.',
      'Confirm due dates in the ledger. Use Check now to populate the inbox immediately. Follow-up drafts can be copied and sent by the user.',
      'Insights shows open work, historical patterns, risk reasons, and the dependency graph. Its priority scores summarize dates and blockers.',
    ],
    href: '#/notifications', action: 'Configure reminders',
  },
  {
    title: 'Recheck a commitment after a transcript correction',
    steps: [
      'Changing transcript wording or speaker names marks earlier commitments as needing source review. The ledger retains the original approved evidence for inspection.',
      'Open View approved source to inspect the saved evidence, then open the meeting and analyze the corrected source. Approve the commitments that remain valid.',
      'A changed quote creates a separate approved entry. Cancel a superseded entry through Manage commitment after checking its replacement.',
      'Commitments needing source review pause new reminders and follow-up drafts and require renewed approval before completion.',
    ],
    href: '#/ledger', action: 'Inspect saved commitments',
  },
]

const sample = "Rahul: The API gateway caches results for thirty seconds.\nPriya: I'll send the launch checklist to Rahul by Friday.\nMaya: We should improve the deployment checklist."

export function Guide({ users }: { users: User[] }) {
  const [query, setQuery] = useState('')
  const [readiness, setReadiness] = useState<Readiness>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [checkedAt, setCheckedAt] = useState<string>()
  const visible = sections.filter(section => (section.title + ' ' + section.steps.join(' ')).toLowerCase().includes(query.trim().toLowerCase()))

  async function checkSetup() {
    setBusy(true)
    setError('')
    setReadiness(undefined)
    setCheckedAt(undefined)
    try {
      setReadiness(await api.readiness())
      setCheckedAt(new Date().toLocaleTimeString())
    }
    catch (failure) { setError((failure as Error).message) }
    finally { setBusy(false) }
  }

  return <>
    <header className="page-heading"><div><h1>How to use Promise Keeper</h1>
      <p>Capture a meeting, approve its commitments, and track the work with the original evidence.</p></div>
      <a className="button button-primary" href={users.length ? '#/meetings/new' : '#/settings'}>{users.length ? 'Create a meeting' : 'Create your profile'}</a>
    </header>
    <section className="panel guide-intro">
      <h2>Try a short example</h2>
      <p>Create a meeting, paste these lines into Manual transcript, and save. Analyze that source and review Priya’s commitment before adding it to the ledger.</p>
      <pre className="guide-sample">{sample}</pre>
      <Button variant="outline" onClick={async () => {
        setCopied(false)
        setError('')
        try { await navigator.clipboard.writeText(sample); setCopied(true) }
        catch { setError('Select the example text and copy it to your clipboard.') }
      }}>Copy example transcript</Button>
      {copied && <p role="status">Example copied.</p>}
    </section>
    <label className="search guide-search"><Search size={18} /><input type="search" aria-label="Search the user guide" placeholder="Find help with recordings, deadlines, or review" value={query} onChange={event => setQuery(event.target.value)} /></label>
    <div className="guide-sections">
      {visible.map(section => <section className="panel guide-section" key={section.title}>
        <h2>{section.title}</h2>
        <ol>{section.steps.map(step => <li key={step}>{step}</li>)}</ol>
        <a className="text-link" href={section.href}>{section.action}</a>
      </section>)}
      {!visible.length && <p role="status">No matching instructions. Try “recording”, “review”, or “deadline”.</p>}
    </div>
    <section className="panel guide-intro">
      <h2>Check your workspace setup</h2>
      <p>If suggestions or automatic details are unavailable, check the available capabilities here. You can use manual transcript review while the administrator restores a model service.</p>
      <Button variant="outline" disabled={busy} onClick={() => void checkSetup()}>{busy ? 'Checking setup…' : 'Check workspace setup'}</Button>
      <ErrorMessage error={error} />
      {checkedAt && <p role="status">Setup checked at {checkedAt}.</p>}
      {readiness && <dl className="guide-capabilities">
        <div><dt>Saved workspace</dt><dd>{readiness.database === 'available' ? 'Available' : 'Needs attention'}</dd></div>
        <div><dt>Commitment suggestions</dt><dd>{readiness.classifier === 'configured' ? 'Model files configured' : 'Use manual review'}</dd></div>
        <div><dt>Automatic details and answers</dt><dd>{readiness.extraction === 'available' ? 'Service and model available' : 'Service needs attention'}</dd></div>
        <div><dt>Semantic search</dt><dd>{readiness.semantic_search === 'configured' ? 'Model files configured' : 'Keyword search available'}</dd></div>
      </dl>}
      <p>File and service checks show setup availability. Check each suggested commitment against its original quote.</p>
    </section>
  </>
}
