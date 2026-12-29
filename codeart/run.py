"""Code-drawn Shorts: the free BlobbyWorld engine behind the ~1K-view winners (lighthouse, port and
starboard, wombat). Owner 2026-12-17: "We were generating videos in the past using some other free
option... use that style." No picture API, no cost: cairo drawing, Twemoji icons, Captain Gus, Kokoro voice.

render(spec, work) turns a queue script (3 narration lines + a "draw" block) into the engine's script,
renders it on the GitHub runner, and blocks the upload unless every check passes:
  - the engine's own layout check (nothing overlaps, nothing off frame or under the Shorts buttons),
  - sync.json: every picture appears when the narration says it,
  - qc.json: no black frames, loudness in range, under 60 s,
  - steady 30 fps, even frame timing, no duplicated frames, sound as long as the picture.

"draw" block (written once per script, by hand or by refill's Gemini text step):
  {"theme": "forest",                       # sky ocean desert forest night lab city snow reef
   "hook":   {"emoji": "🪲", "question": "A BEETLE THAT EXPLODES?"},
   "middle": {"painter": "g_chain", "steps": [{"emoji": "🐸", "label": "FROG GRABS"}, ...]},
   "payoff": {"emoji": "💥", "answer": "TWO TANKS MIX AND BOIL"}}
Middle painters: g_chain, g_labels, g_compare, g_stat, g_myth, g_timeline, g_scale (see codeart/topics/generic.py).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CREDIT = "Emoji graphics: Fluent Emoji by Microsoft (MIT) and Twemoji (CC BY 4.0)."
# Channel promo (video rule: every video has one) as a short sign-off at the END, not a 4-second break right after
# the hook: viewers decide in the first 1-3 seconds whether to swipe, so the story must keep moving (owner
# 2026-12-27: the Shorts felt like the same shots over and over and "won't even pass for a basic video").
OPENER = {"painter": "opener", "nocap": True, "min_dur": 2.4, "lead": 0.2,
          "lines": ["Gus Asks Why.", "A new why every day."]}
MAX_MIDDLE = 4            # middle scenes per Short: one per sentence, so the picture changes every few seconds
FPS = 30


def ensure_deps() -> None:
    """The daily workflow installs only ffmpeg and Kokoro; add cairo, Twemoji rendering and the Inter font."""
    try:
        import cairo  # noqa: F401
        import cairosvg  # noqa: F401
    except ImportError:
        if shutil.which("apt-get") and shutil.which("sudo"):
            subprocess.run("sudo apt-get update -qq && sudo apt-get install -y -qq libcairo2-dev pkg-config "
                           "fontconfig >/dev/null", shell=True, check=True)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pycairo", "cairosvg", "pillow",
                        "edge-tts", "kokoro-onnx", "numpy"], check=True)
    fonts = Path.home() / ".fonts"
    if not (fonts / "Inter-Black.otf").exists():
        fonts.mkdir(parents=True, exist_ok=True)
        for f in (HERE / "fonts").glob("*.otf"):
            shutil.copy(f, fonts / f.name)
        subprocess.run(["fc-cache", "-f"], check=False)


def sentences(line: str) -> list[str]:
    """One narration line -> caption sentences (a '...' pause stays inside its sentence)."""
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", line.strip())
    return [p for p in parts if p]


def beats_of(line: str, split_long: bool = False) -> list[str]:
    """Split a narration line into its spoken beats: sentences and "..." pauses (and, with split_long, a long
    sentence at its colon or ", and"). A beat with nothing to show ("Boom!", "wait for it...") rides with the
    next beat (or the one before it at the end), so no scene is ever an empty stage."""
    sys.path.insert(0, str(HERE))
    import autoplan
    parts = [x for x in re.split(r"(?<=\.\.\.)\s+|(?<=\u2026)\s+|(?<=[.!?])\s+(?=[A-Z\"'])", line.strip()) if x.strip()]
    if split_long:
        cut = []
        for x in parts:
            if len(x.split()) > 12:
                cut += [y for y in re.split(r"(?<=:)\s+|(?<=,)\s+(?=(?:and|so|because|just)\s)", x) if y.strip()]
            else:
                cut.append(x)
        parts = cut
    out: list[str] = []
    carry = ""
    for x in parts:
        empty = re.fullmatch(r"\s*(and |so |but )?(wait( for it)?|then|and|boom|pop|bam|whoa)[,.!\u2026 ]*", x,
                             flags=re.I) or not autoplan._has_content(x)
        if empty:
            if out and not re.match(r"\s*(boom|pop|bam|whoa)\b", x, flags=re.I):
                out[-1] = out[-1] + " " + x
            else:
                carry = (carry + " " + x).strip()
            continue
        out.append((carry + " " + x).strip() if carry else x)
        carry = ""
    if carry:
        out = out[:-1] + [out[-1] + " " + carry] if out else [carry]
    return out


def beat_scene(text: str, prev: str, used_e: set, n_beats: int) -> dict:
    """One beat drawn for what it says: a number gets a stat card, a "this... then that..." beat a chain, an
    exclamation a gag, anything else a labelled picture; never the same painter twice in a row."""
    import autoplan
    fill = next((e for e in autoplan.FILL_STEPS + ["🔍", "🧪", "🎯", "📌"] if e not in used_e), "👀")
    emoji = autoplan.icon(text, fill)
    if emoji in used_e:
        emoji = fill
    used_e.add(emoji)
    num = re.search(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(?![\w.])", text)
    beats = autoplan._beats(text)
    if num and prev != "g_stat":
        val = float(num.group(1).replace(",", ""))
        return {"painter": "g_stat", "emoji": emoji, "value": int(val) if val.is_integer() else val,
                "label": autoplan._phrase(text, 18)}
    if len(beats) >= 2 and prev != "g_chain" and n_beats <= 2:
        steps, ue = [], set()
        for j, b in enumerate(beats[:3]):
            e = autoplan.icon(b, autoplan.FILL_STEPS[j])
            if e in ue:
                e = next(f for f in autoplan.FILL_STEPS if f not in ue)
            ue.add(e)
            steps.append({"emoji": e, "label": autoplan._phrase(b, 22)})
        return {"painter": "g_chain", "steps": steps}
    if text.rstrip().endswith("!") and prev != "g_gag":
        return {"painter": "g_gag", "emoji": emoji, "stamp": autoplan._phrase(text, 18)}
    if prev != "g_labels":
        return {"painter": "g_labels", "emoji": emoji, "labels": [autoplan._phrase(text, 22)]}
    return {"painter": "g_gag", "emoji": emoji, "stamp": autoplan._phrase(text, 18)}


def beat_scenes(groups: list[list[str]], prev: str, used_e: set) -> list[dict]:
    out = []
    for g in groups:
        sc = beat_scene(" ".join(g), prev, used_e, len(groups))
        sc["lines"] = g
        out.append(sc)
        prev = sc["painter"]
    return out


def middle_scenes(line: str, d: dict) -> list[dict]:
    """The middle narration as one scene per beat (the picture changes every few seconds), each drawn for what
    that beat says. Every on-screen word is lifted from its own beat (sync rule 23). A one-beat middle keeps its
    written draw plan."""
    sys.path.insert(0, str(HERE))
    sents = beats_of(line)
    if len(sents) <= 1:
        mid = dict(d["middle"])
        return [dict(painter=mid.pop("painter"), lines=sentences(line), **mid)]
    groups = [[x] for x in sents[:MAX_MIDDLE - 1]] + ([sents[MAX_MIDDLE - 1:]] if len(sents) >= MAX_MIDDLE else [])
    used = {(d.get("hook") or {}).get("emoji", "")}
    return beat_scenes(groups, "g_hook", used)


def payoff_scenes(line: str, d: dict, prev: str, used_e: set) -> list[dict]:
    """The answer line: the explanation beats get their own pictures, and the answer card comes on the beat that
    says the answer (Dec 27 render: the card waited 10 s behind an empty stage while the answer was explained)."""
    import sync
    pay = dict(d["payoff"])
    sents = beats_of(line, split_long=True)
    ans = pay.get("answer", "")
    j = len(sents) - 1                     # the answer card goes on the LAST beat that says the answer
    for k in range(len(sents) - 1, -1, -1):
        if ans and sync.spoken_at(ans, [(t, 0.0) for t in sync.tokens(sents[k])]):
            j = k
            break
    if len(sents) <= 1:
        return [dict(painter="g_payoff", lines=sentences(line), **pay)]
    before = [[x] for x in sents[:j]][:MAX_MIDDLE]
    if len(sents[:j]) > MAX_MIDDLE:
        before[-1] = sents[MAX_MIDDLE - 1:j]
    after = sents[j + 1:]
    out = beat_scenes(before, prev, used_e) if before else []
    if after and sum(len(x.split()) for x in after) <= 10:   # a short "Now you know ..." stays on the card
        return out + [dict(painter="g_payoff", lines=sents[j:], **pay)]
    out.append(dict(painter="g_payoff", lines=[sents[j]], **pay))
    return out + beat_scenes([[x] for x in after], "g_payoff", used_e)


def stage_scenes(spec: dict) -> list[dict]:
    """A script with a "stage" block is acted out on one drawn stage (topics/stage.py g_stage): drawn props and
    characters enter, move, freeze, get tagged, beat by beat, each beat landing on its spoken word, and the stage
    keeps building across the hook, middle and answer instead of cutting to a new icon card.
      "stage": {"theme": "snow", "hook": {"beats": [...]}, "middle": {...}, "payoff": {...}}
    A part may give "lines" to split its narration line into several scenes: [{"upto": "word", "beats": []}]."""
    st = spec["stage"]
    out = []
    ls = spec["lines"]                     # 3-5 lines: first is the hook, last the payoff, the rest the middle (the how)
    mids = ["middle", "middle2", "middle3"][:len(ls) - 2]
    if len(ls) > 3 and not all(st.get(k) for k in mids):          # one middle part for all middle lines
        keys, parts = ["hook", "middle", "payoff"], [ls[0], " ".join(ls[1:-1]), ls[-1]]
    else:                                                          # a part per line: notes clear between lines
        keys, parts = ["hook"] + mids + ["payoff"], ls
    for key, line in zip(keys, parts):
        part = st.get(key) or {}
        sc = {"painter": "g_stage", "lines": sentences(line), "beats": part.get("beats", []), "cap_y": 0.15}
        for k in ("focus", "gus_mood", "gus_arm"):
            if part.get(k) is not None:
                sc[k] = part[k]
        if part.get("hold"):               # owner 2026-12-29: a short breather held on the big moment, no talk
            sc["tail"] = 0.22 + min(0.6, float(part["hold"]))
        for k in ("water_y", "branch", "movie", "movie_zoom", "movie_y", "movie_cy", "gus_at", "gus_walk_in",
                  "acting"):  # same every scene
            if st.get(k) is not None:
                sc[k] = st[k]
        out.append(sc)
    if st.get("movie") and st.get("closing", True):   # the film ends on the same stage: everyone waves
        kids = [b["id"] for part in ("hook", "middle", "payoff") for b in (st.get(part) or {}).get("beats", [])
                if b.get("do") == "enter" and b.get("emoji") == "draw:kid"]
        beats = [{"do": "note", "text": "GUS ASKS WHY", "x": 540, "y": st.get("closing_y", 1330), "style": "pop", "say": "Gus"}]
        beats += [{"do": "act", "id": k, "pose": "wave", "dur": 1.2, "say": "asks"} for k in kids[-1:]]
        out.append({"painter": "g_stage", "lines": ["Gus Asks Why."], "beats": beats, "cap_y": 0.15,
                    "movie": True, "closing": True, "min_dur": 1.2,
                    **{k: st[k] for k in ("water_y", "branch", "movie_zoom", "movie_y", "gus_at") if st.get(k) is not None},
                    "gus_walk_in": False})
    elif not st.get("movie") and st.get("end_card"):
        out.append(dict(OPENER))           # no channel card by default: end on the answer, loop to frame 0 (rule 6)
    else:
        out[-1]["tail"] = 0.9              # let the last beat's sound finish before the loop (run.ending)
    return out


def icon_only(script: dict) -> bool:
    """True when a built Short is only icon cards (no drawn stage): the plain look the owner rejected Dec 27."""
    return not any(sc.get("painter") == "g_stage" for sc in script.get("scenes", []))


def build_script(spec: dict) -> dict:
    d = spec.get("draw")
    if not d:
        raise SystemExit("NO DRAW PLAN: this script has no 'draw' block for the code-drawn scenes")
    lines = spec["lines"]
    if len(lines) != 3 and not (spec.get("stage") and 3 <= len(lines) <= 5):
        raise SystemExit(f"code-drawn Shorts need 3 narration lines (3-5 on a drawn stage), got {len(lines)}")
    if spec.get("stage"):                    # a drawn, acted-out story: one stage that keeps building
        scenes = stage_scenes(spec)
        desc = spec.get("description", spec["title"])
        if CREDIT not in desc:
            desc = desc.rstrip() + "\n\nAnimated with code. Narration is an AI voice. " + CREDIT
        return {"id": spec.get("id", "short"), "module": "generic", "title": spec["title"], "description": desc,
                "tags": spec.get("tags", []), "sources": spec.get("sources", []), "place": None,
                "theme": spec["stage"].get("theme", d.get("theme", "sky")), "scenes": scenes,
                **({"style": spec["style"]} if spec.get("style") else {}),
                **({"acting": True} if spec["stage"].get("acting") else {}),
                # last 0.5 s dissolves into frame 0; a chapter of a long video (spec "chapter") ends on its own
                # last frame instead, so the long video never shows a chapter's opening shot twice
                **({"loop": True} if not spec["stage"].get("end_card") and not spec.get("chapter") else {}),
                **({"narrator": spec["narrator"]} if spec.get("narrator") else {})}
    scenes = [dict(painter="g_hook", lines=sentences(lines[0]), **d["hook"])]
    scenes += middle_scenes(lines[1], d)
    used = {sc.get("emoji") for sc in scenes} | {st.get("emoji") for sc in scenes for st in sc.get("steps", [])}
    scenes += payoff_scenes(lines[2], d, scenes[-1]["painter"], used)
    scenes.append(dict(OPENER))
    import sync
    for sc in scenes:                      # captions light up the words the picture shows (kinetic captions)
        keys = {k for txt in sync.visual_texts(sc) for k in sync.keys(txt)}
        if keys and not sc.get("hi"):
            sc["hi"] = sorted({w.strip(".,!?;:'\"").lower() for line in sc["lines"] for w in line.split()
                               if any(sync.same_word(k, w.strip(".,!?;:'\"").lower()) for k in keys)})
    desc = spec.get("description", spec["title"])
    if CREDIT not in desc:
        desc = desc.rstrip() + "\n\nAnimated with code. Narration is an AI voice. " + CREDIT
    return {"id": spec.get("id", "short"), "module": "generic", "title": spec["title"], "description": desc,
            "tags": spec.get("tags", []), "sources": spec.get("sources", []), "place": None,
            "theme": d.get("theme", "sky"), "scenes": scenes,
            **({"narrator": spec["narrator"]} if spec.get("narrator") else {})}   # voice test (topics/experiments.py)


def _probe(path: Path, stream: str, entries: str) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-count_frames", "-show_entries",
                        entries, "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def no_swoosh_precheck() -> None:
    """Before any render: the mixer must drop every swoosh sound (owner 2026-12-24). Fails closed."""
    sys.path.insert(0, str(HERE))
    import numpy as np
    import make_short as ms
    rng = np.random.default_rng(0)
    for name in sorted(ms.SWOOSH) + ["SWOOSH", "big_whoosh"]:
        if not ms.is_swoosh(name) or ms.sfx(name, rng).size:
            raise SystemExit(f"SWOOSH CHECK FAILED: the mixer still makes a sound for {name!r} - not rendering")
    if ms.strip_swoosh([(0.1, "whoosh"), (0.2, "pop"), (0.3, "paint")]) != [(0.2, "pop")]:
        raise SystemExit("SWOOSH CHECK FAILED: swoosh cues are not stripped before mixing - not rendering")
    print("swoosh check: ok (no swoosh sounds can be mixed in)")


PACE_MIN, PACE_MAX_GAP, PACE_MAX_HOLD = 1.2, 4.0, 7.0


def pacing(scenes: list[dict], durs: list[float]) -> tuple[list[str], list[str]]:
    """Not too fast, not too slow (owner 2026-12-28). Returns (problems, warnings).
    - no scene shorter than PACE_MIN s (no frantic cuts);
    - a drawn stage scene must change (a beat lands) at least every PACE_MAX_GAP s on average;
    - a single-picture icon scene longer than PACE_MAX_HOLD s is a warning (it still posts, so a day's Short
      is never lost to it; give that script a "stage" block)."""
    probs, warns = [], []
    for i, (sc, d) in enumerate(zip(scenes, durs)):
        name = f"scene {i + 1} ({sc.get('painter')})"
        if sc.get("painter") == "opener":
            continue
        if d < PACE_MIN:
            probs.append(f"{name} lasts {d:.1f} s: too fast to follow")
        if sc.get("painter") == "g_stage":
            n = len(sc.get("beats", []))
            if d / (n + 1) > PACE_MAX_GAP:
                probs.append(f"{name}: {n} beats in {d:.1f} s, the picture sits still too long")
        elif d > PACE_MAX_HOLD:
            warns.append(f"{name} holds one picture for {d:.1f} s")
    return probs, warns


def ending(out: Path) -> list[str]:
    """The Short must not stop mid-word (owner 2026-12-28: "they cut out abruptly"): the last 0.3 s of sound is
    quiet (the voice has finished), and the picture is not black."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-sseof", "-0.3", "-i", str(out), "-af", "volumedetect", "-f", "null",
                        "-"], capture_output=True, text=True)
    m = re.search(r"mean_volume: (-?[\d.]+) dB", r.stderr)
    if m is None:
        return ["ending: could not read the last 0.3 s of sound"]
    if float(m.group(1)) > -35:
        return [f"ending: the sound is still going in the last 0.3 s ({m.group(1)} dB): it cuts off mid-word"]
    return []


