"""Buffer audit + backfill for Gus Asks Why (owner 2027-01-01: existing videos never crossposted;
owner 2027-01-02: "Why Instagram did not post ... Old videos now even one").

  python shorts/buffer_backfill.py --audit        list connected Buffer channels per token, post nothing
  python shorts/buffer_backfill.py --limit 2      crosspost the best public Shorts not yet on Gus's Instagram

Runs by itself: crosspost.main() calls backfill() after every new Short, so the back catalogue drains at
crosspost.BACKFILL_PER_DAY a day (Instagram cap crosspost.MAX_REELS_PER_DAY in total), most-viewed first.
One copy per idea: only Shorts that are public on YouTube (the dedupe job sets repeats private) and no long films.
Dedup is inbox/buffer_posted.json (video_id:channel_id), written by crosspost.buffer_post.
The mp4 comes from the public crosspost-media release; an old Short not there is fetched from YouTube once
(yt-dlp) and hosted there. A Short whose video can't be had is remembered in inbox/instagram_posted.json
(no_video) and retried after a week. Never prints token values.
"""
from __future__ import annotations
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
os.environ["CROSSPOST_ENABLED"] = "1"
import crosspost

ROOT = Path(__file__).resolve().parents[1]
MAX_SHORT_SECONDS = 180          # a Reel; the 6-8 minute films are not backfilled as Reels
NO_VIDEO_RETRY_DAYS = 7
SKIP_IDS = {"TCNaS3OJams"}       # duplicate eel, set private


def audit(sec):
    toks = crosspost.buffer_tokens(sec)
    if not toks:
        print("no Buffer token secret set (checked " + ", ".join(crosspost.BUFFER_KEYS)
              + " and any BUFFER*_TOKEN); create a Buffer API key and add it as a repo secret")
    gus = 0
    for k, tok in toks:
        hdr = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
        try:
            orgs = crosspost._gql(hdr, "{ account { organizations { id } } }")["account"]["organizations"]
            for org in orgs:
                chs = crosspost._gql(hdr, "query($orgId: OrganizationId!){ channels(input:{organizationId:$orgId}){ id service name } }",
                                     {"orgId": org["id"]})["channels"]
                for c in chs:
                    ok = crosspost.is_gus_channel(c.get("name"))
                    gus += ok
                    print(f"{k}: {c.get('service')} '{c.get('name')}' [{'GUS - will post' if ok else 'SKIP - not Gus (brand separation)'}]")
                if not chs: print(f"{k}: no channels connected")
            print(f"{k}: instagram posts carry metadata {crosspost.buffer_metadata(hdr, 'instagram')}")
        except Exception as e:
            print(f"{k}: FAILED {e}  (token dead or channel needs re-authorize in Buffer)")
    if not gus:
        print("ACTION NEEDED: no Buffer key here reaches a Gus channel; on the PC run python shorts/set_buffer_gus_secret.py")


def load_stats() -> dict:
    return json.loads((ROOT / "topics" / "stats.json").read_text(encoding="utf-8"))


def candidates(stats: dict, buffer_state: dict) -> list[tuple[str, dict]]:
    """Public Shorts not yet on a Gus Instagram channel, most-viewed first."""
    on_ig = {k.split(":")[0] for k, v in buffer_state.items() if (v or {}).get("service") == "instagram"}
    out = []
    for vid, v in (stats.get("videos") or {}).items():
        if vid in SKIP_IDS or vid in on_ig or v.get("privacy") != "public":
            continue
        if (v.get("duration_s") or 0) > MAX_SHORT_SECONDS:
            continue
        out.append((vid, v))
    out.sort(key=lambda p: (p[1].get("views") or 0, p[1].get("published") or ""), reverse=True)
    return out


