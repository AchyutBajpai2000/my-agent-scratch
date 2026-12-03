# Agent cost tool — architecture and weekend build plan

Working name: **tokenguard** (rename freely).
Goal: a moonlighting-friendly, self-serve developer tool that cuts what developers and small teams spend on coding agents (Claude Code first; Codex and Cursor later).

---

## 0. Reality check: the market already exists

Free **usage trackers** are a solved problem. Don't build another one.

| Repo | Stars (Dec 2026) | What it does |
|---|---|---|
| getagentseal/codeburn | ~12,000 | Free local tracker of token usage and cost across 37 tools |
| xiufengsun/TokenTracker | ~2,300 | Local-first tracker, 31 tools |
| nateherkai/token-dashboard | ~790 | Turns Claude Code JSONL logs into cost analytics |
| raiyanyahya/recall | ~770 | Cross-session memory to cut re-explaining |
| blendbunjaku/optimaizr | ~260 | CLI that finds wasted tokens (Claude Code, Codex, …) |
| egorfedorov/claude-context-optimizer | ~140 | Plugin: wasted-context detection |
| Abinesh-L/claude-crusts | ~80 | Context-window analysis plus paste-able fixes |

**Takeaway:** these tools *report* where the money went. The gap is **acting on it**:
1. **Diagnose:** turn waste into a specific fix ("this cost you $41 this week; run this to stop it"), not a chart.
2. **Enforce:** budgets and guardrails that actually stop spend (per developer, per project, per session).
3. **Teams:** one manager view across developers, which every tracker above leaves out because they are local and single-user.

**Positioning line:** *"CodeBurn shows you where your tokens went. tokenguard stops them going there."*

**Who pays:** developers and teams on **API (per-token) billing**, plus companies with per-seat AI budgets (the Uber and Microsoft stories). Max/Pro subscription users don't pay per token, so for them the pitch becomes "stay under your limits". That's a weaker message, so lead with API-billed users.

---

## 1. Data source (verified on a real Claude Code log)

Claude Code writes one JSONL file per session to `~/.claude/projects/<project-slug>/<session-id>.jsonl`.
Each `type: "assistant"` line carries `message.model` and `message.usage`:

```json
{
  "input_tokens": 2,
  "cache_creation_input_tokens": 14578,
  "cache_read_input_tokens": 58531,
  "output_tokens": 191,
  "output_tokens_details": { "thinking_tokens": 111 },
  "cache_creation": { "ephemeral_1h_input_tokens": 14578, "ephemeral_5m_input_tokens": 0 },
  "server_tool_use": { "web_search_requests": 0, "web_fetch_requests": 0 },
  "speed": "standard"
}
```

Other useful fields: `timestamp`, `sessionId`, `cwd`, `gitBranch`, `isSidechain` (subagent work), `requestId`, `effort`, and tool-use/tool-result content.
Lines of other types (`user`, `system`, `attachment`, …) give turn structure and tool outputs.

Later adapters: Codex (`~/.codex/sessions/*.jsonl`), Cursor (dashboard CSV export first; local SQLite later).

### Pricing table (USD per 1M tokens, Anthropic first-party; re-check before shipping)

| Model | Input | Output | Cache read | Cache write 5m (1.25× input) | Cache write 1h (2× input) |
|---|---|---|---|---|---|
| claude-opus-5-5 | 4.00 | 20.00 | 0.20 | 5.00 | 8.00 |
| claude-sonnet-5-5 | 2.00 | 10.00 | 0.10 | 2.50 | 4.00 |
| claude-haiku-5-5 | 0.10 | 0.50 | 0.01* | 0.125 | 0.20 |
| claude-fable-5-2 | 8.00 | 40.00 | 0.20 | 10.00 | 16.00 |

\*Assumed 0.1× input; verify. Ship prices as a versioned `prices.json` that updates without a release, and fetch it from your own URL with a bundled fallback.
Fast mode (`usage.speed == "fast"`) is priced 2× on Opus 5.5.

