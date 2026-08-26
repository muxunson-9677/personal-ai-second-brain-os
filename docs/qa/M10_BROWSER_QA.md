# M10 Browser QA Inventory

## User-visible claims to sign off

1. The console opens to the primary “今天想做什么？” prompt, not a fabricated dashboard.
2. Home actions call the real API for task, continue, capture, explicit learning, ask, and feedback.
3. All nine required primary destinations are reachable and show real loading/data/empty/error states.
4. Brain Health visibly reports the real backend status and issue details.
5. Desktop and mobile layouts have no horizontal clipping; the initial prompt and primary actions remain perceptible.
6. No visible fake counts, success rates, or autonomous execution claims appear.

## Functional and visual coverage

| Control/state | Functional check | Visual state/evidence |
| --- | --- | --- |
| Initial Home | title, heading, textarea, nine navigation buttons, six action controls | desktop Home screenshot at 1440×900 |
| Ask | type query, click ask, wait for local canonical response | settled answer visible |
| Start task | type request, click start, wait for Task/Context/Handoff JSON | `ready_for_handoff` visible, no execution claim |
| Capture | enter local fixture path, click capture, wait for staged candidate | API result visible |
| Learn | enter second fixture path, click learn, wait for explicit curation result | resolved curation visible |
| Continue error | enter missing project, click continue | honest request failure visible |
| Feedback | expand form and verify Project/Task-bound fields plus error mode | expanded feedback screenshot/state |
| Destinations | visit Inbox, Projects, Knowledge, Experience, Capabilities, Activity, Brain Health, Settings | no page reports `Unable to load` |
| Health | inspect clean status, then staged-backlog degraded status | Health screenshot with actual JSON |
| Mobile | open 390×844, inspect prompt/navigation/actions and overflow metrics | mobile Home screenshot |

## Exploratory/off-happy-path checks

- Continue a nonexistent Project and confirm the UI reports failure without a fake fallback.
- Leave one Knowledge candidate in Staging and confirm Health changes from `healthy` to `degraded` with `staging_backlog`.
- Review console errors and failed network responses; expected 404 is allowed only for the deliberate missing-Project check.

## Execution result

Status: **PASS** on 2026-08-26 against fresh local Brain data, real uvicorn API, real Vite server, and headless Chromium.

Reproduction: from `frontend`, run `npm run test:e2e`. The runner allocates dynamic ports, creates an isolated temporary Brain root, starts/stops real uvicorn and Vite processes, supplies mandatory fixtures, and retains screenshots/result JSON while deleting only its own temporary data directory.

- Desktop viewport: 1440×900; document width 1440; no horizontal overflow.
- Mobile viewport: 390×844; primary prompt is inside the initial viewport; no horizontal overflow.
- All nine navigation controls had non-zero rendered bounds and visible computed styles.
- Initial Brain Health was `healthy`. After Capture left one candidate for explicit curation, Health became `degraded` with the real `staging_backlog` issue.
- Start Task returned and visibly rendered `ready_for_handoff`; no Agent execution was claimed.
- Capture, explicit Learn, Ask, Feedback form, all destinations, and the missing-Project off-happy path were exercised through normal browser controls.
- Unexpected browser console errors: none.
- Unexpected failed responses: none.
- Expected allowlist: exactly one intentional 404 whose URL is `/api/projects/missing%20project`.
- The result JSON embeds `provenance.gitCommit` and `provenance.gitStatusDigest` so the final browser run is bound to the committed clean tree.

## Source-to-screen evidence

| Source action/state | API/backend state | Visible result |
| --- | --- | --- |
| Start Task | persisted Task + ContextPack + Manual Handoff export | `ready_for_handoff` response |
| Capture fixture | persisted Raw/Source + staged candidate | candidate IDs response; Health backlog |
| Learn fixture | explicit promoted curation | `resolved: true` response |
| Ask | canonical local search | settled answer panel |
| Missing Project | real API 404 | “The request could not be completed.” |
| Brain Health | derived service report | healthy before capture; degraded/backlog after capture |

## Artifacts

- Result: `E:\AgentData\Codex\visualizations\2026\08\26\01a03e1c-10f5-75d0-afd2-bbe3790822b0\browser-evidence-v1-final\browser-smoke.json`
- Desktop Home: `E:\AgentData\Codex\visualizations\2026\08\26\01a03e1c-10f5-75d0-afd2-bbe3790822b0\browser-evidence-v1-final\desktop-home.png`
- Desktop Health: `E:\AgentData\Codex\visualizations\2026\08\26\01a03e1c-10f5-75d0-afd2-bbe3790822b0\browser-evidence-v1-final\desktop-health.png`
- Mobile Home: `E:\AgentData\Codex\visualizations\2026\08\26\01a03e1c-10f5-75d0-afd2-bbe3790822b0\browser-evidence-v1-final\mobile-home.png`

Visual review of each screenshot confirmed the complete intended frame, legible hierarchy, no clipping, and no fake dashboard metrics. A multi-image preview compositing artifact did not reproduce in the individual files; rendered DOM geometry and single-image inspection both confirmed all navigation items.
