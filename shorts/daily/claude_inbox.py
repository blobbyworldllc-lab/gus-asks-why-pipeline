"""GitHub-max / Claude-min pipeline (owner, 2026-12-14).

Muse's ONLY daily job: generate 2 logical animation scenes (rule 23) + script JSON,
push them to inbox/ in this repo, trigger the workflow. GitHub Actions does everything
else: narration (Kokoro 0.92), captions, stitching, upload, schedule 6:30 p.m. ET,
record, analytics. Old code-drawn emoji pipeline stays kill-switched in run_daily.py.

inbox/latest.json: {id, date, title, description, tags, lines:[...],
  scenes:[{file, seconds, caption}], publish_time_et:"18:30"}
Scene files live beside it in inbox/. One Short per date and slot: record file
inbox/done-<date>.json (18:30 slot) or inbox/done-<date>-<HHMM>.json blocks re-upload.
"""
from __future__ import annotations
import datetime as dt, json, re, shutil, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tts import say  # noqa: E402
import numpy as np, soundfile as sf  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
INBOX = ROOT / "inbox"


def record_path(date: str, time_et: str = "18:30") -> Path:
    """One record per date and publish slot; the 18:30 slot keeps the original name."""
    return INBOX / (f"done-{date}.json" if time_et == "18:30" else f"done-{date}-{time_et.replace(':', '')}.json")


def excitement_gate(spec):
    """HARD GATE (owner 2026-12-14): excitement meter >=9/10 or do not upload.
    Since 2026-12-28 the meter follows the owner's new rubric (topics/RUBRIC.md: "the scorer for the script itself
    is wrong. It did not look for all this"): the old keyword formula ("Do you know ... wait ... Boom! Now you
    know") is what the reviewers mark down. A script that passed the reviewed rubric (topics/gates.py) passes here.
    Otherwise /10: a hook that names the subject /2, a concrete number /2, how it works /2, a twist or reveal /2,
    a payoff that lands on the answer /2."""
    try:
        sys.path.insert(0, str(ROOT / "topics"))
        import gates
        if spec.get("queue_file") and gates.topic(spec["queue_file"], spec=spec)[0]:
            print("excitement meter: passed the reviewed rubric (topics/RUBRIC.md)")
            return 10
    except Exception as e:        # gates unavailable: fall back to the meter below
        print(f"excitement meter: rubric not loaded ({e})")
    lines = spec["lines"]; text = " ".join(lines).lower(); score = 0; why = []
    if lines and len(lines[0].split()) <= 22 and not lines[0].lower().startswith(("do you know", "did you know")):
        score += 2
    else:
        why.append("hook must name the subject in under 22 words, not 'Do you know'")
    if re.search(r"\b(\d[\d,.]*|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion|half)\b",
                 text):
        score += 2
    else:
        why.append("no concrete number")
    if re.search(r"\b(how\?|because|so|by|uses?|makes?|turns?|squeez\w*|press\w*|pushes|that's why)\b", text):
        score += 2
    else:
        why.append("doesn't say how it works")
    if any(w in text for w in ("trick", "here's", "but ", "secret", "boom", "pop!", "actually", "twist", "then ")):
        score += 2
    else:
        why.append("no twist or reveal")
    if lines and lines[-1].rstrip().endswith(("!", ".")):
        score += 2
    else:
        why.append("no payoff line")
    print(f"excitement meter: {score}/10 {why}")
    if score < 9:
        raise SystemExit(f"EXCITEMENT GATE FAILED {score}/10: {why} — rewrite, do not upload")
    return score

def answer_gate(spec):
    """HARD GATE (owner 2026-12-16, after the sloth Short never said why): the Short must
    answer its own question in plain words. No dodging ("scientists still argue why"), and a
    "why" question needs a reason word (because, so, to, helps, makes, means, that's why) in
    the build-up or reveal."""
    lines = spec["lines"]; text = " ".join(lines).lower()
    dodges = ("still argue", "no one knows", "nobody knows", "nobody is sure", "no one is sure",
              "is a mystery", "still a mystery", "still unknown", "scientists still",
              "we don't know", "we do not know", "nobody really knows")
    hit = [d for d in dodges if d in text]
    if hit:
        raise SystemExit(f"ANSWER GATE FAILED: the Short dodges its own question {hit} - state the answer")
    if "why" in lines[0].lower() and not re.search(
            r"\b(because|so|to|helps?|makes?|means|that's why|that is why|which is why|is why)\b",
            " ".join(lines[1:]).lower()):
        raise SystemExit("ANSWER GATE FAILED: a 'why' Short must say the reason (because / so / to ...)")
    print("answer gate: ok")


