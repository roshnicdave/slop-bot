# Architecture

Slop Bot has one conversational agent and a durable autonomous production worker. Telegram is the agent's interface, not a parallel command interpreter.

```mermaid
flowchart LR
  Telegram --> Agent
  Agent -->|native function calls| Capabilities
  Capabilities --> State[(SQLite state and receipts)]
  Capabilities -->|durable work| Worker
  Worker --> Research --> Validation --> Render --> Publish
  State -->|results| Agent
  Agent -->|generated reply| Telegram
  Publish -->|confirmed event| Notifications
  Notifications -->|generated notice| Telegram
```

## Conversation

Standalone Instagram Reel URLs are saved as private references by shortcode without inference or automatic ingestion. Other messages, including the budget menu entry, go directly to the same Cloudflare Mistral agent. It receives a compact live summary, recent operator messages and native function definitions. Detailed activity, research, preferences and budget records are read on demand. The model may read more evidence or call a capability, consume its result, then write a normal reply. There is no phrase classifier, separate action-selection inference, or reply-template layer. `chat.py` only stores conversation memory and preferences.

`agent.py` owns the bounded function-calling loop. `agent_tools.py` exposes operational reads, run/pause, publishing, schedule, budget reduction, saved preferences and work enqueueing. Schemas describe API inputs, not user command phrases. Backend functions enforce access, typed arguments, spending limits and publication invariants. Neither prompts nor model output can grant credentials or arbitrary shell access.

Tool receipts persist before the next inference. Accepted asynchronous work is distinct from completed work. Stable child request IDs deduplicate enqueueing and allow multiple distinct tasks in one conversation turn. Production stays in the worker so chat does not wait for video rendering. A failed response never causes automatic replay of completed tools.

The model supports native function calls through the Workers AI binding. Worker transport preserves tool definitions and messages instead of forcing JSON conversational responses. Generated notifications are cached once per event and delivered according to recipient policy; failed generation remains pending for bounded retry.

## Autonomous production

Public exam blueprints provide a coverage map; bounded documentation crawling expands the source catalog beyond news and the checked starter bank. Source passages are numbered and copied in code, then reviewed independently against the worked example and exam objective. Repeated lessons are useful spaced practice: defaults are an eight-Reel lesson gap and 50-Reel identical-case gap, not a permanent claim ban. Source reviews remain fallible and are not described as executable proof.

A separate research process maintains three complete, preflighted text plans. Citation checks, source audit, title-only entailment and a blind diagram solver run before a draft becomes ready. Production consumes these plans without repeating text inference. Source drafting has a separate budget context within the shared free allowance; it cannot exhaust the editorial category. A path wake after staging and a six-hour timer replenish the reserve without holding the publication lock. Optional editorial planning and experiment proposals are not production prerequisites.

The worker stages one approved Reel and refills after consumption, subject to quota, quality and bounded attempts. Scheduled posting consumes ready work first. Jobs, usage reservations, source evidence, experiments and outcomes survive process restarts. The daemon sleeps to deadlines and wakes on a durable-inbox signal; it does not poll every minute.

Models may propose one-factor content experiments. Adoption requires comparable-age measurements, minimum samples and recorded evidence. This updates editorial policy, not model weights. There is no promise of viral performance or indefinite operation without credential renewal.

## Reliability and cost

All paid inference reserves integer microdollars before submission. The rolling monthly and per-job caps include uncertain charges. Cloudflare inference uses eligible Free-plan models, a shared conservative quota and provider-reported usage reconciliation, with no paid fallback. No extra local model or database service is required.

Publication states distinguish rejected container creation, processing and an uncertain final publish outcome. A definite client rejection restores the staged job; transport uncertainty remains held. Never submit another post to guess whether an unknown publish succeeded. Meta access checks pause publication on rejection and expose the reason to the agent; operator resume rechecks access.

Media is temporary staging. Confirmed publication or preview delivery removes local media; metadata, receipts and Telegram file IDs remain. Database backups are local and bounded; off-host disaster recovery is not implemented. Dependencies and account permissions can change, and provider outages can prevent replies or production.

## Verification and references

Tests cover the actual native function-call/result/reply cycle, executor state changes before confirmation, read-only conversation without a command router, enqueue deduplication, access controls, budget races, publication uncertainty, source proofs, media cleanup and repository hygiene. Live-model checks run against isolated database copies with side effects disabled.

