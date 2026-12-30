"""Weekly long video for Gus Asks Why: the week's Shorts as one edited 16:9 video (owner 2026-12-24: build it
for both channels, hands off, free).

Runs by itself from the daily build (shorts/daily/claude_inbox.py, after a Short is scheduled) on Sunday, with
Monday as a catch-up if Sunday failed. One record per week in topics/weekly/<sunday>.json stops repeats.

What makes it its own video, not a re-upload (YouTube does not pay for mass-produced repeats):
  narrated intro, one chapter per Short (best first), a narrated bonus fact after each chapter that the Short
  never said (one Gemini text call, then a fact-check call; a chapter with no checked fact gets no card at
  all), a narrated recap, its own title, chapter timestamps and thumbnail.
Nothing is said twice (owner 2026-12-27: the first video re-read each Short's answer right after the Short said
it, with the same words on screen): every spoken line is checked against every other spoken line and against each
Short's own script, and a card never shows the sentence being read out (see no_repeats / screen_ok below).
Cost: two Gemini text calls a week. Rendering is free (code-drawn Shorts, ffmpeg).
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import traceback
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "topics"
WEEKLY = TOPICS / "weekly"
ET = ZoneInfo("America/New_York")
MIN_CH, MAX_CH = 3, 8        # YouTube needs 3+ chapters; 8 keeps the build inside the daily job's time
MAX_TRIES = 2
STYLE = {"font_bold": str(ROOT / "codeart" / "fonts" / "Inter-Black.otf"),
         "font_body": str(ROOT / "codeart" / "fonts" / "Inter-SemiBold.otf"),
         "bg": (16, 40, 80), "fg": (255, 255, 255), "muted": (205, 218, 240), "accent": (255, 196, 0),
         "intro_label": "THIS WEEK ON GUS ASKS WHY", "thumb_label": "GUS ASKS WHY",
         "outro_title": "This week's answers"}


def target_sunday(today: dt.date) -> dt.date:
    return today - dt.timedelta(days=(today.weekday() + 1) % 7)     # Monday=0 ... Sunday=6


def record_for(sunday: dt.date) -> Path:
    return WEEKLY / f"{sunday.isoformat()}.json"


def due(today: dt.date) -> dt.date | None:
    """Sunday, or Monday as a catch-up, when this week has no finished record and tries are left."""
    sun = target_sunday(today)
    if (today - sun).days > 1:
        return None
    rec = record_for(sun)
    if rec.exists():
        r = json.loads(rec.read_text())
        if r.get("video_id") or r.get("status") in ("skipped", "held") or r.get("tries", 0) >= MAX_TRIES:
            return None
    return sun


def _views(s: dict) -> int:
    try:
        return int(float(s.get("views") or 0))
    except (TypeError, ValueError):
        return 0


def pick(sunday: dt.date, db: dict | None = None) -> list[dict]:
    """Posted Shorts from the 7 days ending on that Sunday, most viewed first, with their script."""
    db = db or json.loads((TOPICS / "database.json").read_text())
    lo = (sunday - dt.timedelta(days=6)).isoformat()
    out, seen = [], set()
    for s in db.get("scripts", []):
        if s.get("status") != "posted" or not s.get("video_id") or not (lo <= str(s.get("date", "")) <= sunday.isoformat()):
            continue
        f = TOPICS / s.get("file", "")
        if not f.is_file() or s["video_id"] in seen:
            continue
        spec = json.loads(f.read_text())
        if not spec.get("lines") or spec.get("film_cut"):   # a film's own chapter is not new footage for a recap
            continue
        seen.add(s["video_id"])
        out.append({"video_id": s["video_id"], "title": spec.get("title") or s.get("title", ""), "spec": spec,
                    "views": _views(s), "file": s["file"]})
    out.sort(key=lambda c: -c["views"])
    return out[:MAX_CH]


def answer_of(spec: dict) -> str:
    """The Short's own answer, as a plain recap line (fallback card)."""
    last = str(spec["lines"][-1])
    last = re.sub(r"^\s*(boom|pop|bam|whoa)[!.,]*\s*", "", last, flags=re.I)
    last = re.split(r"\s*now you know", last, flags=re.I)[0].strip(" .!")
    return last + "." if last else spec.get("title", "")