from clean_words import GROSS  # noqa: E402


def clean_gate(spec):
    """Owner 2026-12-16: gross things appear only as a tiny, quick, cute cartoon pop-up, never big
    or lingering. Captions stay clean, and every scene picture gets the tiny-icon rule."""
    for i, sc in enumerate(spec["scenes"]):
        words = set(re.findall(r"[a-z]+", sc.get("caption", "").lower()))
        hit = sorted(words & set(GROSS))
        if hit:
            raise SystemExit(f"CLEAN GATE FAILED: scene {i+1} caption shows {hit} - keep captions clean")
    print("clean gate: ok")


def topic_gate(spec):
    """HARD GATE (owner 2026-12-16): rare, high-view topics only. The topic must be on
    topics/topic_bank.json 'approved' and must not match an already-posted or weak topic."""
    bank = json.loads((ROOT / "topics" / "topic_bank.json").read_text())
    text = (spec.get("id", "") + " " + spec["title"]).lower()
    hit = [b for b in bank["blocked"] if b in text]
    if hit:
        raise SystemExit(f"TOPIC GATE FAILED: already posted or weak topic {hit} - pick from topics/topic_bank.json")
    if not any(t["id"] in spec.get("id", "") for t in bank["approved"]):
        raise SystemExit("TOPIC GATE FAILED: topic not on topics/topic_bank.json approved list")
    # never remake an idea already posted, held or deleted, or a near copy (topics/DATABASE.md)
    sys.path.insert(0, str(ROOT / "topics"))
    from ideas import duplicate_of, topic_of
    import re as _re
    topic = topic_of(spec["queue_file"]) if spec.get("queue_file") else \
        _re.sub(r"-\d{4}-\d{2}-\d{2}-(\d{4}|preview|x)$", "", spec.get("id", ""))
    why = duplicate_of(topic, spec["title"], spec=spec)
    if why:
        raise SystemExit(f"TOPIC GATE FAILED: idea already made - {why} (see topics/DATABASE.md)")
    print("topic gate: ok")

def film_dup_gate(spec):
    """A Short cut from a posted film is allowed once, never when that chapter is already its own Short on the
    channel (owner 2027-01-02: "check all the existing videos. Make sure you're not posting duplicate ones")."""
    sys.path.insert(0, str(ROOT / "topics"))
    from ideas import duplicate_of, topic_of
    why = duplicate_of(topic_of(spec.get("queue_file") or spec.get("id", "")), spec["title"], spec=spec)
    if why:
        raise SystemExit(f"DUPLICATE GATE FAILED: film cut {spec['title']!r} {why}")
    print("duplicate gate: ok")


def winner_gate(spec):
    """HARD GATE (owner 2026-12-17, no human preview any more): winning title, no textbook topic,
    a really cool fact and a written reason it will get views. See topics/winner.py."""
    sys.path.insert(0, str(ROOT / "topics"))
    from winner import problems
    bad = problems(spec)
    if bad:
        raise SystemExit("WINNER GATE FAILED: " + "; ".join(bad))
    print("winner gate: ok")

FILM_CUT_SECONDS = (15.0, 60.0)


def film_clip(spec) -> Path:
    """The committed 9:16 cut of a posted film's chapter (shorts/film_cut.py). Owner 2026-12-30: "You could have
    taken that from the 7-minute video we have posted and cut that specific portion". Checked: it exists, is
    1080x1920, and runs 15-60 s; a film-chapter Short is never drawn again."""
    import subprocess
    clip = ROOT / spec["film_cut"]
    if not clip.exists():
        raise SystemExit(f"film cut missing: {spec['film_cut']}")
    info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height:format=duration", "-of", "default=nw=1", str(clip)],
                          capture_output=True, text=True).stdout
    kv = dict(line.split("=", 1) for line in info.split() if "=" in line)
    if (kv.get("width"), kv.get("height")) != ("1080", "1920"):
        raise SystemExit(f"film cut {spec['film_cut']} is {kv.get('width')}x{kv.get('height')}, not 1080x1920")
    if not FILM_CUT_SECONDS[0] <= float(kv.get("duration", 0)) <= FILM_CUT_SECONDS[1]:
        raise SystemExit(f"film cut {spec['film_cut']} runs {kv.get('duration')} s, not 15-60 s")
    return clip


