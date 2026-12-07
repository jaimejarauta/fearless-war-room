# How Fearless War Room was built with AI coding assistants

One person, several AI coding assistants, and a loop of independent audits. Everything below comes from `git log` and `HANDOFF.md`.

## The loop
1. An assistant writes a feature and its tests.
2. A different assistant, with read-only access, audits the repo cold: it reads the code and the rules and reports bugs, rule breaks and weak claims. It does not see the first assistant's reasoning.
3. Each finding is checked against the code and the real data first. Some are rejected (HANDOFF lists the rejected ones for round 10).
4. For each real finding, a test that fails is written first, then the fix. The test must pass before the commit.
5. Repeat. The history has 14 audit rounds (`Round 4 ... Audit 12` in the commit titles), plus one review before the first commit.

Gemini (free tier) also scored three candidate ideas before any code was written; see `docs/IDEA.md`.

## What changed because of the audits
- **Wrong side.** Scout always read the blue side. Audit 9 caught it; Scout now uses our real side.
- **Missing jungle data.** Ingest kept player positions for 10 minutes, so Herald (first slain after 14:00) had no readings on real data. Audit 10 found it; now 40 minutes. The same audit moved "near the pit" from 30 s before the kill (mostly a jungler already fighting) to 60-90 s before.
- **Broken PyCharm run configuration.** "Serve War Room" failed with "No module named -m". Audit 12 found it; a test now reads the XML and checks the module and argument.
- **Overclaiming.** Audits 10 to 12 made the README, Devpost text and video narration weaker and more exact (for example "most picks", not "every pick"). A model-gain claim was cut when the tuned Elo baseline shrank it to within noise.
- **Bad input.** Illegal drafts and bad JSON now return HTTP 400; `last_n` below 1 is rejected.

## Where PyCharm was used
The project was developed and run in PyCharm (confirmed by the owner). Two shared run configurations, Tests and Serve War Room, are in `.idea/runConfigurations`, and `warroom.http` holds requests for the PyCharm HTTP Client, tested against the server.

## Junie
Planned, not done. `.junie/guidelines.md` holds the project rules (never commit the GRID data, run tests on synthetic data), but no Junie task has been run, so none is claimed here.

## What worked and what did not
- Assistants are good at wiring and tests, and weak at semantic data traps. Roles were wrong for some players until a real screenshot showed Team Liquid's jungler as "TOP". Look at real output before trusting a number.
- The tool's own result is honest: the draft model shows no measurable gain over Elo plus side, and the UI says so.
- No paid API. Gemini free tier, and coding assistants on existing subscriptions.
