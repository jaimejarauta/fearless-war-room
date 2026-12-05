# OWNER_STEPS: what only you can do (deadline 2027-01-12 11:00 PST = 20:00 in Spain)

Project folder: `/Users/jaimejarauta/Desktop/Others/Kaggle/cloud9-jetbrains` (a symlink to `cloud9-jetbrains.nosync`). It has its own git repo; `origin` points at github.com/jaimejarauta/fearless-war-room (check it is public, step 5). Tests: 101 passing. Do these in order. Nothing below has been done for you.

## 1. Join the hackathon on Devpost
1. Open https://cloud9.devpost.com/ and click **Join hackathon**. Log in or click **Sign up** to create a free Devpost account, then accept the hackathon terms yourself.
2. Within 5 business days you get an email with your JetBrains trial codes (1 All Products Pack code and 1 AI Ultimate code).

## 2. GRID data: no registration and no key
The official data is a public GitHub repo, https://github.com/cloud9esports/stl-hackathon-2026-grid-starter (no API key, nothing to put in Keychain). It is already cloned for the build at `~/stl-data-grid` (LoL feeds and meta only, about 400 MB). If you ever need it again:
```bash
cd ~ && git clone --depth 1 --filter=blob:none --sparse https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git stl-hackathon-2026-grid-starter
git -C ~/stl-hackathon-2026-grid-starter sparse-checkout set lol meta
```
(If that is slow, the repo is ~1.4 GB; a plain `git clone` also works.) Never copy any of it into the project repo (licence; a test and `.gitignore` guard this).
Optional only: if you later want the raw GRID API (https://docs.grid.gg/public/documentation), it needs its own API key. If you get one, store it in Keychain, never in chat or files:
```bash
read -s "K?GRID API key: " && security add-generic-password -a "$USER" -s grid-api-key -w "$K" -U && unset K
```
and read it with `security find-generic-password -s grid-api-key -w`. The current tool does not need it.

## 3. JetBrains trial and the part the bonus prize depends on
1. Open https://www.jetbrains.com/pycharm/download/ , download PyCharm, and activate with the trial code from the email (or start the free trial). Student licences are not valid.
2. In PyCharm choose **File > Open** and select `/Users/jaimejarauta/Desktop/Others/Kaggle/cloud9-jetbrains.nosync`. Set the interpreter to `.venv` (Python 3.14) under **Settings > Project > Python Interpreter**.
3. Run the shared configurations **Tests** and **Serve War Room** from the run dropdown. Set a breakpoint in `warroom/ingest.py` and debug `warroom build --limit 5` once. Optionally try **Junie** (JetBrains AI tool window) on one small refactor, and JetBrains Air (https://www.jetbrains.com/air/).
4. Be honest: open `docs/AI_WORKFLOW_STORY.md` and `docs/DEVPOST_SUBMISSION.md`, find the `[OWNER: ...]` markers and replace them with exactly what you did (and delete what you did not). Judges rate the "Technological Implementation" criterion on JetBrains usage, so real PyCharm/Junie use matters. Commit the `.idea/` and `.junie/` folders (already included).

## 3b. Optional 15 s in the video: `warroom brief "Cloud9" "Team Liquid"` in the terminal shows the one-page output a coach would paste to the players.

## 4. Rebuild and smoke test (optional, ~2 min)
```bash
cd /Users/jaimejarauta/Desktop/Others/Kaggle/cloud9-jetbrains
source .venv/bin/activate && warroom build --data ~/stl-data-grid && warroom serve   # http://127.0.0.1:8780
```

## 5. Publish the repo
If the repo is not yet public on GitHub, push and make it public (MIT licence is already in the repo; check the About box shows "MIT license" afterwards). First check no data is tracked, then push to the existing `origin`; only run `gh repo create` if the GitHub repo does not exist:
```bash
cd /Users/jaimejarauta/Desktop/Others/Kaggle/cloud9-jetbrains
git ls-files | grep -Ei '\.(zst|jsonl|parquet|sqlite|duckdb|csv)$' ; echo "(must print nothing above)"
gh repo create fearless-war-room --public --source /Users/jaimejarauta/Desktop/Others/Kaggle/cloud9-jetbrains.nosync --push
```
Use a repo name you like in place of `fearless-war-room`. If `gh` is not logged in, run `gh auth login` first.

## 6. Record the demo video (under 3:00)
1. The demo video is built from the repo: follow the rebuild steps in `docs/VIDEO_SCRIPT.md` (about 1:30). Before uploading, settle two things against https://cloud9.devpost.com/rules: the cut has a CC BY music bed (credit it in the YouTube description, or drop it) and it shows sponsor suffixes in team names (Kia, Alienware); the lowest-risk cut drops the music and masks those suffixes.
2. Do not show raw GRID files on screen.
3. Go to https://studio.youtube.com , click **Create > Upload videos**, pick the file, set visibility to **Public**, and copy the link.

## 7. Submit on Devpost
1. Open https://cloud9.devpost.com/ , click **Start submission** (or **My projects > Enter a submission**).
2. Choose category **Category 2 (LoL): Macro Scouting & Draft Management System**.
3. Paste the text from `docs/DEVPOST_SUBMISSION.md` (description, methodology, JetBrains tools), the GitHub repo URL, and the YouTube URL.
4. Bonus prize field: paste the GitHub URL of `docs/AI_WORKFLOW_STORY.md` (e.g. `https://github.com/<you>/fearless-war-room/blob/main/docs/AI_WORKFLOW_STORY.md`). Optionally also post a short LinkedIn/X thread and link it.
5. Add the screenshots from `docs/img/` as project images, click **Save**, check the preview, then **Submit** before 2027-01-12 20:00 Spain time (11:00 PST). Draft saves are allowed until then.
6. Reminder in Apple Reminders list "Competitions" fires one week before; aim to submit by 2027-01-09 to leave margin.