Primary design references: [Cloudflare function calling](https://developers.cloudflare.com/workers-ai/features/function-calling/traditional/), [Mistral model API](https://developers.cloudflare.com/workers-ai/models/mistral-small-3.1-24b-instruct/), [effective agents](https://www.anthropic.com/engineering/building-effective-agents), and [AWS idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).

Operational state is projected from the ledger, authorization health, and current settings.
Historical job failures are available through activity inspection, rather than included as
current queue failures. Job status/error transitions are audited in `job_events`.
Phase-specific incidents have explicit open/resolved lifecycles; a successful credential
health check resolves access incidents without silently enabling publication.

The conversation context includes recent operator messages and current state. Prior AI
operational claims are not treated as evidence. Controls return structured state rather than prewritten replies. Missed slots are notified separately from live outages; changing error details alone does not repeat an outage alert. Native capability descriptions distinguish
enabling the schedule from submitting an immediate publication request. Durable worker
receipts distinguish acceptance from completion, and uncertain publication outcomes remain
held against duplicate submission.

The shared daily free allowance remains capped independently of category allocations.
Chat/control may use the shared allowance; research/editorial is capped at 3,000 neurons;
provider-reported usage reconciles reservations when available. No paid fallback is enabled.

Quota rejection happens before provider submission. Conversations defer to the UTC reset
and retain their next model step and completed tool results, so resuming does not repeat
completed work. Unknown provider outcomes remain failed rather than retried blindly.

Public competitor observations run once per UTC day independently of idea-generation
inference. A bounded 90-day text ledger records public video engagement snapshots and
computes observed growth between visits. Candidates compare against the same account's
similarly aged videos only when at least three peers exist. Missing counts/baselines
remain unknown. The daily editorial prompt receives a compact measured brief, and
Telegram research inspection can read the same ledger. These observations do not include
competitor reach, retention, shares, or automatic visual/audio inspection; video media
types alone do not verify a post is a Reel. Eligible reference accounts remain runtime
configuration, not a fixed discovery universe or a claim to observe all niche trends.

Topic-wide discovery uses Instagram's official hashtag top/recent media APIs across
accounts. Four configured topics seed a frontier; the research LLM may propose new,
validated topic searches for later runs. Query attempts are persisted and constrained
to four per day and 24 unique topics per rolling week, below Meta's 30-topic ceiling.
Only Reel permalinks enter the candidate set. Public engagement is a shortlist heuristic,
not a claim of verified reach or a causal explanation of virality.

The dedicated daily `cyberquiz-research` oneshot process keeps slow discovery and media
analysis outside publishing and Telegram. A small caption shortlist is selected for
niche relevance and diversity. At most one accessible public clip per day is inspected:
three timestamped frames through Cloudflare vision and up to 18 seconds of audio through
Cloudflare speech recognition. Notes explicitly distinguish observed visuals/transcript
from unknown voice tone, accent, music, retention and full-video pacing. Missing licensed
or download-disabled media stays metadata-only; access restrictions are not bypassed.
Downloads are streamed, size/host/duration/resolution bounded, decoded with one thread,
and removed with the temporary directory. Only text notes, URLs and public counts persist.
These observations enter the daily editorial evidence and Telegram research inspection;
independent primary-source factual validation still gates the produced Reel.

Public caption mentions also seed a creator frontier. Up to two discovered eligible
creators' public Reel histories are read per day, allowing older examples to enter the
shortlist instead of treating only today's posts as popular references. Accounts are
validated through the official API and the relevance selector; they are not a fixed
hardcoded watchlist. Missing media access stays missing. Vision prose is normalized in
a separate bounded free inference step when necessary; completed inference results are
reused rather than resubmitted. Original technical claims still require primary evidence.

Default chat context excludes detailed activity, preferences, explanations and old
outcomes. These remain available through explicit resource reads. Controls are typed
state changes that return data; there is no second string-action router or canned
status formatter. Provider failures use a typed exception rather than matching error
wording. A generated reply is not marked delivered until Telegram accepts it.

Quality review solves the opening question without seeing its answer key or reveal.
The selected option is compared against the verified answer. Exact answer leakage is
checked locally before inference. Cloudflare Mistral Small 3.1 handles this bounded solve using
its own documented neuron rates under the existing shared free allowance; it is not
a paid fallback. Reveals and caption explanations retain verified scene wording.
Rejected candidates are excluded from selection for 24 hours so a fallback cannot
repeat the same failed draft. Readiness retains rejection reasons; its health notice
is the single automatic refill-failure alert.

The compact context retains current in-progress jobs and the latest published Reel's
verified explanation. Full diagrams and options are available through queue inspection.
The pause capability describes both scheduled and in-progress publication; final Meta
submission rechecks pause state. Conversation, notifications and hook drafting use the
same free Mistral profile; source research retains its separate bounded profile.

Each new conversational turn requires a native capability call before its final reply.
The model chooses the capability; ordinary conversation can inspect read-only status.
The client rejects provider responses that omit the required call. Once a tool receipt
exists, the model can answer without calling it again. Workers AI's Mistral adapter sends
empty string content for assistant tool-call messages while preserving the durable
provider-neutral transcript, whose content may be null.

Micro-labs render their verified model as technical pictures: devices, connections,
packets, address allocations and protocol state. Configuration text is retained as
source metadata, not used as a text-card fallback. Unsupported visual types fail
before production. The solver receives the picture's model data without seed,
answer-key or repair fields. Unsubmitted queued clips with older visuals are rebuilt
from existing narration; submitted media requires reconciliation before replacement.
