"""Animated title, run, run-configuration, sample-size and end cards. Each card is HTML with CSS animations; render() steps the animations frame by frame
(Web Animations currentTime) and saves a PNG per frame into build/anim/<name>, so the motion is exact and never jitters. build.py passes the times (seconds into
the card) at which the narration reaches each beat. Layout stays above y=980: the caption sits in the band below."""
import base64, json, re
from pathlib import Path

HERE = Path(__file__).parent; ROOT = HERE.parent.parent; FPS = 30
CSS = """*{box-sizing:border-box}body{margin:0;width:1920px;height:1080px;overflow:hidden;color:#e8ecf1;font-family:-apple-system,'SF Pro Display',Helvetica,Arial,sans-serif;
background:radial-gradient(1200px 700px at 50% 38%,#1b2432 0%,#0f1216 70%)}
.c>*{flex-shrink:0}.c{position:absolute;left:0;right:0;top:0;height:980px;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
@keyframes rise{from{opacity:0;transform:translateY(34px)}to{opacity:1;transform:none}}
@keyframes fade{from{opacity:0}to{opacity:1}}
@keyframes pop{0%{opacity:0;transform:scale(.8)}70%{opacity:1;transform:scale(1.04)}100%{opacity:1;transform:none}}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes ring{0%{opacity:0;transform:scale(1.5)}100%{opacity:1;transform:none}}
.a{animation:rise .8s cubic-bezier(.2,.7,.2,1) both;animation-delay:calc(var(--t)*1s)}
.f{animation:fade 1s ease both;animation-delay:calc(var(--t)*1s)}
.p{animation:pop .6s cubic-bezier(.2,.8,.3,1) both;animation-delay:calc(var(--t)*1s)}
.bar{width:300px;height:8px;border-radius:4px;background:linear-gradient(90deg,#4a90e2 50%,#e2574a 50%);transform-origin:left;animation:grow .9s cubic-bezier(.3,.7,.2,1) both;animation-delay:calc(var(--t)*1s)}
h1{font-size:132px;margin:0;letter-spacing:1px;font-weight:700}
.sm{color:#7d8b99;font-size:34px;letter-spacing:3px;text-transform:uppercase}
.chip{font-size:56px;padding:18px 44px;border-radius:60px;border:2px solid #34506f;background:#142132;color:#cfe3ff}
.mono{font-family:'SF Mono',Menlo,monospace}
"""
LOGO = """<svg width="{s}" height="{s}" viewBox="0 0 100 100"><defs><clipPath id="k"><rect width="100" height="100" rx="24"/></clipPath></defs><g clip-path="url(#k)"><rect width="100" height="100" fill="#171c22"/>
<path d="M0 0H50V100H0Z" fill="#4a90e2"/><path d="M50 0H100V100H50Z" fill="#e2574a"/></g><text x="50" y="69" font-size="58" font-weight="800" text-anchor="middle" fill="#fff" font-family="-apple-system,Helvetica,Arial,sans-serif">W</text></svg>"""
logo = lambda s=120: LOGO.format(s=s)
page = lambda body: f"<style>{CSS}</style><div class='c'>{body}</div>"


def intro(bt):
    return page(f"<div class='p' style='--t:{.2:.2f}'>{logo(150)}</div><h1 class='a' style='--t:{.5:.2f};--t:.5;margin-top:26px'>Fearless War Room</h1><div class='bar' style='--t:{1.1:.2f};--t:1.1;margin:34px 0 70px'></div>"
                f"<div style='display:flex;gap:40px'><div class='chip a' style='--t:{bt[0] + .8:.2f}'>What will they pick?</div><div class='chip a' style='--t:{bt[0] + 2.8:.2f}'>What do we save?</div></div>"
                f"<div class='sm f' style='--t:{1.6:.2f};margin-top:70px'>Cloud9 x JetBrains hackathon</div>")


def run(bt):
    cmds = [("1", "pip install -e '.[dev]'", "Install"), ("2", "warroom build", "Read the match data once"), ("3", "warroom serve", "Start the app")]
    tiles = "".join(f"<div class='a' style='--t:{bt + .6 + 1.5 * i:.2f};--t:{bt + .6 + 1.5 * i:.2f};display:flex;align-items:center;gap:36px;background:#171c22;border:1px solid #2a323c;border-radius:18px;padding:26px 44px;width:1240px;text-align:left'>"
                    f"<div style='font-size:64px;font-weight:700;color:#4a90e2;width:60px'>{n}</div><div><div class='mono' style='font-size:46px;color:#cfe3ff'>{c}</div><div style='font-size:32px;color:#7d8b99;margin-top:6px'>{w}</div></div></div>" for i, (n, c, w) in enumerate(cmds))
    return page(f"<div class='sm f' style='--t:{.1:.2f};margin-bottom:44px'>Run it</div><div style='display:flex;flex-direction:column;gap:26px'>{tiles}</div>"
                f"<div class='f' style='--t:{bt + 5:.2f};color:#7d8b99;font-size:32px;margin-top:40px'>Python 3.12 or newer. The match data stays outside the repo.</div>")