def make_video(spec, work: Path) -> Path:
    """Narrate, render and check one Short; returns the checked MP4 (no upload)."""
    work.mkdir(parents=True, exist_ok=True)
    if spec.get("film_cut"):    # a chapter of a posted film: its Short is that film's own footage (owner 2026-12-30)
        clip = film_clip(spec)
        out = work / "final.mp4"
        shutil.copyfile(clip, out)
        return out
    # Every Short is code-drawn now (owner 2026-12-22: zero Gemini picture calls). A script with no
    # "draw" block gets a free plan built in code from its own narration (codeart/autoplan.py).
    if spec.get("stage"):  # run 79: repair geometry at build, a queued old stage never re-renders overlapping
        sys.path.insert(0, str(ROOT / "topics"))
        import autopilot
        spec["stage"] = autopilot.repair_stage(spec, spec["stage"])
    sys.path.insert(0, str(ROOT / "codeart"))
    import autoplan
    autoplan.ensure(spec)
    if spec.get("draw") and spec.get("engine", "code") == "code":
        # Free code-drawn style (owner 2026-12-17): Captain Gus, bold colors, Twemoji, no picture API.
        import importlib.util as _iu, shutil as _sh
        _m = _iu.spec_from_file_location("codeart_run", ROOT / "codeart" / "run.py")
        cr = _iu.module_from_spec(_m); _m.loader.exec_module(cr)
        out = work / "final.mp4"
        _sh.copy(cr.render(spec, work), out)
        return out
    # narration (GitHub load)
    parts, spans, t = [], [], 0.0
    for line in spec["lines"]:
        a = say(line, voice="af_heart", speed=0.92)
        spans.append((t, t + len(a) / 24000)); t += len(a) / 24000 + 0.3
        parts.append(np.concatenate([a, np.zeros(int(0.3 * 24000), dtype=a.dtype)]))
    sf.write(work / "narration.wav", np.concatenate(parts), 24000)
    total = t - 0.3
    # stitch scenes + captions (GitHub load). Each scene starts on the exact frame its line
    # starts and its motion is planned for exactly that length: no loops, trims or slow-downs.
    if len(spec["scenes"]) != len(spans):
        raise SystemExit(f"need one scene per narration line: {len(spec['scenes'])} scenes, {len(spans)} lines")
    import motion
    starts = [a for a, _ in spans]
    caps = [(sc["caption"], a, b) for sc, (a, b) in zip(spec["scenes"], spans)]
    out = work / "final.mp4"
    pics = [INBOX / sc["image"] for sc in spec["scenes"] if sc.get("image")]
    if len(pics) == len(spec["scenes"]) and all(p.exists() for p in pics):
        motion.render(pics, starts, total, work / "narration.wav", out, caps)
    else:   # ready-made clips (e.g. from Muse): use them as they are, never looped or slowed
        cuts = motion.cut_frames(starts, total)
        inputs, filt = [], []
        for i, sc in enumerate(spec["scenes"]):
            n = cuts[i + 1] - cuts[i]
            clip = INBOX / sc["file"]
            have = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                         "-of", "csv=p=0", str(clip)], capture_output=True, text=True).stdout or 0)
            if have + 1e-3 < n / motion.FPS:
                raise SystemExit(f"SCENE TOO SHORT: {sc['file']} is {have:.2f}s, its line needs {n / motion.FPS:.2f}s "
                                 "(looping or slowing it would stutter)")
            inputs += ["-i", str(clip)]
            filt.append(f"[{i}:v]fps={motion.FPS},scale=1080:1920,trim=start_frame=0:end_frame={n},"
                        f"setpts=N/{motion.FPS}/TB[v{i}]")
        draw = "".join(f",drawtext=text='{t.replace(chr(39), '').replace(':', ' -')}':fontsize=66:"
                       f"fontcolor=white:borderw=6:bordercolor=black:x=(w-text_w)/2:y=180:"
                       f"enable='between(t\\,{a:.3f}\\,{b:.3f})'" for t, a, b in caps)
        filt.append("".join(f"[v{i}]" for i in range(len(spans))) + f"concat=n={len(spans)}:v=1:a=0{draw}[v]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", *inputs, "-i", str(work / "narration.wav"),
                        "-filter_complex", ";".join(filt), "-map", "[v]", "-map", f"{len(spans)}:a",
                        "-r", str(motion.FPS), "-vsync", "cfr", "-c:v", "libx264", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(out)], check=True)
    motion.check(out, starts, total, total)
    return out


