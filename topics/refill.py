"""Keep the topic queue stocked with new scripts, no human and no Claude (owner 2026-12-16).

Every day: pull views and retention (topics/stats.py), rank subjects by views x retention
(topics/rank.py), set aside queued scripts of losing subjects while 10+ others are left, and when
topics/queue/ holds fewer than 10 scripts (or --min, if higher) ask a cheap Gemini text model for new
scripts: more of the winning subjects, none of the losing ones, one each of the untested ones, have a second Gemini call fact-check each one,
then keep only scripts that pass the fact check, the excitement gate and the topic gate.
Kept topics are added to topic_bank.json 'approved' and appended to the queue in rank order.
Never blocks the day's Shorts: any failure just prints and exits 0.

Usage: python topics/refill.py [--min 8] [--make 6]   (the queue floor is never below 10)
Cost: two short text calls per batch, well under 1 cent."""
import argparse, json, os, re, sys, types
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
API = "https://generativelanguage.googleapis.com/v1beta"
TEXT_MODELS = ["gemini-flash-latest", "gemini-flash-lite-latest", "gemini-2.5-flash-lite",
               "gemini-2.0-flash"]   # text only; any other listed flash text model is tried after these
# Still listed by the models API but 404 on generateContent: never tried (run 52811998079 lost a review call on it).
RETIRED = {"gemini-2.5-flash"}
FAMILIES = [  # owner 2026-12-17: "Everything can be there" - rotate all of these
    "weird animal defenses: a real animal's strange way to attack, escape or defend itself (like an electric eel's shock or a skunk's spray)",
    "animals: a real, surprising animal trick or body part (like a beetle that sprays boiling spray)",
    "space: the Moon, planets, Sun or stars (like why we always see the same side of the Moon)",
    "food: why a food is the way it is (like why honey never goes bad, why bread has holes)",
    "body: why your own body does something odd (like why you can't tickle yourself)",
    "history: where a habit, word or rule came from (like why we say hello on the phone)",
    "inventions: how something was invented, often by accident (like Velcro from burrs on a dog)",
    "places: an amazing real place and why it is like that (like a pink lake, a giant crystal cave)",
    "everyday things: the hidden reason behind an object everyone sees daily (like why school buses are yellow)",
    "ships: boats, the sea and sailing (like why a steel ship floats)",
    "what if: a big imaginary change answered with real science (like what if Earth stopped spinning)",
]


def key():
    sec = json.loads(os.environ.get("ALL_SECRETS", "{}"))
    k = (sec.get("GEMINI_API_KEY") or ((sec.get("GEMINI_API_KEYS") or "").replace(",", " ").split() or [""])[0]).replace("\ufeff", "").strip()
    if not k:
        raise RuntimeError("no GEMINI_API_KEY")
    return k


_TEXT_CANDIDATES: list = []   # text models this key lists, best first (filled by pick_model)


def _ask_one(k, model, prompt):
    r = requests.post(f"{API}/models/{model}:generateContent", headers={"x-goog-api-key": k}, timeout=120,
                      json={"contents": [{"parts": [{"text": prompt}]}],
                            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9}})
    r.raise_for_status()
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])


def ask(k, model, prompt):
    """One TEXT call (never a picture model). If a listed model is retired (404 on generateContent, as
    gemini-2.5-flash was on 2026-12-22), move on to the next text model this key lists. A transient
    overload (429/5xx, e.g. gemini-flash-latest 503 on 2027-01-01, which emptied the queue and lost
    both slots) also moves to the next model, with one slower second pass over all of them."""
    import time
    tried, last = [], None
    models = [model] + [x for x in _TEXT_CANDIDATES if x != model]
    for pause in (0, 20):
        if pause:
            print(f"every text model busy, waiting {pause}s and trying again")
            time.sleep(pause)
        for m in models:
            try:
                return _ask_one(k, m, prompt)
            except requests.HTTPError as e:
                last = e; tried.append(m)
                code = e.response.status_code if e.response is not None else None
                if code not in (400, 403, 404, 429, 500, 502, 503, 504):
                    raise
                print(f"text model {m} not usable ({code}), trying the next one")
            except requests.RequestException as e:   # timeout / connection reset: same treatment
                last = e; tried.append(m)
                print(f"text model {m} unreachable ({e}), trying the next one")
    raise RuntimeError(f"no usable text model (tried {tried}): {last}")


