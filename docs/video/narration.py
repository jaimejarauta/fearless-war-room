"""Narration for the demo video: scene -> [(spoken sentence, caption)]. Voice Kokoro-82M af_heart, run locally.
Spoken text may carry misaki inline phonemes, [word](/phonemes/), for the TTS only; the caption is the same text with the markup removed."""
import re
VOICE, SPEED = "af_heart", 0.96
PAUSE = 0.5   # seconds between sentences
LEAD, TAIL = 0.7, 1.0   # seconds before the first and after the last sentence of a scene (the scene-change pause)

def P(spoken, caption=None):
    return spoken, caption or re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", spoken)

C9, JB = "[Cloud9](/klˈWd nˈIn/)", "[JetBrains](/ʤˈɛtbɹˌAnz/)"
FW = "[Fearless](/fˈɪɹləs/)"
NARR = {
    "open": [
        P("Before a best-of-five, a coach has to guess what the other team will pick and ban."),
        P("Today that often means a spreadsheet."),
    ],
    "scout": [
        P(f"This is {FW} War Room. We built it for the {C9} and {JB} hackathon, on official match data."),
        P("Here we can see the Scout page. We choose the opponent, and it lists what they repeat."),
        P("Each line says how many games it rests on. Here, they picked [Rakan](/ɹɑkˈɑn/) in 9 of their last 40 games."),
        P("Now let's look at the early game. They took the first Herald in 29 of 39 games, so Scout says to set up vision before it."),
    ],
    "plan": [
        P("Now let's plan the whole series."),
        P(f"In this format, a champion played once is gone for the rest of the series. That is called {FW}."),
        P("So the plan says which of our champions to play early, and which to save for the last games. Click a row, and it says why."),
    ],
    "draft": [
        P("Next, the draft board. We click each ban and pick as the draft happens."),
        P("The board suggests our next move, and most picks move the win chance."),
        P("When the draft is done, we lock it. Those champions are gone for the rest of the series."),
    ],
    "brief": [
        P("For the players, a printable brief puts the same findings on one page."),
    ],
    "run": [
        P("Now let's see how to run it. Install it, read the match data once, and start the app."),
    ],
    "jetbrains": [
        P("We developed and ran the project in [PyCharm](/pˈIʧɑɹm/)."),
        P("Three shared run configurations: Tests, Serve War Room, and a demo mode that needs no match data."),
        P("The repository also ships [Junie](/ʤˈuni/) guidelines. One rule: every stat shows how many games it is based on."),
    ],
    "end": [
        P(f"{FW} War Room. Know what the other team repeats, and which champions to save for the last games."),
    ],
}

# Recut (VIDEO_RECUT_PLAN.md): one decision, save a jungler for game 5. Numbers are re-checked against the page in recut.py.
NAAF, WUK = "[Naafiri](/nɑfˈiɹi/)", "[Wukong](/wˈukɔŋ/)"
NARR_V2 = {
    "open": [
        P(f"In a {FW} series, every champion played is gone for good."),
        P("Can you see game 5 coming before game 1?"),
    ],
    "table": [
        P("We list five jungle champions, and what the other team did with each: its picks and bans, out of its games."),
    ],
    "sim": [
        P("We play the series out again and again, with the other team drafting from its own habits."),
        P("In about 7 in 10, none of our five jungle champions is open at game 5."),
        P("The other team may have picked or banned them, or we may have used them ourselves."),
    ],
    "save": [
        P(f"Now one decision. If we play {NAAF} in game 1, what is left?"),
        P(f"{WUK} is the one most likely to survive."),
        P("The table shows, for each champion, how often it is still open at our game 5 pick."),
        P("Play any of the five in game 1, and none is open in game 5 in about 7 series in 10. Play someone outside the five, and that drops to 38%."),
        P("The honest result is that using any of the five early costs about the same. The picture is the contrast with playing outside them."),
        P("Change the pick, and the answer changes."),
        P("Every number shows what it assumes."),
    ],
    "replay": [
        P("You can also replay a real series on the Draft board."),
        P("It opens at a later game, with the earlier picks locked, and uses only games played before it."),
    ],
    "end": [
        P("We do not claim this beats picking the best champion first; the gap is small."),
        P("It gives a coach one decision, with the evidence behind it."),
    ],
}
