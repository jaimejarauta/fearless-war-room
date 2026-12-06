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
    ],
    "scout": [
        P(f"Today that means a spreadsheet. This is {FW} War Room, built for the {C9} and {JB} hackathon, on official match data."),
        P("Choose the opponent, and it shows what they repeat, with the number of games behind each finding."),
        P("Here, they picked [Rakan](/ɹɑkˈɑn/) in 9 of their last 40 games."),
        P("It also reads the early game. They took the first Herald in 29 of 39 games, so Scout says to set up vision before it."),
    ],
    "plan": [
        P(f"In this format, a champion played in one game cannot be used again in the series. That is called {FW}."),
        P("So the plan says which of our champions to play early, and which to keep for the last games. Each line says why."),
    ],
    "draft": [
        P("On the draft board, we click a ban or a pick."),
        P("We set the role, and most picks move the win chance and update the advice."),
        P("When a draft is complete, we lock it, and those champions are gone for the rest of the series."),
    ],
    "brief": [
        P("A printable brief gives the players what the opponent repeats, and what we play early or hold."),
    ],
    "model": [
        P("We also tested it honestly. The draft adds no clear gain over simple team strength, and the tool says so."),
    ],
    "jetbrains": [
        P("We developed and ran the project in [PyCharm](/pˈIʧɑɹm/)."),
        P("Two shared run configurations, Tests and Serve War Room, give everyone the same setup."),
        P("[Junie](/ʤˈuni/) follows the project rules in dot junie slash guidelines.", "Junie follows the project rules in .junie/guidelines.md."),
    ],
    "end": [
        P("It runs on a laptop, offline, with no paid service. AI coding assistants helped build it."),
        P(f"{FW} War Room, and the code is public. Thank you, {C9} and {JB}."),
    ],
}