def _words(t: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", str(t).lower())


def similar(a: str, b: str, limit: float = 0.6) -> bool:
    """True when two lines say the same thing: same words in a similar order, or most of the shorter line's
    content words inside the longer one."""
    import difflib
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return False
    if difflib.SequenceMatcher(None, wa, wb).ratio() >= limit:
        return True
    stop = {"the", "a", "an", "and", "of", "to", "is", "it", "in", "that", "its", "it's", "so", "on", "for", "you",
            "your", "they", "their", "this", "are", "do", "does", "why", "what", "now", "know", "boom", "with"}
    ca, cb = set(wa) - stop, set(wb) - stop
    small, big = (ca, cb) if len(ca) <= len(cb) else (cb, ca)
    return len(small) >= 3 and len(small & big) / len(small) >= 0.75


def no_repeats(lines: list[str]) -> list[tuple[str, str]]:
    """Every pair of spoken lines in a long video that repeat each other (empty list = clean)."""
    lines = [str(x) for x in lines if str(x).strip()]
    return [(a, b) for i, a in enumerate(lines) for b in lines[i + 1:] if similar(a, b)]


def screen_ok(screen: str, spoken: str) -> bool:
    """A card's on-screen text must not just be the sentence the narrator is reading."""
    return not (screen.strip() and spoken.strip() and similar(screen, spoken, 0.5))


def spoken_lines(chs: list[dict], ex: dict) -> list[str]:
    """Everything the long video says, in order: intro, each Short's own lines, its bonus fact, outro."""
    out = [ex.get("intro", "")]
    for c in chs:
        out += [str(x) for x in c["spec"].get("lines", [])]
        out.append(ex.get("bonus", {}).get(c["video_id"], ""))
    return out + [ex.get("outro", "")]


def clean_bonus(chs: list[dict], ex: dict) -> dict:
    """Drop any bonus fact that repeats its own Short, another Short, another fact, the intro or the outro."""
    kept: dict = {}
    for c in chs:
        f = ex.get("bonus", {}).get(c["video_id"], "")
        if not f:
            continue
        others = [ex.get("intro", ""), ex.get("outro", ""), c["title"], *kept.values()]
        others += [str(x) for o in chs for x in o["spec"].get("lines", [])]
        hit = next((o for o in others if similar(f, o)), None)
        if hit:
            print(f"weekly: bonus fact for {c['video_id']} dropped, it repeats: {hit[:80]}")
        else:
            kept[c["video_id"]] = f
    return dict(ex, bonus=kept)


def shots(spec: dict) -> tuple[str, ...]:
    """The shot sequence a code-drawn Short is built from (codeart/run.py build_script; one scene per beat since
    2026-12-27). Scripts it can't read fall back to the old 4-shot template, which the gate holds."""
    try:
        sys.path.insert(0, str(ROOT / "codeart"))
        import run as codeart_run
        return tuple(sc["painter"] for sc in codeart_run.build_script(spec)["scenes"])
    except (Exception, SystemExit):                                # noqa: BLE001
        d = spec.get("draw") or {}
        mid = (d.get("middle") or {}).get("painter", "?")
        return ("g_hook", "opener", mid, "g_payoff")


def quality_gate(chs: list[dict]) -> list[str]:
    """Problems that stop a long video from being built or posted (owner 2026-12-27: the first one reused the same
    shots chapter after chapter and made no sense as a video). Empty list = it may be built.
      - shots: no two chapters may share a shot sequence, and fixed template shots may not fill most of the video;
      - script: no repeated line anywhere (checked again with the bonus facts in run()).
    Shorts built before 2026-12-27 are hook + opener + 1 middle painter + payoff, so a week of those is held."""
    out = []
    seqs = [shots(c["spec"]) for c in chs]
    if len(set(seqs)) < len(seqs):
        out.append(f"chapters reuse the same shot sequence ({len(seqs) - len(set(seqs))} repeats)")
    fixed = {"g_hook", "opener", "g_payoff"}
    allp = [x for q in seqs for x in q]
    if allp and sum(x in fixed for x in allp) / len(allp) > 0.5:
        out.append("over half the shots are the same template shots in every chapter")
    lines = [str(x) for c in chs for x in c["spec"].get("lines", [])]
    dup = no_repeats(lines)
    if dup:
        out.append(f"script repeats itself: {dup[0][0][:50]!r} / {dup[0][1][:50]!r}")
    return out


def title_for(chs: list[dict]) -> str:
    top = chs[0]["title"].rstrip("?").strip()
    t = f"{top}? + {len(chs) - 1} More Weird Science Answers"
    return t if len(t) <= 100 else f"{len(chs)} Weird Science Answers You Didn't Know"


def extras(chs: list[dict]) -> dict:
    """Intro, outro and one bonus fact per chapter. Falls back to recap cards without a key or on any error."""
    out = {"intro": f"{len(chs)} weird questions this week, and every one has a real answer. Let's go.",
           "outro": "That's the week. Every day there's a new why, so subscribe and ask the next one with us.",
           "bonus": {}, "source": "fallback"}
    try:
        sys.path.insert(0, str(TOPICS))
        import refill
        k = refill.key()
        m = refill.pick_model(k)
        brief = [{"id": c["video_id"], "question": c["title"], "script": c["spec"]["lines"]} for c in chs]
        got = refill.ask(k, m, "You write extras for a weekly compilation of science Shorts on the general-audience "
                         "channel Gus Asks Why (curious teens and adults, not a kids channel). For each Short give ONE "
                         "bonus fact on the same subject that its script does NOT already say: true, widely accepted, "
                         "surprising, one sentence under 25 words, no made-up numbers, no gore, and never a restatement of the Short's answer. Also a 2-sentence "
                         "spoken intro teasing the questions (no numbers you can't back) and a 1-sentence outro. Return "
                         'JSON {"intro":"...","outro":"...","bonus":[{"id":"...","fact":"..."}]}\n' + json.dumps(brief))
        facts = {b.get("id"): str(b.get("fact", "")).strip() for b in got.get("bonus", []) if b.get("fact")}
        check = refill.ask(k, m, "You are a strict science fact-checker. For each fact say ok=false if it is false, "
                           "exaggerated, not well established, or just repeats the script. Return JSON "
                           '{"results":[{"id":"...","ok":true}]}\n'
                           + json.dumps([{"id": i, "fact": f, "script": next((c["spec"]["lines"] for c in chs
                                                                             if c["video_id"] == i), [])}
                                         for i, f in facts.items()]))
        ok = {r.get("id") for r in check.get("results", []) if r.get("ok")}
        out["bonus"] = {i: f for i, f in facts.items() if i in ok and 20 <= len(f) <= 220}
        for key_ in ("intro", "outro"):
            v = str(got.get(key_, "")).strip()
            if 20 <= len(v) <= 300:
                out[key_] = v
        out["source"] = f"gemini {m}"
    except Exception as e:                                        # noqa: BLE001 (no key, quota, model gone)
        print(f"weekly extras: using recap cards ({str(e)[:160]})")
    return out


def description(chs: list[dict], marks: list[tuple[int, str]], intro: str) -> str:
    import longform
    links = "\n".join(f"- {c['title']} https://youtube.com/shorts/{c['video_id']}" for c in chs)
    return (f"{intro}\n\n{longform.chapter_lines(marks)}\n\nThe Shorts in this video:\n{links}\n\n"
            "A new why every day on Gus Asks Why.\n#Science #ScienceFacts #GusAsksWhy")


def tts_say(text: str):
    """Narrate a few sentences with the channel's narrator, joined with short pauses."""
    import numpy as np
    from tts import say
    parts = [p for p in re.split(r"(?<=[.!?])\s+", text) if p.strip()]
    a = [np.concatenate([say(p), np.zeros(7200, np.float32)]) for p in parts] or [np.zeros(12000, np.float32)]
    return np.concatenate(a).astype(np.float32), 24000


def publish_time(now: dt.datetime) -> str | None:
    """Sunday 11:00 ET; None (post public now) when that time is already near or past."""
    want = now.astimezone(ET).replace(hour=11, minute=0, second=0, microsecond=0)
    if want - now < dt.timedelta(minutes=20):
        return None
    return want.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def run(yt, today: dt.date | None = None, now: dt.datetime | None = None, make_video=None) -> dict | None:
    now = now or dt.datetime.now(dt.timezone.utc)
    today = today or now.astimezone(ET).date()
    sun = due(today)
    if not sun:
        return None
    WEEKLY.mkdir(parents=True, exist_ok=True)
    rec_p = record_for(sun)
    rec = json.loads(rec_p.read_text()) if rec_p.exists() else {}
    # First choice (owner 2026-12-29, "Build the compilation"): a reviewed 6-8 minute compilation of drawn-stage
    # chapters (topics/compilation.py). Only with none ready does the old week-of-Shorts video run (its gate holds it).
    import compilation
    ready = compilation.next_ready()
    if ready:
        rec["tries"] = rec.get("tries", 0) + 1
        rec_p.write_text(json.dumps(rec, indent=1))
        try:
            if make_video is None:
                sys.path.insert(0, str(ROOT))
                from shorts.daily.claude_inbox import make_video
            sys.path.insert(0, str(ROOT / "shorts"))
            rec = compilation.run(yt, rec, ready, publish_time(now), make_video, tts_say, STYLE,
                                  ROOT / "daily" / f"weekly-{sun}")
        except Exception as e:                                    # noqa: BLE001 never costs the day's Short
            rec.update(status="failed", compilation=ready[1].get("slug", ready[0].name),
                       error=f"{type(e).__name__}: {str(e)[:300]}")
            traceback.print_exc()
        rec_p.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
        return rec
    chs = pick(sun)
    if len(chs) < MIN_CH:
        rec.update(status="skipped", why=f"only {len(chs)} Shorts posted that week (needs {MIN_CH})")
        rec_p.write_text(json.dumps(rec, indent=1))
        return rec
    bad = quality_gate(chs)
    if bad:                                       # held: nothing is built or posted until the gate passes
        rec.update(status="held", why="; ".join(bad))
        rec_p.write_text(json.dumps(rec, indent=1))
        print("weekly long video held: " + rec["why"])
        return rec
    rec["tries"] = rec.get("tries", 0) + 1
    rec_p.write_text(json.dumps(rec, indent=1))
    try:
        sys.path.insert(0, str(ROOT / "shorts"))
        import longform
        if make_video is None:
            sys.path.insert(0, str(ROOT))
            from shorts.daily.claude_inbox import make_video
        work = ROOT / "daily" / f"weekly-{sun}"
        ex = clean_bonus(chs, extras(chs))
        dup = no_repeats(spoken_lines(chs, ex))
        if dup:                                   # never upload a video that says something twice
            raise RuntimeError(f"long video would repeat itself: {dup[0][0][:60]!r} / {dup[0][1][:60]!r}")
        parts = []
        for c in chs:
            spec = json.loads(json.dumps(c["spec"]))
            spec.setdefault("id", Path(c["file"]).stem.split("-", 4)[-1][:40])
            video = make_video(spec, work / c["video_id"])
            fact = ex["bonus"].get(c["video_id"])
            # No fact, no card: the Short already said its answer, so it is never read out again.
            # The card shows the chapter's question as a heading while the narrator reads the new fact.
            parts.append({"title": c["title"], "video": str(video), "card_label": "BONUS FACT",
                          "card_text": c["title"] if fact else "", "card_say": fact or ""})
        title = title_for(chs)
        built = longform.build(parts, ex["intro"], ex["outro"], title, work / "long", tts_say,
                               dict(STYLE, thumb_title=chs[0]["title"]))
        desc = description(chs, built["chapters"], ex["intro"])
        tags = ["science", "science facts", "why", "gus asks why", "compilation"] + \
               [t for c in chs for t in c["spec"].get("tags", []) if "kid" not in str(t).lower()][:8]
        up = longform.upload(yt, built["mp4"], built["thumb"], title, desc, tags, publish_time(now))
        rec.update(status="uploaded", video_id=up["video_id"], title=up["title"], publish_at=up["publish_at"],
                   thumbnail=up["thumbnail"], seconds=built["seconds"], extras=ex["source"],
                   chapters=[{"video_id": c["video_id"], "title": c["title"], "views_then": c["views"],
                              "bonus": ex["bonus"].get(c["video_id"], "")} for c in chs])
        print(f"weekly long video: https://youtube.com/watch?v={up['video_id']} ({built['seconds']} s)")
    except Exception as e:                                        # noqa: BLE001 the Short already posted
        rec.update(status="failed", error=f"{type(e).__name__}: {str(e)[:300]}")
        traceback.print_exc()
    rec_p.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


if __name__ == "__main__":   # dry look: which Shorts would go in this week's video
    s = target_sunday(dt.datetime.now(ET).date())
    print(s, [(c["views"], c["title"]) for c in pick(s)])