def pick_model(k):
    r = requests.get(f"{API}/models", headers={"x-goog-api-key": k}, params={"pageSize": 1000}, timeout=30)
    r.raise_for_status()
    have = [m["name"].split("/")[-1] for m in r.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])]
    text = [m for m in have if re.match(r"gemini-.*flash", m) and m not in RETIRED
            and not re.search(r"image|tts|audio|live|embed|vision|exp|thinking", m)]
    ordered = [m for m in TEXT_MODELS if m in text] + sorted((m for m in text if m not in TEXT_MODELS), reverse=True)
    if not ordered:
        raise RuntimeError(f"no text model among {TEXT_MODELS} or any listed flash model")
    _TEXT_CANDIDATES[:] = ordered
    return ordered[0]


def gates():
    for m in ("numpy", "soundfile"):   # stub only when truly missing: an empty stub poisons the
        try:                           # storyboard import later in this process (2027-01-01 run 67:
            __import__(m)              # "module 'numpy' has no attribute 'array'")
        except ImportError:
            sys.modules.setdefault(m, types.ModuleType(m))
    sys.path.insert(0, str(ROOT))
    from shorts.daily import claude_inbox as ci
    return ci.excitement_gate, ci.topic_gate, ci.answer_gate


FLOOR = 10   # owner 2026-12-18: keep 8-10+ scripts queued


def plan(n: int, weights: dict, scores: dict | None = None) -> dict:
    """Split n new scripts over subjects by weight (winners 3, testing 1, losers 0).

    Winners come first and get about 3x the share; the rest of the batch goes one each to untested
    subjects, then to tested ones with the best score."""
    scores = scores or {}
    live = {s: w for s, w in weights.items() if w > 0}
    out = {s: 0 for s in live}
    for _ in range(n):
        s = max(live, key=lambda s: (live[s] / (out[s] + 1), out[s] == 0,
                                     scores.get(s) is None, scores.get(s) or 0))
        out[s] += 1
    return {s: c for s, c in sorted(out.items(), key=lambda kv: -kv[1]) if c}


def set_aside_losers(weights: dict, floor: int = FLOOR) -> None:
    """Move queued scripts of losing subjects to topics/reserve/setaside-*.json while 10+ others stay
    queued; bring them back if the subject stops losing. Nothing is deleted."""
    q, r = ROOT / "topics" / "queue", ROOT / "topics" / "reserve"
    q.mkdir(parents=True, exist_ok=True)   # git drops the empty queue dir once the last script posts
    r.mkdir(exist_ok=True)
    sys.path.insert(0, str(ROOT / "topics"))
    import rank

    def subj(p):
        d = json.loads(p.read_text())
        return rank.refine((d.get("subject") or "other").strip().lower(), d.get("title", ""))
    for p in sorted(r.glob("setaside-*.json")):
        if weights.get(subj(p), 1) > 0:
            p.rename(q / f"99-{p.name[len('setaside-'):]}"); print(f"back in queue: {p.name}")
    have = sorted(q.glob("*.json"))
    for p in reversed(have):
        if len(list(q.glob("*.json"))) <= floor:
            break
        if json.loads(p.read_text()).get("pinned"):
            continue                                   # a Short being reworked on the owner's word stays queued
        sj = subj(p)
        if weights.get(sj, 1) == 0:
            name = re.sub(r"^\d+[a-z]?-", "", p.name)
            p.rename(r / f"setaside-{name}"); print(f"set aside (losing subject {sj}): {name}")


def promote_reserve(need=6):
    """Last resort so a slot is never lost to an empty queue (2027-01-01: Gemini 503 in refill,
    queue 0, both slots skipped). When fewer than 4 scripts are queued after refill, bring back
    set-aside scripts first (they passed every gate when queued; only their subject was losing,
    or a broken storyboard step set them aside), then plain reserve scripts. Dead stay dead."""
    q, r = ROOT / "topics" / "queue", ROOT / "topics" / "reserve"
    q.mkdir(parents=True, exist_ok=True)
    if len(list(q.glob("*.json"))) >= 4 or not r.exists():
        return
    pool = sorted(r.glob("setaside-*.json")) + [p for p in sorted(r.glob("*.json"))
                                                if not p.name.startswith(("dead-", "setaside-"))]
    def _viable(p):   # old reserve scripts without facts/story can never pass (2027-01-01 run 73)
        try:
            d = json.loads(p.read_text())
        except Exception:
            return False
        return bool(isinstance(d.get("story"), dict) and any(
            isinstance(f, dict) and str(f.get("source", "")).startswith("http") for f in d.get("facts") or []))
    pool = [p for p in pool if _viable(p)]
    for p in pool:
        if len(list(q.glob("*.json"))) >= need:
            break
        name = p.name[len("setaside-"):] if p.name.startswith("setaside-") else p.name
        p.rename(q / f"98-{name}")
        print(f"reserve promoted to queue (refill left it empty): {name}")