def release_video_url(sec, vid):
    """Find this Short's mp4 on the public crosspost-media release (asset named <video_id>-...)."""
    import requests
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    tok = sec.get("github_token") or sec.get("GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
    if not (repo and tok):
        return ""
    try:
        r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/{crosspost.RELEASE_TAG}",
                         headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        for a in (r.json().get("assets") or []):
            if a.get("name", "").startswith(vid + "-"):
                return a.get("browser_download_url", "")
    except Exception as e:
        print(f"release lookup {vid} failed: {e}")
    return ""


def youtube_mp4(vid: str, out_dir: Path) -> Path | None:
    """Fetch our own public Short from YouTube (yt-dlp). Returns the file or None."""
    try:
        import yt_dlp  # noqa: F401
    except Exception:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "yt-dlp"], check=False, timeout=300)
    dest = out_dir / f"{vid}.mp4"
    try:
        subprocess.run([sys.executable, "-m", "yt_dlp", "-q", "--no-warnings",
                        "-f", "b[ext=mp4]/bv*[ext=mp4]+ba[ext=m4a]/b", "--merge-output-format", "mp4",
                        "-o", str(dest), f"https://www.youtube.com/shorts/{vid}"],
                       check=True, timeout=300, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        tail = (e.stderr or "").strip().splitlines()[-1:] or [str(e)]
        print(f"backfill {vid}: YouTube download refused ({tail[0][:200]})")
        return None
    except Exception as e:
        print(f"backfill {vid}: YouTube download failed ({e})")
        return None
    return dest if dest.exists() and dest.stat().st_size > 0 else None


def video_url_for(sec, vid) -> str:
    url = release_video_url(sec, vid)
    if url:
        return url
    with tempfile.TemporaryDirectory() as d:
        f = youtube_mp4(vid, Path(d))
        if f:
            return crosspost.public_video_url(sec, f, vid)
    return ""


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _load_buffer_state() -> dict:
    if crosspost.BUFFER_STATE.exists():
        try:
            return json.loads(crosspost.BUFFER_STATE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def backfill(sec, limit: int | None = None) -> int:
    """Post up to `limit` (default: what is left of today's BACKFILL_PER_DAY) old Shorts. Returns how many."""
    ig = crosspost.load_state()
    used = ig.get("backfill_counts", {}).get(_today(), 0)
    left = (crosspost.BACKFILL_PER_DAY - used) if limit is None else limit
    if left <= 0:
        print(f"backfill: today's {crosspost.BACKFILL_PER_DAY} old Shorts already sent")
        return 0
    try:   # this run already saw that no Buffer key reaches a Gus channel: don't fetch videos for nothing
        h = json.loads(crosspost.HEALTH_FILE.read_text(encoding="utf-8"))
        if (h.get("date") == _today() and not h.get("gus_channels")
                and h.get("keys_checked") == [k for k, _ in crosspost.buffer_tokens(sec)]):
            print("backfill skipped: no Buffer key reaches a Gus channel (see crosspost ACTION NEEDED)")
            return 0
    except Exception:
        pass
    no_video = ig.get("no_video", {})
    done = tries = 0
    for vid, v in candidates(load_stats(), _load_buffer_state()):
        if done >= left or tries >= left + 3:
            break
        last = no_video.get(vid)
        if last and (time.time() - time.mktime(time.strptime(last, "%Y-%m-%d"))) < NO_VIDEO_RETRY_DAYS * 86400:
            continue
        tries += 1
        url = video_url_for(sec, vid)
        if not url:
            ig = crosspost.load_state()
            ig.setdefault("no_video", {})[vid] = _today()
            crosspost.save_state(ig)
            print(f"backfill {vid}: no video file could be had; retry after {NO_VIDEO_RETRY_DAYS} days")
            continue
        rec = {"video_id": vid, "title": v.get("title", ""), "privacy": "public", "video_url": url}
        out = crosspost.buffer_post(sec, rec, crosspost.caption(rec))
        print(f"backfill {vid} '{v.get('title')}': {sorted(out) or 'nothing new (dedup/skip)'}")
        if out:
            done += 1
            ig = crosspost.load_state()
            counts = ig.setdefault("backfill_counts", {})
            counts[_today()] = counts.get(_today(), 0) + 1
            crosspost.save_state(ig)
    print(f"backfilled {done} video(s)")
    return done


def main(argv):
    sec = crosspost.secrets()
    if "--audit" in argv:
        audit(sec); return 0
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
    backfill(sec, limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
