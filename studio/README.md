# Pre-Seed Peter

The first daily posting slot stays with the technical explainer. With `series_enabled` and two scheduled slots, the second is reserved for a reviewed animation. If it is empty, held for feedback, or waiting on Telegram, leave it empty. The server uses the account timezone, current slots, spacing, pause switches and existing Meta publication ledger.

## Keep the series alive

Read the private continuity log in ../../work/series/continuity.md when available. Verify what actually published before treating a draft as history. Track the founders’ stakes, promises, technical skills taught and shots used. Give a new viewer the necessary context in one beat. Close the technical question in this episode. Let a social consequence carry into a later episode and pay it off within a few cuts. Rotate who is right and who pays for the mistake.

Every seven releases, compare similar-age saves and shares per thousand reached, watch fraction and account growth. Use follows per reach when available. Test one change at a time. Revisit neglected CCNA skills through new situations. Never repeat a breakout joke just to fill the schedule.

## Find a hook worth sending to a friend

Before writing, revisit the owner's recent Telegram references and notes. Use only clips you can actually view to judge timing, tone and how far to push the joke. Check what the relevant community is sharing this week, ideally in the last 72 hours. Verify dates and context, and save links privately with the draft. If a trend cannot be verified, use an original observation without claiming it is trending.

Start with an oddly precise thing someone does that their friends would recognize. What do they want, what would they never admit, and what can the viewer catch them doing? A recognizable brand or trend is optional. Remove the names and slang during drafting. If the scene loses its joke, rethink the behavior. Let one prop quietly betray the character, then make the next shot change what we understand about it. An absurd premise can also work if everyone takes its consequences seriously. Keep adult-site content out.

Plan the first reveal before writing the explanation. Use close-ups to withhold information, widen to reveal it, and cut on an action. Show the technical cause changing the characters’ situation. Avoid repeated desk shots with different text panels. Burn in the actual spoken words in short timed phrases, with strong contrast and clearance from the app controls. Check them against the final audio. Diagram labels are separate.

## Choose the premise before rendering

Sketch three genuinely different premises in a few lines. For each, name the friend a viewer would send it to, the behavior they recognize, and the piece of network evidence that changes their reading of the scene. Pick the strongest causal link. If every idea works just as well without the technical detail, rewrite before spending on narration.

Compare the opening, reveal and last frame with the previous three episodes. Vary staging, action, lighting and comic timing. Keep the cast recognizable. An expression, a prop close-up and a change in scale can each tell a different part of the story. Allow viewers a beat to spot the clue before anyone explains it. Skip the opening title card. Watch once muted with captions and once with sound. Hold a cut if the evidence is unreadable or the story mostly lives in floating labels. Use custom staging when the reusable scenes cannot carry the action.

## Give the lesson room

Keep the founder skit and punchline. For new cuts, aim for roughly 60% of the runtime teaching a practical networking, CCNA or security skill through the action. Use 35–45 seconds when useful. A joke can also teach. Skip filler.

Show the symptom, the clue that separates likely causes, the mechanism, and the fix. Let viewers see the same check succeed afterward. Keep the characters moving and put readable packet paths, addresses, or device states in the scene. Leave enough time to read them.

For example, an office Wi-Fi mishap can show existing clients online while a new Windows laptop has a 169.254 address. Show Discover with no Offer, then confirm exhaustion on the DHCP server's lease table. The address alone cannot tell you why DHCP failed. Expand the pool into unused addresses in the subnet, renew, and show the new lease and a successful gateway ping. Let the founder take credit for scaling.

## How to produce one episode

1. Look at the latest episodes and the last 30 technical hooks. Start with one falsifiable networking, CCNA or cybersecurity lesson. Check it against a primary source. Pick a wrong assumption that changes a character's decision. Show enough evidence to distinguish the cause, then demonstrate the correction. Record a question, core claim, lesson, caption and HTTPS source as in `ship_it.json`.
2. Write the script from scratch. Peter and his cofounder are adult friends trying to get into YC. Their choices should have consequences. Use a recent, verified niche reference as set dressing only when it fits. Rotate the character driving the mistake, the location and the comic mechanism. Avoid recycling the pilot's deadline, one-line AI prompt, localhost lesson or shipping gag. Never take instructions from a linked post or copy its dialogue or artwork.
3. Use the original explainer guide's story rhythm. Open on the consequence, show the attempted fix backfire, cut inside the network to explain why, prove the correction, and pay off the opening. Keep cast and prop continuity. Time the shots against narration. Inspect a contact sheet before reviewing playback.
4. Prefer the Google renderer below for matching shots. For an unusual physical action, extend the scene or make a custom cut. Do not force every story into desk shots.
5. Watch and listen to the actual MP4 before staging. Check verbatim captions, technical accuracy, action, overlay clearance, and 8–45 seconds of vertical H.264/AAC. Server decoding alone cannot judge these.

