"""Buffer audit + backfill for Gus Asks Why (owner 2027-01-01: existing videos never crossposted).

  python shorts/buffer_backfill.py --audit        list connected Buffer channels per token, post nothing
  python shorts/buffer_backfill.py --limit 5      crosspost newest public Shorts not yet in inbox/buffer_posted.json

Dedup is inbox/buffer_posted.json (video_id:channel_id), written by crosspost.buffer_post.
Video-only channels (Instagram/TikTok) need a public mp4 link; without one they are skipped and
logged, text channels (X/Threads/Facebook/Pinterest/LinkedIn) get title + YouTube link + thumbnail.
Run in GitHub Actions (ALL_SECRETS holds the Buffer tokens); never prints token values.
"""
from __future__ import annotations
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
os.environ["CROSSPOST_ENABLED"] = "1"
import crosspost

ROOT = Path(__file__).resolve().parents[1]

def audit(sec):
    toks = crosspost.buffer_tokens(sec)
    if not toks:
        print("no Buffer token secret set (checked " + ", ".join(crosspost.BUFFER_KEYS)
              + " and any BUFFER*_TOKEN); create a Buffer API key and add it as a repo secret")
    for k, tok in toks:
        hdr = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
        try:
            orgs = crosspost._gql(hdr, "{ account { organizations { id } } }")["account"]["organizations"]
            for org in orgs:
                chs = crosspost._gql(hdr, "query($orgId: OrganizationId!){ channels(input:{organizationId:$orgId}){ id service name } }",
                                     {"orgId": org["id"]})["channels"]
                for c in chs:
                    tag = "GUS - will post" if crosspost.is_gus_channel(c.get("name")) else "SKIP - not Gus (brand separation)"
                    print(f"{k}: {c.get('service')} '{c.get('name')}' [{tag}]")
                if not chs: print(f"{k}: no channels connected")
        except Exception as e:
            print(f"{k}: FAILED {e}  (token dead or channel needs re-authorize in Buffer)")

def release_video_url(sec, vid):
    """Find this Short's mp4 on the public crosspost-media release (asset named <video_id>-...)."""
    import requests
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    tok = sec.get("github_token") or sec.get("GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
    if not (repo and tok):
        return ""
    try:
        r = requests.get(f"https://api.github.com/repos/{repo}/releases/tags/crosspost-media",
                         headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        for a in (r.json().get("assets") or []):
            if a.get("name", "").startswith(vid + "-"):
                return a.get("browser_download_url", "")
    except Exception as e:
        print(f"release lookup {vid} failed: {e}")
    print(f"backfill {vid}: no mp4 on release; Instagram/TikTok will skip (text channels still post)")
    return ""

def main(argv):
    sec = crosspost.secrets()
    if "--audit" in argv:
        audit(sec); return 0
    limit = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else 5
    stats = json.loads((ROOT / "topics" / "stats.json").read_text())
    vids = [(v.get("published", ""), vid, v) for vid, v in stats.get("videos", {}).items()
            if v.get("privacy") == "public" and vid != "TCNaS3OJams"]  # duplicate eel, being privated
    vids.sort(reverse=True)
    done = 0
    for _, vid, v in vids:
        if done >= limit: break
        rec = {"video_id": vid, "title": v.get("title", ""), "privacy": "public",
               "buffer_mode": "addToQueue", "video_url": release_video_url(sec, vid)}
        out = crosspost.buffer_post(sec, rec, crosspost.caption(rec))
        print(f"backfill {vid} '{v.get('title')}': {sorted(out) or 'nothing new (dedup/skip)'}")
        if out: done += 1
    print(f"backfilled {done} video(s)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
