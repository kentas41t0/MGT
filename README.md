# MGT Morning Brief

A Claude Code agent that produces a daily brief covering:
- Macro headlines
- DCM, LevFin, Fixed Income (recruiting)
- Healthcare (club group)
- News on firms in your network (RBC, Ares, SMBC, insurance fixed income issuers) to use as conversation openers

## Files
- `brief-config.yaml`: what to cover, who to watch, delivery. **Edit this.**
- `.claude/agents/morning-brief.md`: the agent's instructions
- `.claude/commands/brief.md`: `/brief` runs it on demand
- `briefs/`: saved output, one file per day

## Setup
1. Set `email_to` and add specific insurance issuers in `brief-config.yaml`.
2. Run `/brief` to test.
3. Schedule it: ask Claude to "schedule /brief weekdays at 7am" (creates a scheduled task that runs in a fresh cloud session). The Gmail connector must be available to that session.

## Limits
Data comes from web search, so intraday prices and spreads may be approximate and are cited, not live. For precise levels, add a market-data API later.
Informational only; not investment advice.