---

## 2. Architecture

```
                 ┌──────────────── local, free, open source ────────────────┐
 ~/.claude/...   │  adapters/      parse → normalized Turn records           │
 ~/.codex/...  ─►│  pricing/       Turn → $ (prices.json)                    │
 cursor.csv      │  store/         SQLite (~/.tokenguard/db.sqlite)          │
                 │  detectors/     waste rules → Finding($, evidence, fix)   │
                 │  cli/           report · top · fix · watch                │
                 │  guard/         Claude Code hooks + statusline (budgets)  │
                 └───────────────┬───────────────────────────────────────────┘
                                 │ opt-in sync: aggregates only, never prompts/code
                 ┌───────────────▼──────────── paid, hosted ────────────────┐
                 │  API (FastAPI) + Postgres · team budgets · alerts         │
                 │  web dashboard · Slack/email digests · Stripe billing     │
                 └──────────────────────────────────────────────────────────┘
```

**Stack (fast to ship, easy to distribute):** Python 3.11+, `typer` CLI, SQLite, `rich` tables, distributed with `pipx`/`uvx`.
Hosted part, from week 4: FastAPI + Postgres on a cheap host (Fly.io or Railway), Stripe Checkout, plain HTML/HTMX dashboard.

**Privacy rule (this is a selling point):** nothing leaves the machine by default. Team sync sends only numbers (tokens, $, model, project hash, finding types), never prompt text, code or file paths. Say this on the landing page.

### Core data model

```
Turn(session_id, ts, project, branch, model, is_subagent, effort, speed,
     input, cache_read, cache_write_5m, cache_write_1h, output, thinking,
     tool_calls[], cost_usd)
Finding(kind, session_id, est_waste_usd, evidence, fix_text, fix_command?)
```

### Waste detectors (the product's core; each one has a $ estimate and a fix)

| # | Detector | Signal in the logs | Suggested fix |
|---|---|---|---|
| D1 | **Cache expiry re-writes** | Large `cache_creation` right after an idle gap longer than the TTL | Work in tighter bursts, or use `/compact` before breaks; show $ lost per break |
| D2 | **1-hour TTL writes that never paid off** | `ephemeral_1h` writes with fewer than about 3 reads before the next write | Explain the break-even; flag sessions where it didn't pay |
| D3 | **Context bloat** | Cache-read tokens per turn growing steadily; turns above roughly 150k context | `/compact` or start a fresh session at a threshold; show $ per extra 10k context |
| D4 | **Huge tool outputs** | Tool results above N tokens (whole-file reads, giant test logs, `ls -R`) | Suggest grep/head-style patterns; per-tool waste ranking |
| D5 | **Retry loops** | Same tool and same args repeated, or the same failing command more than 3 times | Flag the loop with its $; suggest a CLAUDE.md rule |
| D6 | **Expensive model for cheap work** | Opus/Fable turns with small output and no edits (lookups, short Q&A) | Route to Sonnet/Haiku or lower effort; estimate savings |
| D7 | **Thinking-heavy turns** | `thinking_tokens` much larger than visible output on routine turns | Lower effort for that project |
| D8 | **Subagent fan-out cost** | `isSidechain` turns as a share of session $ | Show subagent cost; suggest limits |
| D9 | **Bloated CLAUDE.md / MCP tool lists** | Large first-turn cache write repeated in every session | Trim memory files and unused MCP servers (list them) |
| D10 | **Fast mode left on** | `speed == "fast"` on non-urgent sessions | Note the 2× premium |

Start with **D1, D3, D4, D5, D6**. They're easy to detect and the savings are large.

### Guard: enforcement through Claude Code's own hooks (the paid differentiator)

