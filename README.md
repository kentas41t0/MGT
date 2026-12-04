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

## Sources
`scripts/fetch_sources.py` pulls primary data into `briefs/.cache/digest-DATE.md`: Treasury yield curve, Fed releases, FDA press releases, SEC filings (Jackson, Ares), Octus headlines, and WSJ public RSS headlines. Hosts must be on the environment's network allowlist (environment `mgt-morning-brief`).

**WSJ:** the scheduled agent cannot log in with your school access (and shouldn't hold your credentials). Instead it uses (1) WSJ's public headline feeds and (2) WSJ newsletters already arriving in your Gmail, such as "The 10-Point". Subscribing your inbox to more of them (Markets A.M., CFO Journal, Pro Private Equity/Credit if available) improves the brief. For deep reading of a paywalled article, open it yourself and ask Claude to summarize it.

## Limits
Data comes from web search, so intraday prices and spreads may be approximate and are cited, not live. For precise levels, add a market-data API later.
Informational only; not investment advice.