def rc(bt):
    """bt = (PyCharm sentence start, run-configurations sentence start), seconds into the card."""
    names = sorted(re.search(r'<configuration [^>]*name="([^"]+)"', f.read_text()).group(1) for f in (ROOT / ".idea" / "runConfigurations").glob("*.xml"))
    demo = [n for n in names if "Demo" in n][0]
    rows = "".join(f"<div class='a' style='--t:{bt[1] + .5 + .7 * i:.2f};--t:{bt[1] + .5 + .7 * i:.2f};display:flex;align-items:center;gap:26px;padding:22px 34px;font-size:50px;{'background:#1d3a5c;' if n == demo else ''}border-top:1px solid #2a323c'>"
                   f"<svg width='34' height='34' viewBox='0 0 34 34'><path d='M6 3L30 17L6 31Z' fill='#5fb760'/></svg><span>{n}</span>{'<span class=p style=\"--t:%.2f;margin-left:auto;font-size:30px;color:#9fd0ff;border:1px solid #4a90e2;border-radius:30px;padding:6px 20px\">no match data needed</span>' % (bt[1] + 3.2) if n == demo else ''}</div>" for i, n in enumerate(names))
    return page(f"<div class='sm f' style='--t:{.2:.2f};margin-bottom:12px'>Developed in</div><div class='a' style='--t:{.4:.2f};font-size:100px;font-weight:700;margin-bottom:46px'>PyCharm</div>"
                f"<div class='a' style='--t:{bt[1] - .3:.2f};--t:{bt[1] - .3:.2f};width:1100px;background:#171c22;border:1px solid #34404e;border-radius:18px;overflow:hidden;text-align:left;box-shadow:0 30px 80px #0008'>"
                f"<div style='padding:20px 34px;font-size:30px;color:#7d8b99;background:#1c232c;display:flex;justify-content:space-between'><span>Run configurations</span><span>shared in the repo</span></div>{rows}</div>")


def sample(bt):
    """The real Scout line with its n= badge; bt = seconds into the card at which the sentence reaches the rule and the badge."""
    st = json.loads((HERE / "build" / "cards" / "stat.json").read_text()); S = 2.35; w, h = st["w"] * S, st["h"] * S; nx, ny, nw, nh = [v * S for v in st["n"]]
    return page(f"<div class='sm f' style='--t:{.2:.2f};margin-bottom:34px'>.junie/guidelines.md</div>"
                f"<div class='a' style='--t:{.5:.2f};font-size:84px;line-height:1.2;font-weight:600;max-width:1500px'>Every stat shows how many games it is based on</div>"
                f"<div class='a' style='--t:{bt:.2f};--t:{bt:.2f};position:relative;margin-top:90px;padding:26px 40px;background:#171c22;border:1px solid #2a323c;border-radius:16px'>"
                f"<div style='position:relative;width:{w:.0f}px;height:{h:.0f}px'><img src='data:image/png;base64,{base64.b64encode((HERE / 'build' / 'cards' / 'stat.png').read_bytes()).decode()}' style='width:{w:.0f}px;height:{h:.0f}px'>"
                f"<div style='position:absolute;left:{nx - 14:.0f}px;top:{ny - 12:.0f}px;width:{nw + 28:.0f}px;height:{nh + 24:.0f}px;border:4px solid #d9a441;border-radius:12px;animation:ring .7s cubic-bezier(.2,.8,.3,1) both;animation-delay:{bt + 1:.2f}s'></div>"
                f"<div class='a' style='--t:{bt + 1.5:.2f};--t:{bt + 1.5:.2f};position:absolute;left:{nx + nw / 2 - 150:.0f}px;top:{ny + nh + 36:.0f}px;width:300px;color:#f2e6cc;font-size:36px'>40 games</div></div></div>")


def end(bt):
    return page(f"<div class='p' style='--t:{.2:.2f}'>{logo(170)}</div><h1 class='a' style='--t:{.5:.2f};--t:.5;margin-top:30px'>Fearless War Room</h1><div class='bar' style='--t:{1.0:.2f};--t:1;margin:36px 0 50px'></div>"
                f"<div class='a' style='--t:{bt:.2f};--t:{bt:.2f};font-size:62px;line-height:1.3;max-width:1400px;color:#cfe3ff;font-weight:500'>Know what they repeat.<br>Know which champions to save.</div>"
                f"<div class='f' style='--t:{bt + 1.6:.2f};--t:{bt + 1.6:.2f};margin-top:70px;color:#7d8b99;font-size:34px'>github.com/jaimejarauta/fearless-war-room</div>")


CARDS = {"intro": intro, "run": run, "rc": rc, "sample": sample, "end": end}


def render(pg, name, bt, dur):
    """PNG frames for the animated card `name` into build/anim/<name>, for dur seconds; build.py holds the last frame."""
    d = HERE / "build" / "anim" / name; d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.png"): f.unlink()
    pg.goto("about:blank"); pg.set_content(CARDS[name](bt)); pg.wait_for_timeout(400)
    for i in range(int(dur * FPS) + 1):
        pg.evaluate("t=>document.getAnimations().forEach(a=>{a.pause();a.currentTime=t})", i * 1000 / FPS); pg.screenshot(path=d / f"{i:04d}.png")
    return d
