# Stability review and implementation plan

Reviewed on 15 December 2026.

## Implementation update

The local pilot now includes manual transcript conflict protection, immutable source snapshots, a source-change warning in the ledger, a searchable in-app User guide, setup checks, and a CPU launch option. This section records work completed after the original review below.

| Review item | Current implementation |
| --- | --- |
| S01 | Approved commitments record their source revision. Source edits preserve the previous snapshot and mark earlier approvals for review. Affected entries pause new reminders and follow-up drafts and require review before completion. Current promise retrieval excludes them. |
| S02 | Manual saves check the expected saved timestamp under a database write lock. A stale save returns 409. The editor preserves the draft and displays the latest saved text for comparison. |
| S08 | The guide exposes file and service availability checks. The CPU runtime on localhost port 11435 passed the real extraction check after generation on port 11434 timed out. Both launch scripts support `-CpuOnly`. |
| S11 | Both backup entry points use the integrity-checked backup routine and remove copied sessions. |
| S12 | `/api/readiness` reports database access, model-file configuration, and model-service availability. Distributed metrics and alerting remain open. |
| S13 | Transcript conflict recovery, an unsaved-edit browser-close warning, contextual help, and the in-app guide are implemented. Durable jobs and progress after navigation remain open. |

Reapproval preserves a promise ID when its quote, speaker, timestamp, and occurrence remain the same. A corrected deadline clears the previously confirmed calendar date. Changing the work on a completed commitment moves it and completed dependents to an unverified state. Lifecycle versions advance so an older management form cannot overwrite the newer review.

Changed quote or speaker evidence creates a separate approval entry. Users can inspect the original source and cancel a superseded entry. Legacy approvals receive a snapshot only when their evidence matches the saved source. An unmatched legacy approval is marked for review.

Verification after implementation passed 38 backend tests, the frontend build, desktop and mobile Chrome workflows, and a real classifier/extraction/approval/retrieval run using the CPU runtime. Test workspaces were temporary. The original observations below remain the record of the audit.

Manual transcript API clients must read `updated_at` from `GET /api/meetings/{id}/transcript` and send it as `expected_updated_at` on an update. First creation accepts a null or omitted token. An update with a missing or stale token returns 409. The browser client follows this contract.

For this prepared workspace, launch from `backend` with `.\run-pilot.ps1 -CpuOnly`. It verifies the local classifier and model service before opening the shared local demo. The launcher defaults to passwordless access at the user's request. Add `-RequirePassword` to enable workspace sign-in. For a fresh checkout, install Ollama and download the documented models first. GPU discovery can be disabled for a CPU runtime using the supported environment settings. [Ollama GPU configuration](https://github.com/ollama/ollama/blob/main/docs/gpu.mdx)

Individual accounts, company isolation, durable job processing, distributed coordination, broader independent accuracy validation, and the remaining operational work are still listed in the backlog.


Promise Keeper supports a local workspace with explicit review before commitments enter the ledger. The current code has working controls for approval, stale review rejection, duplicate prevention, audio edit conflicts, dependency cycles, and completion evidence. Company deployment requires additional work on source history, identity, durable processing, and coordination across processes.

This review covers the working tree based on commit `cc1c514`, including the existing local review-routing changes. Recommendations below describe proposed work. The planning order assumes a protected local pilot first, followed by a service used by several companies.