PHASE = "check"   # "upload" once the video is built: a failure after that is never the script's fault


def _youtube():
    from upload_short import channel_creds
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    creds = channel_creds("Gus Asks Why")
    if not creds.valid: creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def main() -> int:
    global PHASE
    PHASE = "check"
    from shorts.daily import inbox_state       # daily.yml's git add stages nothing if one named file is missing
    inbox_state.ensure()
    try:        # owner 2027-01-02, hard rule: only one copy of an idea is live; never ask him
        from shorts.daily import set_private
        for r in set_private.dedupe(_youtube()):
            print(f"duplicate set private: {r['video_id']} ({r['reason']})")
    except Exception as e:                           # never blocks the day's Short
        print(f"duplicate sweep skipped: {e}")
    priv_trig = INBOX / "set_private.json"      # owner-approved list: set these private, never delete
    if priv_trig.exists():
        from shorts.daily import set_private
        t = json.loads(priv_trig.read_text())
        if set_private.pending(t):
            set_private.run(t, _youtube())
            return 0
    now_trig = INBOX / "publish_now.json"     # owner 2027-01-02 "I need to post now": a scheduled Short goes out early
    if now_trig.exists():
        from shorts.daily import publish_now
        t = json.loads(now_trig.read_text())
        if publish_now.pending(t):
            publish_now.run(t, _youtube())
            return 0
    clip_trig = INBOX / "post_clip.json"      # Shorts cut from a posted film (shorts/daily/post_clip.py)
    if clip_trig.exists():
        from shorts.daily import post_clip
        t = json.loads(clip_trig.read_text())
        if post_clip.pending(t):
            post_clip.run(t, _youtube())
            return 0
    trig = INBOX / "post_long.json"           # an approved long video to post now (shorts/daily/post_long.py)
    if trig.exists():
        from shorts.daily import post_long
        t = json.loads(trig.read_text())
        if not post_long.done_path(t["slug"]).exists():
            post_long.run(t, _youtube())
            return 0
    if any(json.loads(f.read_text()).get("thumbnail") != "set" for f in INBOX.glob("done-long-*.json")):
        try:
            from shorts.daily import post_long
            post_long.retry_thumbnail(_youtube())
        except Exception as e:                   # noqa: BLE001 never costs the day's Short
            print(f"long video thumbnail retry skipped: {str(e)[:160]}")
    spec = json.loads((INBOX / "latest.json").read_text())
    early = record_path(spec["date"], spec.get("publish_time_et", "18:30"))
    if early.exists():      # a slot already posted: nothing to check or build (a later inbox push must not fail on it)
        print(f"{spec['date']} {spec.get('publish_time_et', '18:30')} already done — skipping"); return 0
    if spec.get("film_cut"):         # a film cut's words passed the film's gates; it still posts only once
        film_dup_gate(spec)
    else:
        excitement_gate(spec)
        answer_gate(spec)
        clean_gate(spec)
        topic_gate(spec)
        winner_gate(spec)
    sys.path.insert(0, str(ROOT / "topics"))
    import flow                        # the fixed flow and its gates (owner 2026-12-28): never post below them
    import gates
    ok, why = flow.before_build(spec.get("queue_file", ""), spec)
    if not ok:
        raise SystemExit(f"{why} (needs {gates.PASS}/10 from {gates.MIN_REVIEWERS} reviewers)")
    date = spec["date"]; record = record_path(date, spec.get("publish_time_et", "18:30"))
    if record.exists():
        print(f"{date} {spec.get('publish_time_et', '18:30')} already done — skipping"); return 0
    work = ROOT / "daily" / date
    out = make_video(spec, work)
    PHASE = "upload"
    # upload + schedule (GitHub load), reusing channel token plumbing
    from upload_short import channel_creds
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = channel_creds("Gus Asks Why")
    if not creds.valid: creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    hh, mm = map(int, spec.get("publish_time_et", "18:30").split(":"))
    when = dt.datetime.fromisoformat(date).replace(hour=hh, minute=mm, tzinfo=ZoneInfo("America/New_York"))
    body = {"snippet": {"title": spec["title"][:100], "description": spec["description"],
                        "tags": spec.get("tags", []), "categoryId": "27"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": True,
                       "publishAt": when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}}
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(out), mimetype="video/mp4", resumable=True))
    resp = None
    while resp is None: _, resp = req.next_chunk()
    # Cross-post everywhere (owner 2026-12-14): Facebook + Instagram via Meta,
    # X + Pinterest (+Threads) via Buffer. Secrets in this repo's GitHub Secrets.
    try:
        import os as _os
        _os.environ["CROSSPOST_ENABLED"] = "1"
        from crosspost import main as _xpost
        _rec = work / "record.json"
        _rec.write_text(json.dumps({"video_id": resp["id"], "title": spec["title"], "privacy": "public",
                                    "publish_at": when.isoformat()}))   # Buffer posts when YouTube does
        _xpost([str(out), str(_rec)])
    except Exception as e:
        print(f"crosspost failed (YouTube schedule kept): {e}")
    record.write_text(json.dumps({"date": date, "video_id": resp["id"],
                                  "publish_at_et": when.isoformat()}, indent=1))
    print(f"scheduled https://youtube.com/shorts/{resp['id']} at {when.isoformat()}")
    try:   # heartbeat for the weekly review and the merge watcher (topics/health.py)
        sys.path.insert(0, str(ROOT / "topics"))
        import health
        health.main()
    except Exception as e:
        print(f"health check skipped: {e}")
    try:   # Sunday (Monday catch-up): the week's Shorts as one edited long video (topics/weekly.py)
        sys.path.insert(0, str(ROOT / "topics"))
        import weekly
        weekly.run(yt, make_video=make_video)
    except Exception as e:   # never costs the Short that just posted
        print(f"weekly long video skipped: {e}")
    return 0