CHAPTER_MAX_S = 90.0      # a chapter of a long video (spec "chapter": true) may run past a Short's 60 s


def check(out: Path, work: Path, chapter: bool = False) -> None:
    problems = []
    used = json.loads((work / "sfx.json").read_text()) if (work / "sfx.json").exists() else None
    if used is None:
        problems.append("sfx.json missing: can't prove no swoosh sound was mixed in")
    elif any(any(w in str(n).lower() for w in ("whoosh", "swoosh", "swish", "woosh", "paint")) for n in used):
        problems.append(f"swoosh sound mixed in: {used}")
    sync = json.loads((work / "sync.json").read_text())
    if sync.get("passed") is not True:
        problems.append("pictures out of sync with the narration: " + "; ".join(map(str, sync.get("problems", [])[:3])))
    qc = json.loads((work / "qc.json").read_text())
    if qc.get("black_segments", 1) != 0:
        problems.append("black frames")
    if chapter:
        if float(qc.get("duration_s") or 999) > CHAPTER_MAX_S:
            problems.append(f"chapter too long: {qc.get('duration_s')} s (max {CHAPTER_MAX_S:.0f})")
    elif not qc.get("under_60s"):
        problems.append(f"too long: {qc.get('duration_s')} s")
    problems += ending(out)
    aj = work / "acting.json"
    if (work.parent / "code_script.json").exists() and json.loads((work.parent / "code_script.json").read_text()).get("acting"):
        if not aj.exists():
            problems.append("acting.json missing: can't prove the characters are animated")
        elif not json.loads(aj.read_text()).get("passed"):
            problems.append("the characters are too stiff (owner: animate them more, not pictures moving a little): "
                            + "; ".join(json.loads(aj.read_text())["problems"][:2]))
    sj = work / "steady.json"
    if not sj.exists():
        problems.append("steady.json missing: can't prove the picture doesn't shake")
    elif not json.loads(sj.read_text()).get("passed"):
        problems.append("the whole picture shakes, zoom-punches or flashes (owner: animate the characters, "
                        "don't shake the video): " + "; ".join(json.loads(sj.read_text())["problems"][:3]))
    if not -18 <= float(qc.get("lufs", -99)) <= -10:
        problems.append(f"loudness {qc.get('lufs')} LUFS out of range")
    v = _probe(out, "v:0", "stream=r_frame_rate,avg_frame_rate")["streams"][0]
    if v["r_frame_rate"] != f"{FPS}/1" or v["avg_frame_rate"] != f"{FPS}/1":
        problems.append(f"frame rate {v['r_frame_rate']} / {v['avg_frame_rate']} (want steady {FPS})")
    pts = [float(f["pts_time"]) for f in _probe(out, "v:0", "frame=pts_time")["frames"]]
    bad = [i for i in range(1, len(pts)) if abs(pts[i] - pts[i - 1] - 1 / FPS) > 0.002]
    if bad:
        problems.append(f"uneven frame timing at {len(bad)} frames (first at {pts[bad[0]]:.2f}s)")
    a = float(_probe(out, "a:0", "stream=duration")["streams"][0]["duration"])
    if abs(a - len(pts) / FPS) > 0.1:
        problems.append(f"sound {a:.2f}s vs picture {len(pts) / FPS:.2f}s")
    md5 = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0:v", "-f", "framemd5", "-"],
                         capture_output=True, text=True, check=True).stdout
    hashes = [ln.rsplit(",", 1)[1].strip() for ln in md5.splitlines() if ln and not ln.startswith("#")]
    dups = [i for i in range(1, len(hashes)) if hashes[i] == hashes[i - 1]]
    if dups:
        problems.append(f"{len(dups)} duplicated frames (first at {dups[0] / FPS:.2f}s): motion stops or stutters")
    sp, tl = work.parent / "code_script.json", work / "timeline.json"
    if sp.exists() and tl.exists():
        scenes = json.loads(sp.read_text()).get("scenes", [])
        durs = [float(x.get("dur", 0)) for x in json.loads(tl.read_text())]
        pp, pw = pacing(scenes, durs)
        problems += pp
        for w in pw:
            print(f"pacing warning: {w}")
    if problems:
        raise SystemExit("CODE-DRAWN SHORT FAILED ITS CHECKS - not uploading:\n  " + "\n  ".join(problems))
    print(f"code-drawn checks: ok ({len(pts)} frames at {FPS} fps, in sync, no black or duplicate frames)")