[Verification](#verification) · [Priorities](#prioritized-work) · [Proposed architecture](#proposed-architecture) · [Implementation sequence](#implementation-sequence) · [Release checks](#release-checks)

## Verification

### Checks run during this review

| Check | Observed result | Interpretation |
| --- | --- | --- |
| Backend regression suite | 30 tests passed in 24.011 seconds | Covers API workflows, restarts, evidence rules, reminders, and selected concurrency cases. Several model-dependent tests use mocks. |
| Frontend build | TypeScript check and Vite build passed | Confirms the current frontend compiles. |
| Installed Python dependency compatibility | `pip check` reported no broken requirements | Confirms installed package requirements are compatible. A separate Python advisory scan remains outstanding. |
| Frontend dependency advisory check | `npm audit --json` reported zero advisories | Registry result at review time for the current lockfile. |
| Real classifier readiness | Classifier inference passed | The local trained export loaded and produced valid scores. |
| Live field extraction | Readiness command exited with failure because live Ollama extraction was unavailable | Restore or diagnose the local model service before demonstrating automatic field extraction. |
| Manual transcript edit conflicts | Reproduced two successful saves against the same original text | The second save overwrote the first without a version conflict. |
| Confirmed evidence after source replacement | Reproduced a retained promise with its old quote after replacing the transcript | The API response had no source revision or stale-source marker. |

The editing checks used a disposable SQLite workspace and manual commitment review. They did not need model predictions or access to the user's workspace database. The live readiness failure was recorded as observed. Its underlying service cause was not diagnosed in this documentation task.

### Earlier results inspected

These artifacts already existed locally. Their measurements were not rerun during this review.

| Evidence | Recorded result | Scope |
| --- | --- | --- |
| `backend/data/company-check-after/results.json` | A 2,937-word scripted meeting routed 10 explicit reference commitments and produced 23 candidates. The reviewed workflow passed. | Authored text scenario with 13 extra candidates requiring review. |
| `backend/data/company-check-after/load-check.json` | 25 concurrent readers, 250 successful requests, approximately 197 ms at the 95th percentile. | A short local read test lasting approximately 1.35 seconds. |
| `backend/data/phase8/standup-evaluation-english.json` | The first standup caught 1 of 1 selected reference events and the second caught 6 of 7. | Selected positive references. Exhaustive precision is still unmeasured. |

Local data and model exports are ignored by Git, so a fresh clone needs the documented assets to reproduce these experiments.

## Existing safeguards

Preserve these behaviors while changing the architecture.

- A LangGraph interrupt requires explicit approval before ledger storage.
- The transcript input hash rejects approvals against a changed source.
- Completed checkpoint saves and evidence keys prevent duplicate ledger inserts on retries.
- Audio edits use a version token and return a conflict when the token is stale.
- Lifecycle and evidence-review writes check their current versions.
- Completion needs evidence and completed prerequisites.
- Dependency cycles are rejected.
- Retrieval validates selected passage identifiers and literal source quotes.
- Missing embeddings have a keyword retrieval fallback.
- Missing classifier support has an explicit manual review path.
- Private pilot sessions have expiry, revocation, cookie restrictions, and write-origin checks.
- The main backup command uses SQLite's backup API, checks integrity, and removes copied sessions.

Relevant code lives in [commitment_routes.py](../backend/app/commitment_routes.py), [ledger.py](../backend/app/ledger.py), [audio_routes.py](../backend/app/audio_routes.py), [lifecycle_routes.py](../backend/app/lifecycle_routes.py), [memory_routes.py](../backend/app/memory_routes.py), and [auth.py](../backend/app/auth.py).

## Prioritized work

Priority is a planning aid. P1 contains current correctness concerns and prerequisites for company use. P2 covers operational reliability and maintainability. P3 covers improvements to product decisions and measurement.

| ID | Priority | Update | Main reason |
| --- | --- | --- | --- |
| S01 | P1 | Version source evidence and reconcile confirmed promises after edits | A retained quote can disagree with the current transcript. |
| S02 | P1 | Add optimistic concurrency to manual transcript saves | An older draft can overwrite another editor's work. |
| S03 | P1 | Add individual authentication, roles, and organization boundaries | Shared workspace credentials cannot establish individual accountability or company isolation. |
| S04 | P1 | Move heavy processing into durable jobs | Web request lifetime currently contains transcription and extraction work. |
| S05 | P1 | Coordinate writes and scheduling across processes | Existing Python locks and scheduler ownership are local to each process. |
| S06 | P1 | Complete independent model and extraction validation | Existing scores do not establish production accuracy. |
| S07 | P2 | Add admission limits and processing budgets | Upload size limits alone do not bound total resource consumption. |
| S08 | P2 | Make configuration and model readiness reproducible | The local export exists, while live extraction currently fails its readiness check. |
| S09 | P2 | Paginate listings and maintain a persistent retrieval index | Broad scans and per-query index reconstruction will grow with workspace size. |
| S10 | P2 | Introduce versioned database migrations | Startup currently creates tables and performs selected ad hoc upgrades. |
| S11 | P2 | Consolidate backup and restore procedures | Two backup entry points have different session handling. |
| S12 | P2 | Add service metrics and separate health checks | A static health response cannot establish processing readiness. |
| S13 | P2 | Add progress, cancellation, and draft recovery to the frontend | Long requests provide limited recovery options after navigation or interruption. |
| S14 | P2 | Add repeatable CI and controlled dependency upgrades | A local passing test run does not automatically protect future commits. |
| S15 | P2 | Define retention, export, and deletion behavior | Evidence, checkpoints, vectors, and backups need consistent lifecycle rules. |
| S16 | P2 | Align timezone and owner identity handling | Name-based ownership and server-local dates can produce ambiguous reminders. |
| S17 | P3 | Distinguish rule-based risk scores from measured probabilities | The existing risk function uses fixed weights and thresholds. |

### S01. Source revisions and confirmed evidence

**Observed behavior.** Save a transcript, approve a promise, then replace the transcript with unrelated text. The confirmed promise keeps the old quote. Its response contains no source revision or stale-source flag. Audio text and speaker edits also invalidate vectors without recording a historical source revision on the promise.

[Manual transcript writes](../backend/app/routes.py) · [Audio edits](../backend/app/audio_routes.py) · [Ledger writes](../backend/app/ledger.py) · [Evidence documents](../backend/app/memory.py)

**User impact.** Search can return a confirmed quote that a user cannot find in the current transcript. A corrected speaker name or removed statement can leave an older owner and task appearing current.

**Proposed update.** Store immutable transcript revisions and attach each approved promise to its exact revision and source span. When a source changes, record the relationship and mark affected promises for review. Retain the historical evidence and expose its revision in the UI. Current search and reminders should follow an explicit policy for superseded promises.

**Acceptance checks.** Correct a task, change its speaker, remove its source sentence, and reorder segments. Each case must retain the original approval history, show the source change, and require the appropriate reconciliation. Confirm that current search and historical search produce the intended results.

### S02. Manual transcript save conflicts

**Observed behavior.** Two clients read the same transcript. Each saves a different version. Both requests return 200 and the later write replaces the earlier one. The request body has no expected-version field. Audio editing already has a suitable version-checking pattern.

[save_transcript](../backend/app/routes.py) · [Transcript schema](../backend/app/schemas.py) · [Audio version checks](../backend/app/audio_routes.py)

**Proposed update.** Return a revision token with manual transcript reads and require it on updates. Check and replace the revision atomically. Return 409 when the editor's version is stale and keep their draft available so they can compare or recover it. Plan compatibility for existing callers when changing the API.

**Acceptance checks.** Repeat the two-editor scenario. The stale save must return a conflict and preserve the first saved edit. A refresh and deliberate resubmission should succeed. Test an empty transcript and a legacy record as well.

### S03. Company isolation and individual accountability

**Observed behavior.** The pilot authenticates a shared workspace password. Profile IDs are supplied in lifecycle and evidence-review requests. A profile records the selected name, while the session establishes access to the whole workspace. The schema has no organization membership boundary.

[Authentication](../backend/app/auth.py) · [Models](../backend/app/models.py) · [Lifecycle actor](../backend/app/lifecycle_routes.py) · [Evidence reviewer](../backend/app/insight_routes.py)

**Proposed update.** Add individual accounts, organization membership, invitations, and roles. Derive audit actors from the authenticated identity. Scope meetings, promises, jobs, vectors, reminders, and exports to an organization. Apply authorization at each API boundary and inside workers. Protect retrieval before passages reach the model.

PostgreSQL row policies can add a database boundary. Configure the application role carefully because privileged roles and table owners may bypass normal policies. [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)

**Acceptance checks.** A member of company A must be unable to read, edit, cite, export, or reference company B's records using guessed IDs. Test every route family, background jobs, cached results, and evidence review. Changing a submitted actor ID must not change the authenticated audit actor.

### S04. Durable jobs for transcription and analysis

**Observed behavior.** Upload processing invokes transcription before returning. Commitment analysis invokes the graph synchronously. Extraction calls Ollama sequentially for candidate lines. The audio module rejects a second transcription with a process-local lock.

[Upload route](../backend/app/audio_routes.py) · [Transcription](../backend/app/audio.py) · [Analysis route](../backend/app/commitment_routes.py) · [Extraction loop](../backend/app/commitment_graph.py)

**Proposed update.** Persist the upload and a job record, return 202 with a job ID, and run transcription and analysis in separate worker processes. Expose queued, running, retrying, completed, failed, and cancelled states. Store progress and the stage currently running. Resume the existing human approval workflow after processing completes.

Store the source revision, model version, and processing settings on the job. Make enqueue publication recoverable with a transactional outbox or a database-backed dispatcher. Deduplicate submission by organization, source revision, operation, and explicit retry intent. Store files in persistent local storage for a pilot and shared object storage when workers run on separate hosts.

Retries need bounded backoff and effects that are safe to repeat. A queue library alone does not establish those properties. [Celery task semantics](https://docs.celeryq.dev/en/stable/userguide/tasks.html)

**Acceptance checks.** Kill a worker during transcription, restart the API during analysis, retry a submission, and temporarily stop the model service. The job must reach a recoverable state with consistent output and a visible explanation.

### S05. Coordination across processes

**Observed behavior.** Meeting locks, the transcription lock, and login throttling live in Python memory. Each app startup creates its own reminder scheduler. SQLite-specific insert statements, explicit write locks, and the SQLite LangGraph checkpointer are used in the current implementation.

[Meeting locks](../backend/app/commitment_storage.py) · [Scheduler startup](../backend/app/main.py) · [Reminder transactions](../backend/app/notifications.py) · [Database](../backend/app/database.py)

**Proposed update.** Preserve the simple single-process mode for the local pilot. For company deployment, migrate shared application state and checkpoints deliberately, use database-backed job claims or distributed coordination, and give scheduling one explicit owner. Include lifecycle writes and approval resumes in the transaction design.

Adding API processes also duplicates process-local model memory. Size API and inference workers independently and measure memory before changing replica counts. [FastAPI deployment concepts](https://fastapi.tiangolo.com/deployment/concepts/)

**Acceptance checks.** Run at least two API processes and two processing workers. Submit the same operation concurrently, update one promise from two clients, and run scheduler failover. Verify no lost updates, duplicate ledger rows, or duplicated notification effects. The existing notification uniqueness constraint should remain effective.

### S06. Independent accuracy and extraction validation

**Observed behavior.** The local scripted scenario caught ten explicit promises after a direct-action routing rule was added, while surfacing thirteen extra candidates. Public standup references still miss one selected event. Their labels cover selected events, so they cannot establish precision.

[Classifier and routing](../backend/app/commitment_model.py) · [Standup evaluator](../backend/evaluate_standups.py) · [Frozen-model evaluator](../backend/evaluate_commitments.py)

**Proposed update.** Independently annotate complete fresh meetings before showing predictions. Include implicit commitments, refusals, conditions, quoted examples, reassigned owners, absent deadlines, and later corrections. Preserve meeting-level train, validation, and test separation.

Measure review precision, recall, F1, and review burden. Report six-class model metrics separately from the combined routing policy. Score task meaning, owner, recipient, deadline presence, and deadline normalization. Evaluate speech recognition and speaker assignment on recordings, including commitments missing from the transcript. Record reviewer agreement and resolve disagreements.

**Acceptance checks.** Publish the evaluation protocol, sample counts, error categories, and uncertainty. Select release targets for the intended users before accepting a model version. Retain human confirmation while the product depends on it.

### S07. Admission limits and total processing budgets

**Observed behavior.** Recordings have size and duration limits. There is no durable per-company queue quota, and the extraction loop has a per-request timeout without an overall job deadline.

**Proposed update.** Limit queued and running jobs, total uploaded bytes, and concurrent model calls. Add fair scheduling between companies, upload rate limits, model concurrency limits, a total job deadline, and a visible retry policy. Enforce the body limit at the ingress as well as in application validation. Account for temporary disk space and decoded audio memory.

**Acceptance checks.** Submit large and small recordings together. The service must reject or queue excess work with an understandable response while permitting normal reads. Recover queued work after restart and clean up expired uploads safely.

### S08. Configuration and model readiness

**Observed behavior.** A fresh source checkout omits model exports and local data. Classifier selection can fall back to a workspace experiment directory. The classifier loaded during this review, while live extraction failed its readiness check. Authentication is optional when its environment settings are absent.

[Model selection](../backend/app/commitment_model.py) · [Readiness command](../backend/check_commitment_setup.py) · [Pilot launcher](../backend/run-pilot.ps1)

**Proposed update.** Provide an example configuration with documented defaults and a single supported production entry point. Make deployment mode explicit. Require authentication settings in that mode. Record model revisions and checksums, tokenizer files, routing thresholds, and compatible package versions. Verify optional and required capabilities separately.

**Acceptance checks.** Start from a clean checkout on another machine. The documented steps should produce either a ready service or an actionable capability warning. Test missing weights, an unavailable Ollama model, incorrect origins, and missing credentials.

### S09. Listing and retrieval growth

**Observed behavior.** Meeting and profile listings return complete collections. Memory retrieval builds evidence documents in application memory, loads cached vectors, and constructs a FAISS index for a query. A lock serializes embedding work within a process.

[Listings](../backend/app/routes.py) · [Evidence construction and semantic retrieval](../backend/app/memory.py) · [Frontend initial loading](../frontend/src/main.tsx)

**Proposed update.** Add pagination and server-side filtering. Maintain an incremental index keyed by organization and source revision, with an explicit model signature. Bound candidate retrieval before ranking. Preserve keyword fallback and exact citation checks. Recheck access and source validity when returning results after slow processing.

**Acceptance checks.** Measure memory, latency, and database work at progressively larger corpus sizes. Exercise cold caches, source edits, concurrent deletion, and index rebuilds. Verify authorized citations after each operation.

### S10. Versioned schema migrations

**Observed behavior.** Startup creates missing tables, adds selected columns, and backfills the ledger. Existing writes use SQLite-specific SQL, so switching the database URL alone cannot migrate this application.

[Database startup](../backend/app/database.py) · [Ledger backfill](../backend/app/ledger.py)

**Proposed update.** Introduce versioned migrations and a recorded schema version. Rehearse upgrades against copies of older databases. Treat checkpoint migration and indexes as part of the plan. Keep model inference outside schema migration steps.

**Acceptance checks.** Restore an older database, migrate it, and verify transcripts, approvals, dates, evidence reviews, vectors, and reminders. Test interrupted upgrades and the documented recovery path.

### S11. Backup, restore, and recovery ownership

**Observed behavior.** `backup_workspace.py` removes sessions from the copy. The older `pilot.py` snapshot path copies the database without the same session-removal logic. Integrity checks already exist.

[Main backup command](../backend/backup_workspace.py) · [Alternative pilot path](../backend/pilot.py)

**Proposed update.** Consolidate supported backup entry points. Document the database, model manifest, configuration, source file storage, and index rebuild requirements. Define retention and recovery objectives for the chosen deployment. Use restricted backup access and rehearse restores.

**Acceptance checks.** Restore into a separate directory, verify that copied sessions do not authenticate, resume a paused review, and check ledger counts and reminder deduplication. Record the measured recovery time.

### S12. Health checks and operating visibility

**Observed behavior.** `/api/health` returns a fixed success object. Useful processing logs exist, but the repository has no shared request/job tracing or operational metrics endpoint.

**Proposed update.** Separate liveness from database and capability readiness. Report optional model degradation without unnecessarily disabling manual review. Measure request latency, failed requests, job age, stage duration, active workers, retry counts, reminder delivery lag, and resource usage. Attach a request ID and job ID to logs while minimizing stored transcript content.

**Acceptance checks.** Simulate a stopped model service, a locked or unavailable database, a full disk, a stuck worker, and a growing queue. Confirm the correct signal reaches the operator.

### S13. Frontend recovery

**Observed behavior.** The API client uses fetch without an explicit timeout or AbortSignal. Long processing appears as a busy operation. The current frontend has no durable processing job UI.

[API client](../frontend/src/api.ts) · [Commitment review](../frontend/src/commitments.tsx) · [Audio UI](../frontend/src/audio.tsx)

**Proposed update.** Add job progress and reconnect handling after S04. Preserve unsaved edits across temporary failures and warn before losing a draft. Cancel reads on navigation and make job cancellation an explicit server operation. Let a user recover from session expiry without losing edited content.

**Acceptance checks.** Refresh during a job, navigate away, disconnect the network, expire a session, and reopen the workspace. The user must be able to find the job and understand which edits were saved.

### S14. Repeatable delivery

**Observed behavior.** A frontend lockfile is tracked. Python dependency files specify version ranges. The tracked repository has no CI workflow or Dockerfile.

**Proposed update.** Add CI for backend tests, frontend build, static checks, dependency advisory scans, and migration checks. Define a supported Python and Node matrix. Pin production Python resolution and make dependency updates reviewable. If container deployment is chosen, add verified images, non-root execution, persistence configuration, resource limits, and startup checks.

**Acceptance checks.** Build and test from a clean checkout with pinned dependencies. Keep model-backed acceptance checks separate from fast mocked regressions and run both on the appropriate schedule.

### S15. Retention and deletion

**Observed behavior.** Meeting and audio deletion remove associated records and vectors. Correcting a source can retain prior approved promises. Backups form another copy of workspace history.

**Proposed update.** Define what source deletion, promise cancellation, organization export, and organization deletion mean. Apply that policy to revisions, checkpoints, vectors, job payloads, temporary media, and backups. Record retention durations and authorized export scope.

**Acceptance checks.** Search after deletion, inspect queued jobs that refer to deleted sources, verify dependent commitments, and run the backup expiry procedure. Retention rules should account for references and historical approvals.

### S16. Timezone and stable owner identity

**Observed behavior.** Reminders use the profile timezone. Several risk and lifecycle calculations use the server date. Reminder ownership matches normalized names and excludes ambiguous duplicate names.

[Reminder matching](../backend/app/notifications.py) · [Risk calculations](../backend/app/insights.py) · [Date handling](../backend/app/promise_dates.py)

**Proposed update.** Associate accepted commitments with a stable member ID while preserving the spoken name. Decide whether deadlines follow the company, meeting, or owner timezone, and apply that policy consistently. Preserve original deadline wording and explicit user confirmation.

**Acceptance checks.** Create two members with the same display name, rename an owner, cross midnight in different timezones, and test a daylight-saving transition. Risk labels and reminder dates should agree.

### S17. Risk-score meaning

**Observed behavior.** Risk scores use fixed contributions for overdue dates, pending work, and blocked prerequisites. The UI already shows explanatory reasons.

**Proposed update.** Keep the reasons visible and describe the value as a rule-based priority score. If introducing predicted failure probabilities, validate them against actual outcomes, measure calibration, and report uncertainty.

**Acceptance checks.** A score of 85 must not be presented as an 85% chance of failure without supporting calibration. Test score behavior after dates, prerequisites, or status change.

## Proposed architecture

This diagram describes the company deployment proposed by S03–S12.

```mermaid
flowchart LR
    Browser["Browser<br/>Authenticated company member"]
    API["API instances<br/>Authorization and bounded requests"]
    DB[("PostgreSQL<br/>Organizations, revisions, promises and jobs")]
    Files[("Persistent media storage")]
    Dispatch["Outbox dispatcher"]
    Queue["Durable queue<br/>Company quotas and bounded retries"]
    Workers["Processing workers<br/>Transcription and analysis"]
    Models["Model services<br/>Bounded inference capacity"]
    Review["Saved review state<br/>Explicit approval"]
    Schedule["Scheduler owner<br/>Reminder dispatch"]

    Browser --> API
    API --> DB
    API --> Files
    DB --> Dispatch --> Queue --> Workers
    Files --> Workers
    Workers --> Models
    Workers --> DB
    Workers --> Review
    Review --> API
    Schedule --> DB
```

The job record is the durable source of processing status. A queue receipt alone cannot establish that the corresponding database write succeeded. Source revisions identify the input being processed, and approval remains attached to the reviewed revision.

The scheduler should have explicit ownership across replicas. APScheduler's documentation discusses the coordination limitations of using multiple processes. [APScheduler deployment FAQ](https://apscheduler.readthedocs.io/en/3.x/faq.html)

## Implementation sequence

| Stage | Work | Completion evidence |
| --- | --- | --- |
| 1. Protect current edits and evidence | S01, S02, diagnose S08 extraction readiness | Two-editor conflicts are rejected. Source changes are visible on existing promises. Model capability checks are actionable. |
| 2. Establish identity and storage boundaries | S03, S10, consolidate S11 | Company access tests pass. Migrations and restore are rehearsed. Audit actors come from authenticated sessions. |
| 3. Make processing durable | S04, S05, S07, S13 | Restart and worker-kill tests recover jobs. Duplicate submissions preserve consistent state. Job progress survives refresh. |
| 4. Measure and operate | S09, S12, S14, S15, S16 | Mixed workload tests, alerts, retention checks, and repeatable builds pass. |
| 5. Establish accuracy targets | S06, then S17 if predictive risk is added | Independent labels, field scores, and measured review burden support release decisions. |

Annotation preparation can run alongside the engineering work. Model release decisions should use a held-out set that was excluded from training, rule development, and threshold selection.

## Release checks

### Local pilot

- The regression suite and frontend build pass.
- The configured capabilities match what the UI offers.
- Manual editing rejects stale saves.
- Approved promises show their source revision and any later source correction.
- Missing inference services have clear recovery steps.
- Backup and restore pass against the actual workspace format.
- The user understands where human approval is required.

### Company deployment

- Identity, organization isolation, and authorization tests pass across API routes and workers.
- Jobs survive API and worker restarts, with bounded retries and consistent output.
- A mixed workload covers concurrent uploads, inference, search, edits, reminders, and deletion.
- Multiple API processes and workers pass coordination tests.
- Operators can observe failures and restore the service.
- Retention and deletion behavior matches the documented policy.
- Independent model results meet the targets selected for the intended users.

Choose numeric service and accuracy targets after defining the expected workload and review tolerance. The earlier 250-request read test does not establish sustainable processing capacity.

### Workload matrix for the next validation run

| Scenario | Observe | Verify |
| --- | --- | --- |
| Many users reading while recordings process | Read latency, CPU, memory, queue age | Heavy work stays bounded and reads remain usable. |
| Bursts of maximum permitted uploads | Temporary disk, admission limits, wait time | Quotas apply and accepted work remains discoverable. |
| Worker terminated mid-stage | Lease expiry, retries, stored outputs | One consistent completed result or a recoverable failure. |
| Duplicate submit and retry | Jobs, transcript rows, ledger entries | Intended retries do not multiply records. |
| Concurrent source edit and approval | Revision checks, source history | Approval cannot silently attach to changed evidence. |
| Two companies with similar meetings | API, retrieval, citations, exports | Access remains within the authenticated company. |
| Model outage or slow response | Job budget, manual workflow, readiness | A useful degraded mode and a bounded failure path. |
| Backup restore with pending reviews | Database integrity, authentication, reminders | History and paused work recover consistently. |

## Commands used during this review

From `backend`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe check_commitment_setup.py
```

From `frontend`:

```powershell
npm.cmd run build
npm.cmd audit --json
```

The dependency advisory result is time-sensitive. Repeat it as part of releases. This review documents findings and the implementation backlog. The proposed architectural components still require implementation and verification.