def run_with_retry(max_tries: int | None = None) -> int:
    """A script that fails a gate or its render is set aside (topics/rejected/, with the reason) and the next
    queued script is built for the same slot (owner 2026-12-23). Default tries = queue length
    (run 79: stopping at 3 topics wasted a slot while reserve topics remained). Upload failures not retried."""
    if max_tries is None:
        max_tries = max(1, len(list((ROOT / "topics" / "queue").glob("*.json"))))
    for attempt in range(max_tries + 1):
        try:
            return main()
        except (Exception, SystemExit) as e:
            if isinstance(e, SystemExit) and e.code in (0, None):
                raise
            spec = json.loads((INBOX / "latest.json").read_text())
            q = ROOT / "topics" / "queue" / str(spec.get("queue_file", ""))
            if PHASE == "upload" or attempt == max_tries or not spec.get("queue_file") or not q.exists():
                raise
            rej = ROOT / "topics" / "rejected"
            rej.mkdir(exist_ok=True)
            d = json.loads(q.read_text())
            d["rejected_why"] = f"{spec.get('date')} {spec.get('publish_time_et')}: {str(e)[:300]}"
            (rej / q.name).write_text(json.dumps(d, indent=1, ensure_ascii=False))
            q.unlink()
            print(f"::warning title=Gus Asks Why script set aside::{q.name}: {str(e)[:200]} - building the next one",
                  flush=True)
            r = subprocess.run([sys.executable, str(ROOT / "topics" / "next.py"), "--slot",
                                spec.get("publish_time_et", "18:30"), "--date", spec["date"]])
            if r.returncode == 3:
                return 0
            if r.returncode != 0:
                raise
            subprocess.run([sys.executable, str(ROOT / "shorts" / "gemini_scenes.py")], check=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(run_with_retry())