Claude Code supports hooks (for example SessionStart, PreToolUse, Stop) and a custom status line, configured in `settings.json`. `tokenguard guard install` adds:
- **Status line:** live session $, today's $, and budget left.
- **SessionStart hook:** warns when the daily or project budget is nearly used.
- **PreToolUse hook:** blocks or warns on known-wasteful patterns (for example reading a 5 MB log file whole) and on spend over a hard cap.
- **Stop hook:** writes a one-line session receipt ("$3.12, of which $1.05 was waste: 2 cache re-writes, 1 retry loop").

Check the current hooks documentation before building: event names and payloads change between releases.

---

## 3. Weekend-by-weekend plan (about 8–10 hours a weekend, plus 2–3 weekday evenings)

### Phase 1: free CLI that people share (weekends 1–3)
| Weekend | Build | Done when |
|---|---|---|
| **1** | Claude Code adapter, pricing, SQLite, `tokenguard report` (spend by day/project/model, top 10 most expensive sessions) | Matches Claude Code's own `/cost` within ~5% on your own logs |
| **2** | Detectors D1, D3, D4, D5, D6; `tokenguard fix` prints findings sorted by $ with copy-paste fixes | Finds at least $X/week of waste in your own logs, with an explanation for each |
| **3** | Polish: `uvx tokenguard` one-liner, README with a GIF, `--share` card ("I wasted $47 last week on…"), publish to PyPI and GitHub | 10 developers outside your circle have run it |

**Launch (evening after weekend 3):** X thread with **your own real numbers**, Show HN, r/ClaudeAI. The cost topic got the most engagement in our X research (26k likes across 12 posts), so lead with dollars, not features.

### Phase 2: guard and first revenue (weekends 4–6)
| Weekend | Build | Done when |
|---|---|---|
| **4** | `guard install`: status line plus SessionStart/Stop hooks, local budgets | Works on macOS and Linux; uninstall cleanly restores settings |
| **5** | Pro license key (local check via Stripe plus a small license API): PreToolUse blocking, D7–D10, weekly email receipt | First paying user at **$9–15/month** |
| **6** | Codex adapter (second-largest audience); fix the top 5 GitHub issues | 25 paying users is the goal by end of month 2 |

### Phase 3: teams (weekends 7–10)
| Weekend | Build | Done when |
|---|---|---|
| **7** | Opt-in aggregate sync, team API, invite links | 1 team pilot (ask Phase 1 users who run small teams) |
| **8** | Manager dashboard: $ per developer/project/model, waste trends, team budgets | Pilot team uses it weekly |
| **9** | Slack/email alerts ("Dev X passed 80% of monthly budget"), policy push (team-wide guard rules) | First team paying **$15–25/seat/month** |
| **10** | Cursor CSV import, SOC2-lite privacy page, pricing page | ~$1k MRR target |

### Moonlighting rules for this project
- Everything async: GitHub issues and email only, no calls, no SLAs at first.
- Self-serve only: Stripe Checkout, no invoices, no custom contracts until there's real demand.
- Ship weekly, even if it's small. Post one build-in-public update on X every weekend.
- Check your employment contract (IP assignment, competing products) before publishing. Use your own laptop and accounts only.

---

## 4. Metrics to watch
- **Activation:** % of installs that run `fix` and see more than $1 of findings.
- **Proof:** median $ waste found per developer per week (this is your marketing number).
- **Conversion:** free to Pro (aim for 2–4%).
- **Retention:** weekly active `guard` installs.

## 5. Biggest risks
| Risk | Mitigation |
|---|---|
| Anthropic/Cursor ship built-in cost controls | Stay multi-tool and team-focused; built-in tools rarely work across vendors |
| CodeBurn adds waste fixes | Move faster on enforcement and teams; contribute adapters upstream if that helps distribution |
| Log formats change | Adapter tests on fixture logs; version-detect and fail loudly |
| Subscription users don't care about $ | Target API-billed developers and teams first; offer "limit headroom" framing for Max users |