def render(spec: dict, work: Path) -> Path:
    ensure_deps()
    no_swoosh_precheck()
    script = build_script(spec)
    spec["description"] = script["description"]
    work.mkdir(parents=True, exist_ok=True)
    sp = work / "code_script.json"
    sp.write_text(json.dumps(script, indent=1, ensure_ascii=False))
    out_dir = work / "code"
    cmd = [sys.executable, str(HERE / "make_short.py"), str(sp), "--out", str(out_dir)]
    if spec.get("chapter"):            # no Shorts buttons or title bar over a long video's chapter (layout.py)
        os.environ["CODEART_CHAPTER"] = "1"
    else:
        os.environ.pop("CODEART_CHAPTER", None)
    # owner 2026-12-29: render fast at the drawn size (1080p) to keep GitHub Actions minutes low; a video is
    # upscaled to 4K only after it is approved (shorts/longform.py::upscale). UHD_SCALE=2 renders 4K directly.
    os.environ["CODEART_SCALE"] = "1" if script.get("style") == "sketch" else os.environ.get("UHD_SCALE", "1")
    if spec.get("wide"):               # a long video's chapter drawn at 1920 x 1080 (draw.py)
        os.environ["CODEART_WIDE"] = "1"
    else:
        os.environ.pop("CODEART_WIDE", None)
    try:
        subprocess.run(cmd, check=True, env=dict(os.environ, PYTHONPATH=str(HERE)))
    except subprocess.CalledProcessError:
        # A layout check failed (e.g. the hook question ran off the frame on Dec 18-23, so nothing posted for
        # 6 days). Re-render once in safe layout: no camera push or pan, narrower hook. Every check still runs.
        print("render failed a check: re-rendering once in safe layout (no camera push, narrower hook)", flush=True)
        subprocess.run(cmd, check=True, env=dict(os.environ, PYTHONPATH=str(HERE), CODEART_SAFE="1"))
    out = out_dir / f"{script['id']}.mp4"
    if spec.get("chapter"):
        check(out, out_dir, chapter=True)
    else:
        check(out, out_dir)
    return out


if __name__ == "__main__":   # local test: python codeart/run.py topics/queue/01-bombardier-beetle.json out/test
    s = json.loads(Path(sys.argv[1]).read_text())
    s.setdefault("id", Path(sys.argv[1]).stem.split("-", 1)[1])
    print(render(s, Path(sys.argv[2] if len(sys.argv) > 2 else "out/test")))