def run(minimum, make, retry=True):
    q = ROOT / "topics" / "queue"
    q.mkdir(parents=True, exist_ok=True)
    minimum = max(minimum, FLOOR)
    have = sorted(q.glob("*.json"))
    if len(have) >= minimum:          # dead scripts were moved out first (autopilot.prune), so these can all still post
        print(f"queue has {len(have)} scripts, no refill"); return
    bank_p = ROOT / "topics" / "topic_bank.json"
    bank = json.loads(bank_p.read_text())
    used = [t["id"] for t in bank["approved"]] + bank["blocked"]
    k = key(); model = pick_model(k)
    sys.path.insert(0, str(ROOT / "topics"))
    import rank
    want = plan(make + 4, rank.weights(), rank.scores())
    fam = {f.split(":")[0]: f for f in FAMILIES}
    for s in want:   # a subject rank.py names but FAMILIES lacks never stops the refill (run 52811998079: KeyError)
        fam.setdefault(s, f"{s}: a surprising, true and checkable fact about {s}")
    try:   # a style the next test needs (topics/experiments.py), so the queue has a script for it
        import experiments
        hint = experiments.writer_hint()
        hint = hint + "\n" if hint else ""
    except Exception:
        hint = ""
    for mod in ("learn", "factfinder"):   # what our numbers reward (topics/learn.py), checked facts (topics/factfinder.py)
        try:
            extra = __import__(mod).writer_hint()
            hint += extra + "\n" if extra else ""
        except Exception as e:                                 # noqa: BLE001
            print(f"{mod} hint skipped: {e}")
    prompt = f"""You write 20-second YouTube Shorts scripts for a general audience of curious teens and adults, channel "Gus Asks Why" (not a kids channel).
Write {sum(want.values())} NEW scripts, exactly this many per subject (subjects ranked by what our viewers watch longest and most):
{chr(10).join(f'- {c} x {fam[s]}' for s, c in want.items())}
{hint}Every fact must be true and widely accepted science. No made-up numbers. Family-friendly: no graphic death or gore.
Do NOT use any of these topics or anything close to them: {', '.join(used)}.
Each script has 3 to 5 short spoken lines (each under 25 words), plain spoken words, no puns or filler (owner 2026-12-28 rubric, topics/RUBRIC.md):
 line 1: the set-up and hook: NAME the character (the animal or thing) with one checked trait, and ask the question the Short answers (a "?"); it MUST contain a concrete number in digits (like 3, 40, 1,000), and that exact number in digits must also appear inside one of your "facts" claims — a script whose number is not in a fact claim is rejected unread (2027-01-01: every queued script died on this); never start with "Do you know"; never "this fish", say its name
 then: HOW it works, the actual mechanism, in plain words a 10-year-old follows ("How? It ...")
 then: a twist line that starts with "But" or "Here's the trick" so the reveal lands
 last: the payoff that states the answer plainly (for a "why" question say the reason with "because" or "so"); no "Now you know", no outro
 Every number must be true and come from a source you list in "facts".
 Never dodge: never say scientists don't know or still argue. Pick topics with a clear answer.
 Gross things (poop, pee, vomit, blood, guts, slime) stay out of captions; the picture shows them only as a tiny cute icon.
Before writing, follow every item of this list (the fixes our reviewers keep asking for):
{(ROOT / "topics" / "COMMON_FIXES.md").read_text()}
Return JSON: {{"scripts":[{{"id":"short-kebab-case-id","title":"a direct Why/How question of at most 55 characters (count them; over 60 is rejected unread) naming the one odd thing, like the 1K+ Shorts: Why do wombats poop in cubes? / How do Death Valley rocks move by themselves? Never start with Do you know",
"subject":"one of: {', '.join(want)}","why_views":"one line why viewers will watch","lines":["...","...","..."],
"facts":[{{"claim":"the number or mechanism, as the source says it","source":"https URL of a reliable page that says it"}}],
"story":{{"setup":0,"problem":0,"build_up":[1],"key_action":2,"reveal":2,"number":0,"payoff":2,"loop":true}} (line numbers from 0 that carry each beat of the story template, topics/flow.py story_ok; payoff is the last line; number is a line with the number in digits),
"captions":["max 5 words","max 5 words","max 5 words"]}}]}}"""
    _got = ask(k, model, prompt)   # a model sometimes returns a bare list (2027-01-01 run 73 refill died on it)
    got = _got if isinstance(_got, list) else _got.get("scripts", []) if isinstance(_got, dict) else []
    check = ask(k, model, "You are a strict science fact-checker for a general-audience science channel. For each script, "
                "say ok=false if ANY claim is false, exaggerated, or not well established, or if the script does not "
                "clearly answer its own question. Return JSON "
                '{"results":[{"id":"...","ok":true,"problem":""}]}\n' + json.dumps(got))
    _res = check if isinstance(check, list) else check.get("results", []) if isinstance(check, dict) else []
    ok = {r["id"] for r in _res if isinstance(r, dict) and r.get("ok") and r.get("id")}
    egate, tgate, agate = gates()
    sys.path.insert(0, str(ROOT / "topics"))
    from ideas import duplicate_of, made, topic_of
    known = made() + [{"topic": topic_of(p.name), "title": json.loads(p.read_text()).get("title", ""),
                       "status": "queued", "date": "", "video_id": "", "redo": ""}
                      for d in ("queue", "reserve") for p in sorted((ROOT / "topics" / d).glob("*.json"))]
    n = len(have); added = []
    for s in got:
        sid = re.sub(r"[^a-z0-9-]", "", s.get("id", "").lower())[:40]
        if len(added) >= make or not sid or sid not in ok or sid in used or not 3 <= len(s.get("lines", [])) <= 5:
            continue
        why = duplicate_of(sid, s.get("title", ""), known, spec=s)
        if not why:
            try:   # a pattern our own results block (topics/learn.py)
                import learn
                why = learn.refuse(dict(s, lines=s.get("lines") or []))
            except Exception:                                  # noqa: BLE001
                why = ""
        if why:
            print(f"dropped {sid}: {why}"); continue
        spec = {"title": s["title"], "description": s["title"] + "\nNew why, every day. #Shorts #ScienceFacts",
                "tags": ["why", "science facts", s.get("subject", "")[:20]], "lines": s["lines"],
                "subject": s.get("subject", "other"), "why_views": s.get("why_views", ""),
                "facts": [f for f in s.get("facts") or [] if isinstance(f, dict)],
                "story": s.get("story") if isinstance(s.get("story"), dict) else {},
                "scenes": [{"file": f"scene{j+1}.mp4", "seconds": 7, "caption": c[:40]}
                           for j, c in enumerate((s.get("captions") or ["", "", ""])[:3])]}
        # flow stage checks the storyboard step silently skips on (2027-01-01 run 72): catch them here, loudly
        digits = set(re.findall(r"\d[\d,.]*", " ".join(spec["lines"])))
        claim_digits = set(re.findall(r"\d[\d,.]*", " ".join(f.get("claim", "") for f in spec["facts"])))
        if len(spec["title"]) > 60:
            print(f"dropped {sid}: title {len(spec['title'])} chars (max 60)"); continue
        if digits and not digits & claim_digits:
            print(f"dropped {sid}: number {sorted(digits)} not in any fact claim {sorted(claim_digits)}"); continue
        bank["approved"].append({"id": sid, "pattern": s.get("subject", ""), "why": s.get("why_views", ""), "by": "refill"})
        bank_p.write_text(json.dumps(bank, indent=1) + "\n")   # topic gate reads the file: 2027-01-01 every 10/10 script died here
        try:
            egate(spec); agate(spec); tgate(dict(spec, id=sid + "-x"))
            from winner import problems
            if problems(spec):
                raise SystemExit("WINNER GATE: " + "; ".join(problems(spec)))
        except SystemExit as e:
            bank["approved"].pop(); bank_p.write_text(json.dumps(bank, indent=1) + "\n")
            print(f"dropped {sid}: {e}"); continue
        n += 1
        (q / f"{n:02d}-{sid}.json").write_text(json.dumps(spec, indent=1))
        added.append(sid); used.append(sid)
        known.append({"topic": sid, "title": s["title"], "status": "queued", "date": "", "video_id": "", "redo": ""})
    bank_p.write_text(json.dumps(bank, indent=1) + "\n")
    print(f"refill plan {want}")
    print(f"refill with {model}: {len(got)} written, {len(ok)} passed fact check, added {added}")
    if not added and retry:   # a batch where every script was a copy or failed a check: one more batch, still free
        print("refill added nothing: writing one more batch")
        run(minimum, make, retry=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--min", type=int, default=8); ap.add_argument("--make", type=int, default=6)
    a = ap.parse_args()
    import time
    RUN_START = time.time()
    sys.path.insert(0, str(ROOT / "topics"))
    try:  # 1. fresh views and retention for every Short (free YouTube APIs)
        import stats
        stats.main()
    except (Exception, SystemExit) as e:
        print(f"stats skipped: {e}")
    try:  # flow stage 8: does the script scorer's prediction match real views? (free, topics/scorer_check.py)
        import scorer_check
        scorer_check.main()
    except (Exception, SystemExit) as e:
        print(f"scorer check skipped: {e}")
    try:  # what the channel's numbers teach: stalls, drop-offs, patterns viewers reward or skip (topics/learn.py)
        import learn
        learn.main()
    except (Exception, SystemExit) as e:
        print(f"learning skipped: {e}")
    try:  # checked surprising facts from open encyclopedias for the writer (topics/factfinder.py)
        import factfinder
        factfinder.run()
    except (Exception, SystemExit) as e:
        print(f"fact finder skipped: {e}")
    try:  # dead scripts out of the queue, so the writer refills when few can still post (topics/autopilot.py)
        import autopilot
        autopilot.prune()
    except (Exception, SystemExit) as e:
        print(f"prune skipped: {e}")
    try:  # 2. rank subjects by views x retention, set aside queued scripts of losing subjects
        import rank
        rank.main()
        set_aside_losers(rank.weights())
    except (Exception, SystemExit) as e:
        print(f"ranking skipped: {e}")
    try:  # 3. write new scripts when fewer than 10 are queued: more winners, no losers
        run(a.min, a.make)
    except (Exception, SystemExit) as e:  # never block the day's Shorts
        print(f"refill skipped: {e}")
    try:  # never-fail reserve bank: >=10 ready, duplicate-checked seeds (run 76)
        import reserve_bank
        reserve_bank.ensure()
    except (Exception, SystemExit) as e:
        print(f"reserve bank skipped: {e}")
    try:  # an empty queue after refill must not lose the day: reserve scripts fill in
        promote_reserve()
    except (Exception, SystemExit) as e:
        print(f"reserve promotion skipped: {e}")
    try:  # free code-drawn style: every queued script gets a checked draw plan (one Gemini text call)
        import add_draw
        add_draw.main()
    except (Exception, SystemExit) as e:
        print(f"draw plans skipped: {e}")
    try:  # flow step 4: Gemini writes each new script's drawn, acted-out storyboard; the render's layout check must pass
        import autopilot
        autopilot.add_stages()
    except (Exception, SystemExit) as e:
        print(f"storyboards skipped: {e}")
    try:  # flow stages 1-4: free reviewers (GPT-4.1, Gemini) score queued scripts, 0 Claude tokens (topics/ai_review.py)
        import ai_review
        ai_review.run()
    except (Exception, SystemExit) as e:
        print(f"free review skipped: {e}")
    try:  # flow step 6: render what passed the script review, free Gemini video review of its keyframes, days ready
        import autopilot
        autopilot.after_review(RUN_START)
    except (Exception, SystemExit) as e:
        print(f"review renders skipped: {e}")
    try:  # subjects take turns, winners more often (free)
        import rotate
        rotate.main()
    except (Exception, SystemExit) as e:
        print(f"rotate skipped: {e}")
    try:  # every factor tested on its own: pick the next two Shorts' arms, view-drop alarm (topics/experiments.py)
        import experiments
        experiments.main()
    except (Exception, SystemExit) as e:
        print(f"experiments skipped: {e}")
    try:  # new ideas go into the database as queued
        import build_db
        build_db.main()
    except (Exception, SystemExit) as e:
        print(f"database not updated: {e}")
    try:  # heartbeat, health score with its fixes, revenue progress (topics/health.py)
        import health
        health.main()
    except (Exception, SystemExit) as e:
        print(f"health check skipped: {e}")
    try:  # road to the Partner Program: thresholds, 90-day views, projected date (topics/MONETIZATION.md)
        import monetization
        monetization.main()
    except (Exception, SystemExit) as e:
        print(f"monetization tracker skipped: {e}")
