"""Weekly "Why" compilation: a 6-8 minute long video built from the channel's best topics, one theme, each chapter
acted out on its own drawn stage and linked to the next (owner 2026-12-29: "Build the compilation", to earn the
long-form watch hours YouTube's Partner Program asks for, which Shorts views alone are far from).

Why not the week's Shorts stitched together: the Dec 27 long video did that, and the owner called it illogical, "just
a repeat of that shots" (every old Short is the same 4 template shots). So a compilation here is its own film:
  - topics/compilations/<slug>/plan.json: title, intro, outro, chapter files in order;
  - topics/compilations/<slug>/chapters/*.json: one drawn-stage story per chapter ("chapter": true), written on
    the topics that won views, with checked facts and sources. Each chapter's first sentence links it to the one
    before ("Squirting blood is wild. But this next animal..."), so the video reads as one story;
  - a chapter ends on its own last frame (no Short loop back to its first frame, no channel card), so no shot
    is ever shown twice.

Gates, all before anything is uploaded (problems() and review_ok()):
  - code checks: at least MIN_CH chapters, every chapter a drawn stage with a fact and a source, a number in its
    narration, no topic already used in an earlier compilation, no two chapters in a row on the same backdrop,
    no two chapters with the same cast, no spoken line said twice anywhere in the video;
  - the review: at least gates.MIN_REVIEWERS independent reviewers scored this exact plan (plan_hash) at
    gates.PASS (8/10) or more, every line of RUBRIC at gates.ITEM_MIN (7.5) or more;
  - after the build: the finished video is MIN_S to MAX_S long.
The weekly job (topics/weekly.py, Sunday 11 AM ET, free GitHub Actions) builds and posts the first plan that
passes and has not been posted; with none ready it posts nothing.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "topics"
COMP = TOPICS / "compilations"
DONE_LONG = ROOT / "inbox"                 # done-long-<slug>.json: a long video posted on Vijay's yes
WEEKLY = TOPICS / "weekly"
MIN_CH = 5
MIN_S, MAX_S = 360.0, 480.0          # 6 to 8 minutes
RUBRIC = ("hook", "story_links", "clarity", "facts", "visual_variety", "acting_motion", "pacing", "payoff",
          "title_thumbnail")
STYLE_EXTRA = {"intro_label": "GUS ASKS WHY", "intro_list": False, "outro_title": "Which one was the wildest?"}

sys.path.insert(0, str(TOPICS))


def load(d: Path) -> tuple[dict, list[dict]]:
    """The plan, with its intro and outro scenes (plan["_intro"], plan["_outro"]) when it has them, and its chapters."""
    plan = json.loads((d / "plan.json").read_text())
    plan["_slug"] = d.name
    specs = []
    for name in plan["chapters"]:
        s = json.loads((d / "chapters" / name).read_text())
        s.setdefault("id", Path(name).stem)
        specs.append(s)
    for key in ("intro", "outro"):
        f = plan.get(f"{key}_scene")
        if f:
            sc = json.loads((d / f).read_text())
            sc.setdefault("id", key)
            plan[f"_{key}"] = sc
    return plan, specs


def scene_text(plan: dict, key: str) -> str:
    sc = plan.get(f"_{key}")
    return " ".join(sc["lines"]) if sc else plan.get(key, "")


def plan_hash(plan: dict, specs: list[dict]) -> str:
    """What the reviewers scored: the title, intro, outro and every chapter's words and stage. Change any of it and
    it must be reviewed again."""
    blob = {"title": plan.get("title"), "intro": plan.get("intro"), "outro": plan.get("outro"),
            "chapters": [{k: s.get(k) for k in ("title", "lines", "stage", "facts")} for s in specs]}
    for key in ("intro", "outro"):                    # an animated intro/outro scene is part of what was reviewed
        if plan.get(f"_{key}"):
            blob[f"{key}_scene"] = {k: plan[f"_{key}"].get(k) for k in ("lines", "stage")}
    if plan.get("thumb_words"):
        blob["thumb"] = [plan.get("thumb_words"), plan.get("thumb_frames")]
    return hashlib.sha256(json.dumps(blob, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def spoken(plan: dict, specs: list[dict]) -> list[str]:
    intro = plan["_intro"]["lines"] if plan.get("_intro") else [plan.get("intro", "")]
    outro = plan["_outro"]["lines"] if plan.get("_outro") else [plan.get("outro", "")]
    return list(intro) + [str(x) for s in specs for x in s["lines"]] + list(outro)


def _cast(spec: dict) -> frozenset:
    st = spec.get("stage") or {}
    return frozenset(b.get("emoji") for part in st.values() if isinstance(part, dict)
                     for b in part.get("beats", []) if b.get("do") == "enter")


def posted_topics() -> set[str]:
    """Chapter topics already in a posted compilation (their file stems without the number)."""
    out = set()
    for f in WEEKLY.glob("*.json") if WEEKLY.exists() else []:
        r = json.loads(f.read_text())
        if r.get("compilation") and r.get("video_id"):
            out |= {re.sub(r"^\d+-", "", Path(c.get("file", "")).stem) for c in r.get("chapters", [])}
    return out


def posted_slugs() -> set[str]:
    out = {f.name[len("done-long-"):-5] for f in DONE_LONG.glob("done-long-*.json")}   # posted on Vijay's yes
    for f in WEEKLY.glob("*.json") if WEEKLY.exists() else []:
        r = json.loads(f.read_text())
        if r.get("compilation") and r.get("video_id"):
            out.add(r["compilation"])
    return out


def problems(plan: dict, specs: list[dict], used: set[str] | None = None) -> list[str]:
    """Code checks a compilation must pass before it is built (empty list = it may be built)."""
    import weekly
    out = []
    used = posted_topics() if used is None else used
    if len(specs) < MIN_CH:
        out.append(f"only {len(specs)} chapters (needs {MIN_CH})")
    if not plan.get("title") or len(plan["title"]) > 100:
        out.append("title missing or over 100 characters")
    import packaging                         # owner 2026-12-30: title, thumbnail and description must be enticing
    out += packaging.problems(plan.get("title", ""), thumb_words=(plan.get("thumb_hero") or {}).get("words"),
                              long=True)
    for i, s in enumerate(specs, 1):
        name = f"chapter {i} ({s.get('id')})"
        if not s.get("chapter") or not s.get("stage"):
            out.append(f"{name} is not a drawn-stage chapter (needs \"chapter\": true and a \"stage\")")
        if not 3 <= len(s.get("lines", [])) <= 5:
            out.append(f"{name} has {len(s.get('lines', []))} lines (3-5)")
        facts = [f for f in s.get("facts", []) if str(f.get("source", "")).startswith("http") and f.get("claim")]
        if not facts:
            out.append(f"{name} has no checked fact with a source")
        if not re.search(r"\d", " ".join(s.get("lines", []))):
            out.append(f"{name} says no number")
        if re.sub(r"^\d+-", "", str(s.get("id"))) in used:
            out.append(f"{name} was already in a posted compilation")
    if plan.get("film"):                     # one animated film: every scene drawn wide, intro and outro included
        for key in ("intro", "outro"):
            sc = plan.get(f"_{key}")
            if not sc or not sc.get("stage") or not sc.get("wide"):
                out.append(f"the {key} is not a wide drawn scene")
        for i, s in enumerate(specs, 1):
            if not s.get("wide"):
                out.append(f"chapter {i} ({s.get('id')}) is not drawn wide (16:9)")
    themes = [(s.get("stage") or {}).get("theme") for s in specs]
    for i in range(1, len(themes)):
        if themes[i] == themes[i - 1]:
            out.append(f"chapters {i} and {i + 1} share the same backdrop ({themes[i]}): the picture would repeat")
    casts = [_cast(s) for s in specs]
    for i in range(len(casts)):
        for j in range(i + 1, len(casts)):
            if casts[i] and casts[i] == casts[j]:
                out.append(f"chapters {i + 1} and {j + 1} have the same cast")
    import ideas                             # owner 2027-01-02: never a duplicate concept, long videos too
    out += ideas.long_duplicates(plan.get("_slug", ""), plan.get("title", ""), specs)
    dup = weekly.no_repeats(spoken(plan, specs))
    if dup:
        out.append(f"a line is said twice: {dup[0][0][:60]!r} / {dup[0][1][:60]!r}")
    return out


def review_ok(plan: dict, specs: list[dict]) -> tuple[bool, str]:
    import gates
    rv = plan.get("review") or {}
    h = plan_hash(plan, specs)
    if rv.get("hash") != h:
        return False, f"not reviewed in this form (plan hash {h}, review is for {rv.get('hash')})"
    revs = rv.get("reviewers") or {}
    if len(revs) < gates.MIN_REVIEWERS:
        return False, f"{len(revs)} reviewers (needs {gates.MIN_REVIEWERS})"
    for name, r in revs.items():
        if float(r.get("overall", 0)) < gates.PASS:
            return False, f"{name} scored {r.get('overall')} (needs {gates.PASS})"
        items = r.get("items") or {}
        for k in RUBRIC:
            if float(items.get(k, 0)) < gates.ITEM_MIN:
                return False, f"{name}: {k} {items.get(k)} (every line needs {gates.ITEM_MIN})"
    return True, ""


def next_ready() -> tuple[Path, dict, list[dict]] | None:
    """The first compilation that is not posted and passes every gate."""
    done = posted_slugs()
    for d in sorted(p for p in COMP.iterdir() if (p / "plan.json").exists()) if COMP.exists() else []:
        plan, specs = load(d)
        slug = plan.get("slug", d.name)
        if slug in done:
            continue
        bad = problems(plan, specs)
        ok, why = review_ok(plan, specs)
        if bad or not ok:
            print(f"compilation {slug} not ready: " + "; ".join(bad + ([why] if why else [])))
            continue
        return d, plan, specs
    return None


def description(plan: dict, specs: list[dict], marks: list[tuple[int, str]]) -> str:
    import longform
    src = []
    for s in specs:
        for f in s.get("facts", []):
            u = f.get("source", "")
            if u.startswith("http") and u not in src:
                src.append(u)
    top = "\n".join(plan["hook_lines"]) if plan.get("hook_lines") else scene_text(plan, "intro")
    end = plan.get("sign_off", "A new why every week on Gus Asks Why.")
    return (f"{top}\n\n{longform.chapter_lines(marks)}\n\n{end}\n\nSources:\n" + "\n".join(src) +
            "\n\n#Science #Animals #GusAsksWhy")


def build(d: Path, plan: dict, specs: list[dict], work: Path, make_video, say, style: dict) -> dict:
    """Render every chapter (free, code-drawn) and join them into the long video. Raises if any check fails."""
    import longform
    if plan.get("film"):                  # one animated film: intro, chapters and outro are all drawn wide scenes
        scenes, vids = [], {}
        for key, title in (("intro", "Intro"),):
            sc = json.loads(json.dumps(plan["_intro"]))
            scenes.append({"title": title, "video": str(make_video(sc, work / "intro"))})
        for s in specs:
            spec = json.loads(json.dumps(s))
            vids[s["id"]] = make_video(spec, work / spec["id"])
            hero = next((b["emoji"] for b in (s.get("stage", {}).get("hook") or {}).get("beats", [])
                         if b.get("do") == "enter"), None)
            scenes.append({"title": s["title"], "video": str(vids[s["id"]]), "hero": hero})
        sc = json.loads(json.dumps(plan["_outro"]))
        scenes.append({"title": plan.get("outro_title", "Recap"), "video": str(make_video(sc, work / "outro"))})
        frames = [(Path(vids[f[0]]), *f[1:]) for f in plan.get("thumb_frames", []) if f[0] in vids]
        built = longform.film(scenes, work / "long", frames, plan.get("thumb_words", plan["title"]), style,
                               stings=plan.get("stings", False))
        th = plan.get("thumb_hero")         # owner 2026-12-29: a drawn hero thumbnail, not a frame collage
        if th:
            built["thumb"] = str(longform.hero_thumb(work / "long" / "thumb.png", th["words"], th["hero"], th.get("foe"),
                                                     jet=th.get("jet")))
        if not MIN_S <= built["seconds"] <= MAX_S:
            raise RuntimeError(f"compilation is {built['seconds']} s long (needs {MIN_S:.0f}-{MAX_S:.0f})")
        return built
    parts = []
    recap = plan.get("recap") or []
    for i, s in enumerate(specs):
        spec = json.loads(json.dumps(s))
        video = make_video(spec, work / spec["id"])
        parts.append({"title": s["title"], "video": str(video), "recap": recap[i] if i < len(recap) else s["title"]})
    extra = dict(STYLE_EXTRA, **({"outro_title": plan["outro_title"]} if plan.get("outro_title") else {}))
    built = longform.build(parts, plan["intro"], plan["outro"], plan["title"], work / "long", say,
                           dict(style, **extra, thumb_title=plan.get("thumb_title", plan["title"])))
    if not MIN_S <= built["seconds"] <= MAX_S:
        raise RuntimeError(f"compilation is {built['seconds']} s long (needs {MIN_S:.0f}-{MAX_S:.0f})")
    return built


def run(yt, rec: dict, ready: tuple[Path, dict, list[dict]], publish_at: str | None, make_video, say, style: dict,
        work: Path) -> dict:
    """Build, check and upload one compilation; returns the week's record (status uploaded, or failed with why)."""
    import longform
    d, plan, specs = ready
    built = build(d, plan, specs, work, make_video, say, style)
    desc = description(plan, specs, built["chapters"])
    import packaging
    bad = packaging.description_problems(desc, long=True)
    if bad:
        raise SystemExit("PACKAGING GATE FAILED: " + "; ".join(bad))
    up = longform.upload(yt, built["mp4"], built["thumb"], plan["title"], desc, plan.get("tags", []), publish_at)
    rec.update(status="uploaded", compilation=plan.get("slug", d.name), video_id=up["video_id"], title=up["title"],
               publish_at=up["publish_at"], thumbnail=up["thumbnail"], seconds=built["seconds"],
               chapters=[{"file": n, "title": s["title"]} for n, s in zip(plan["chapters"], specs)])
    print(f"weekly compilation: https://youtube.com/watch?v={up['video_id']} ({built['seconds']} s)")
    return rec


if __name__ == "__main__":     # python topics/compilation.py: what each plan still needs
    for dd in sorted(COMP.iterdir()):
        if (dd / "plan.json").exists():
            p, ss = load(dd)
            ok_, why_ = review_ok(p, ss)
            print(dd.name, plan_hash(p, ss), problems(p, ss) or "code checks ok", "review ok" if ok_ else why_)
