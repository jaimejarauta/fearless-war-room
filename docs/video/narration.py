"""Narration for the demo video: scene -> [(spoken sentence, caption)]. Voice Kokoro-82M af_heart, run locally."""
VOICE, SPEED = "af_heart", 1.0
PAUSE = 0.4   # seconds between sentences
LEAD, TAIL = 0.5, 0.8   # seconds before the first and after the last sentence of a scene
NARR = {
    "open": [
        ("Before a best-of-five, a League of Legends coach has to guess what the other team will pick and ban.",) * 2,
    ],
    "scout": [
        ("Today that means a spreadsheet. This is Fearless War Room, built for the Cloud9 and JetBrains hackathon, on official match data.",) * 2,
        ("Choose the opponent, and it shows what they repeat.",) * 2,
        ("Every line says how many games it rests on. Here, they picked Rakan in 9 of their last 40 games.",) * 2,
    ],
    "plan": [
        ("In this format, a champion played in one game cannot be used again in the series. That is called Fearless.",) * 2,
        ("So the plan says which of our champions to play early, and which to keep for the last games. Each line says why.",) * 2,
    ],
    "draft": [
        ("On the draft board, we click a ban or a pick, and set the role.",) * 2,
        ("Each pick moves the win chance, and every choice updates the advice.",) * 2,
        ("When a draft is complete, we lock it, and those champions are gone for the rest of the series.",) * 2,
    ],
    "brief": [
        ("A printable brief gives the players what the opponent repeats, and what we play early or hold.",) * 2,
    ],
    "model": [
        ("We also tested it honestly. The draft adds no clear gain over simple team strength, and the tool says so.",) * 2,
    ],
    "jetbrains": [
        ("We developed and ran the project in PyCharm.",) * 2,
        ("Two shared run configurations, Tests and Serve War Room, give everyone the same setup.",) * 2,
        ("Junie follows the project rules in dot junie slash guidelines.", "Junie follows the project rules in .junie/guidelines.md."),
    ],
    "end": [
        ("It runs on a laptop, offline, with no paid service. AI coding assistants helped build it.",) * 2,
        ("Fearless War Room. The code is public. Thank you, Cloud9 and JetBrains.",) * 2,
    ],
}
