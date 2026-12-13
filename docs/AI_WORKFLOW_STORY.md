# How Fearless War Room was built with AI coding assistants

One person built War Room with several AI coding assistants. The main idea: one assistant writes the code, and a different one checks it.

Everything below comes from the commit history (`git log`).

## The loop

1. **Write.** An assistant writes a feature and its tests.
2. **Audit.** A different assistant reads the whole repo with read-only access and lists bugs, rule breaks and claims the code does not support. It does not see how the first assistant reasoned.
3. **Check.** Each finding is checked against the code and the real data first. Some are rejected. Rejected findings are not acted on.
4. **Test first.** For each real finding, we first write a test that fails, then the fix. The test must pass before the commit.
5. **Repeat.** The history has 14 audit rounds (`Round 4` to `Audit 12` in the commit titles), plus one review before the first commit.

Before any code, Gemini (free tier) also compared three candidate ideas.

## What the audits changed

- **Wrong side.** Scout always read the opponent's games as if we were on blue. Audit 9 caught it, and Scout now uses our real side.
- **Missing jungle data.** The data reader kept player positions for the first 10 minutes only. The first Herald is taken after minute 14, so it had no readings. Audit 10 found it, and the reader now keeps 40 minutes.
- **The wrong moment.** "Near the pit" was read 30 seconds before an objective, which mostly caught a jungler already fighting for it. The same audit moved it to 60 to 90 seconds before.
- **A broken PyCharm run configuration.** "Serve War Room" failed with "No module named -m". Audit 12 found it. A test now reads the configuration file and checks the module and its argument.
- **Claims too strong.** Audits 10 to 12 made the README, the Devpost text and the video narration more exact, for example "most picks" instead of "every pick". We dropped a claim that the model beats team strength once a fairly tuned baseline showed the gain was within noise.
- **Bad input.** Illegal drafts and broken requests now get a clear error instead of a crash.

## PyCharm

- We developed and ran the project in PyCharm.
- Three shared run configurations are committed in `.idea/runConfigurations`: **Tests** runs the test suite, **Serve War Room (Demo)** starts the app on made-up data (no match data needed), and **Serve War Room** starts it on real data. Anyone who opens the repo gets the same setup.
- `warroom.http` holds one request per server endpoint for the PyCharm HTTP Client. A test runs every request against the server, so the file stays correct.


## Junie

- `.junie/guidelines.md` gives Junie the project rules: never commit the GRID data, run tests on made-up data, no network calls when the app runs, and every number shown to a coach says how many games it rests on.
- No Junie task has been run, so none is claimed here. The file is there for contributors who use Junie.


## What worked and what did not

- **Assistants are good at wiring and tests.** They are weak at traps hidden in the data. Player roles were wrong for some teams until a real screenshot showed Team Liquid's jungler listed as "TOP". Lesson: look at real output before trusting a number.
- **The tool is honest about its own model.** The draft adds no clear gain over team strength, and the app says so.
- **No paid API.** Gemini on the free tier, and coding assistants on existing subscriptions.