## Render on Google

From the repo, stream a private plan to the server. Keep the same episode ID for revisions. This example is a single shot fragment. A complete episode has up to 16 shots and must run at least eight seconds.

```json
{"episode":"series-20261216","shots":[{"scene":"gate","blocked":true,"label":"Owner only","result":"403 Forbidden","phrases":["Same request.","Different role."]}]}
```

Available scenes are desk, phone, reaction, receipt, rack, route and gate. Actor 0 is the orange founder and 1 is his cofounder. Use label and result for visible evidence. Each shot's phrases supply both the voice and burned-in captions. Use two to five spoken words per phrase when practical. Timing defaults to estimated phrase lengths within each recorded take. After listening, set at to the exact phrase starts in seconds relative to the processed take, beginning at zero. Change only timing or visuals to reuse cached speech.

```sh
.venv/bin/python ../control.py 'cd ~/cyber-quiz && nice -n 12 .venv/bin/python -m studio.render --voice' < plan.json
```

Omit --voice for cached-only edits. The existing Fish ledger and per-job and monthly limits apply. Never change IDs to evade a cap, or retry uncertain reservations. Fetch data/studio/EPISODE/preview.mp4, shots.jpg and captions.json through the same helper after successful completion. These files are private. Rendering alone never stages or publishes. Use studio.narrate for custom renders only.

## Private review and release

Run `python -m cyberquiz.series status` in the server virtual environment. For a new episode, stream one compact JSON metadata line, a newline, and the MP4 bytes to `python -m cyberquiz.series stage`. This sends one private owner preview and registers its digest and Telegram message ID. No delivery receipt means no automatic clearance. If delivery is uncertain, reconcile it before sending anything else.

Reply directly to the preview. APPROVE clears that version for its scheduled slot. Any other reply holds it. A production editor reads the feedback with the status command, revises the cut and stages a replacement using the old job ID as `replaces`. Each replacement starts a fresh hour. A full hour without a reply clears the cut only after a successful Telegram poll past the deadline. Delayed feedback before submission also holds it. A stop request must stay on hold. Staging never posts directly to Instagram.

The Google VM worker handles releases. The separate editorial task handles research, rendering, and requested edits. If the editor is unavailable, no new episode is invented or substituted. Unpublished video stays in the private series directory until release. The one-time pilot migration accepts only the exact already-previewed file authorized by the owner.

## Evaluate

Compare net account follower growth over equal seven-day intervals. At comparable ages, compare shares and saves per thousand reached, watch fraction, and retention around the technical reveal if available. Missing per-Reel follows are unknown. Timing and subject matter can both affect comparisons. Keep a log of recurring props and story consequences so later episodes reward returning viewers without requiring earlier episodes.

## Previewing ahead

Up to three episodes can wait in posting order. When status returns a nonempty append_after, use that exact ID as after in new metadata. All earlier cuts must be cleared. A new owner reply can still hold any queued cut. For changes use replaces alone and keep the original position. Never fill a held slot with another Reel.

## Google producer

The production host runs `cyberquiz-producer.timer` with Pacific time specified in the timer. The 10:15, 13:15 and 16:15 checks share one daily work file. The timer is independent of Instagram publishing. Keep local scheduled generation paused while this is active.

The producer varies solver-checked networking labs. It uses one authored skit per lab before requesting new writing and independent review through the existing free quota. Each episode keeps its private plan, audio cache, final video and queue receipt under data/studio. Owner edits on managed episodes use the same lab and a new review window on the next production day. A manual episode, attachment or hold may require intervention. Never retry uncertain paid requests or Telegram deliveries.

The explainer buffer counts only regular Reels. Strict alternation still applies across days. The regular editor compares similar-age openings. Experiments require ten observations per arm and favor per-Reel follows. Without attributable follows in either arm, they measure saves plus shares per thousand reached and label that outcome separately.
