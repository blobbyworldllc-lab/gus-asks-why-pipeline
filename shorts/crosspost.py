"""Cross-post a published Gus Asks Why Short to the channel's own Facebook Page and Instagram account, through
Meta's official Graph API only (no browser automation, no posting into groups, no fake engagement).

ACTIVE in `.github/workflows/publish_video.yml` (`CROSSPOST_ENABLED=1`). Requires:
  - env `CROSSPOST_ENABLED=1`
  - `ALL_SECRETS` holding `META_PAGE_ID` and `META_PAGE_TOKEN` (`META_IG_USER_ID` is auto-resolved if omitted)
  - the Short is already public on YouTube (its record says so)

  python shorts/crosspost.py VIDEO.mp4 RECORD.json     -> posts one Short as a Facebook Reel and an Instagram Reel

Buffer (every connected channel: Instagram, Facebook, TikTok, X, Threads, Pinterest ...) gets the video itself,
hosted on this repo's public 'crosspost-media' release so Buffer can fetch it.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com/v21.0"
STATE_FILE = Path(__file__).resolve().parents[1] / "inbox" / "instagram_posted.json"  # inbox/ is committed by workflows; shorts/ state was lost every run
BUFFER_STATE = Path(__file__).resolve().parents[1] / "inbox" / "buffer_posted.json"    # video_id:channel_id dedup
HEALTH_FILE = Path(__file__).resolve().parents[1] / "inbox" / "crosspost_health.json"   # which Gus channels a run reached
# Owner 2027-01-01: two new Shorts a day cross-post. Owner 2027-01-02: old Shorts go to Instagram too, paced so
# Instagram does not read it as spam: at most BACKFILL_PER_DAY old ones on top of the two new ones.
BACKFILL_PER_DAY = 2
MAX_REELS_PER_DAY = 4


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"posted_video_ids": [], "daily_counts": {}}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def can_post_instagram(video_id: str) -> tuple[bool, str]:
    state = load_state()
    if video_id and video_id in state.get("posted_video_ids", []):
        return False, f"already posted {video_id} (dedup)"
    today = time.strftime("%Y-%m-%d", time.gmtime())
    count = state.get("daily_counts", {}).get(today, 0)
    if count >= MAX_REELS_PER_DAY:
        return False, f"daily Instagram cap reached ({count}/{MAX_REELS_PER_DAY})"
    return True, ""


def record_instagram_post(video_id: str) -> None:
    state = load_state()
    if video_id and video_id not in state.setdefault("posted_video_ids", []):
        state["posted_video_ids"].append(video_id)
    today = time.strftime("%Y-%m-%d", time.gmtime())
    counts = state.setdefault("daily_counts", {})
    counts[today] = counts.get(today, 0) + 1
    save_state(state)


def _clean(v) -> str:
    """Secrets pasted from a .env or a browser can carry a BOM, zero-width chars, quotes or a newline
    (the Gemini key had a leading BOM, PR 88). Strip them so the key reads exactly as Buffer issued it."""
    v = str(v or "")
    for ch in ("\ufeff", "\u200b", "\u200c", "\u200d", "\u2060"):
        v = v.replace(ch, "")
    return v.strip().strip("'\"").strip()


def secrets() -> dict:
    return json.loads(os.environ.get("ALL_SECRETS", "{}"))


def enabled(sec: dict) -> tuple[bool, str]:
    if os.environ.get("CROSSPOST_ENABLED") != "1":
        return False, "cross-posting is switched off"
    has_meta = bool(sec.get("META_PAGE_ID") and sec.get("META_PAGE_TOKEN"))
    has_buf = bool(buffer_tokens(sec))
    if not (has_meta or has_buf):
        return False, "no Meta or Buffer credentials set"
    return True, ""


def caption(rec: dict) -> str:
    title = rec.get("title", "")
    url = f"https://youtube.com/shorts/{rec['video_id']}" if rec.get("video_id") else ""
    return (f"{title}\n\nWhat should Gus ask next? Comment your question!\n{url}\n"
            f"#GusAsksWhy #shorts #sciencefacts #didyouknow #facts").strip()


def facebook_reel(sec: dict, video: Path, text: str) -> str:
    page, tok = sec["META_PAGE_ID"], sec["META_PAGE_TOKEN"]
    start = requests.post(f"{GRAPH}/{page}/video_reels", data={"upload_phase": "start", "access_token": tok},
                          timeout=60).json()
    if "video_id" not in start:
        raise RuntimeError(f"Facebook reel start failed: {str(start)[:300]}")
    vid = start["video_id"]
    requests.post(start["upload_url"], headers={"Authorization": f"OAuth {tok}", "offset": "0",
                                                "file_size": str(video.stat().st_size)},
                  data=video.read_bytes(), timeout=600).raise_for_status()
    done = requests.post(f"{GRAPH}/{page}/video_reels",
                         data={"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                               "description": text, "access_token": tok}, timeout=60).json()
    if not done.get("success"):
        raise RuntimeError(f"Facebook reel not published: {done}")
    return vid


def meta_page_is_gus(sec: dict) -> bool:
    """Brand separation: Meta path only if the Page is Gus's own, never Blobby/Ledger."""
    try:
        r = requests.get(f"{GRAPH}/{sec['META_PAGE_ID']}",
                         params={"fields": "name", "access_token": sec["META_PAGE_TOKEN"]}, timeout=15).json()
        name = r.get("name", "")
        ok = is_gus_channel(name)
        print(f"meta page '{name}': {'Gus, posting' if ok else 'SKIP - not a Gus page (brand separation)'}")
        return ok
    except Exception as e:
        print(f"meta page check failed ({e}); skipping Meta path (fail closed)")
        return False


def resolve_ig_user_id(sec: dict) -> str:
    if sec.get("META_IG_USER_ID"):
        return sec["META_IG_USER_ID"]
    page, tok = sec.get("META_PAGE_ID"), sec.get("META_PAGE_TOKEN")
    if not (page and tok):
        return ""
    try:
        r = requests.get(
            f"{GRAPH}/{page}",
            params={"fields": "instagram_business_account", "access_token": tok},
            timeout=15,
        ).json()
        return (r.get("instagram_business_account") or {}).get("id", "")
    except Exception:
        return ""


def instagram_reel(sec: dict, video: Path, text: str, ig_user_id: str | None = None) -> str:
    ig, tok = ig_user_id or resolve_ig_user_id(sec), sec["META_PAGE_TOKEN"]
    c = requests.post(f"{GRAPH}/{ig}/media", data={"media_type": "REELS", "upload_type": "resumable",
                                                   "caption": text, "share_to_feed": "true", "access_token": tok},
                      timeout=60).json()
    if "id" not in c or "uri" not in c:
        raise RuntimeError(f"Instagram container failed for ig {ig}: {str(c)[:300]}")
    cid = c["id"]
    requests.post(c["uri"], headers={"Authorization": f"OAuth {tok}", "offset": "0",
                                     "file_size": str(video.stat().st_size)},
                  data=video.read_bytes(), timeout=600).raise_for_status()
    for _ in range(40):                                   # Instagram processes the video before it can publish
        st = requests.get(f"{GRAPH}/{cid}", params={"fields": "status_code", "access_token": tok}, timeout=60).json()
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram could not process the video: {st}")
        time.sleep(15)
    pub = requests.post(f"{GRAPH}/{ig}/media_publish", data={"creation_id": cid, "access_token": tok},
                        timeout=60).json()
    if "id" not in pub:
        raise RuntimeError(f"Instagram reel not published: {pub}")
    return pub["id"]


# Buffer GraphQL endpoint is https://api.buffer.com (no /graphql path), and it
# takes a personal API key from publish.buffer.com/settings/api as Bearer auth.
# Legacy REST OAuth access tokens are rejected here as "Access token is not valid".
BUFFER_GQL = "https://api.buffer.com"
# Brand separation (owner 2027-01-01, same style as Unseen Ledger HQ): each brand posts ONLY to its
# own accounts. Blobby World Official posts only Blobby videos; Gus posts only to Gus's own channels
# (Buffer account gusaskswhy@gmail.com). Never post a Gus Short on Blobby/Ledger/any other brand.
BRAND_EXCLUDE = ("blobby", "ledger", "unseen", "pip")
# Buffer secret names used historically in this repo (pre-2027-01-01 code). Audit run #28 showed
# BUFFER_GUS_TOKEN is not set, so restricting to it alone disabled Buffer entirely. Brand safety is
# enforced at channel level by is_gus_channel() below: a token whose Buffer account holds several
# brands is fine, because only Gus channels are ever posted to.
BUFFER_KEYS = ("BUFFER_GUS_TOKEN", "BUFFER_ACCOUNT_1_TOKEN", "BUFFER_ACCOUNT_2_TOKEN",
               "BUFFER_LEDGER_TOKEN", "BUFFER_TOKEN")


def buffer_tokens(sec: dict) -> list[tuple[str, str]]:
    """(secret_name, token) for every Buffer token present: known names first, then any other
    BUFFER*_TOKEN secret (ALL_SECRETS is toJSON(secrets), so new names flow through automatically).
    Deduped by token value so the same key stored under two names is used once."""
    keys = list(BUFFER_KEYS) + sorted(k for k in sec
                                      if k.startswith("BUFFER") and k.endswith("_TOKEN")
                                      and k not in BUFFER_KEYS)
    out, seen = [], set()
    for k in keys:
        tok = _clean(sec.get(k))
        if tok and tok not in seen:
            seen.add(tok); out.append((k, tok))
    return out


def is_gus_channel(name: str | None) -> bool:
    """True only for Gus's own channel. Fail closed: excluded brands and any channel that does
    not identify as Gus (name/handle containing 'gus', e.g. 'Gus Asks Why', '@gusaskswhy') are skipped."""
    n = (name or "").lower()
    if any(w in n for w in BRAND_EXCLUDE):
        return False
    return "gus" in n
# Every connected GUS Buffer channel gets the Short (Instagram, Facebook, TikTok, X, Threads ...).
# YouTube is skipped: the pipeline uploads there itself.
BUFFER_SKIP = {"youtube"}
# These only take a video post; without a public video link they are skipped (and the log says so).
BUFFER_VIDEO_ONLY = {"tiktok", "instagram", "youtube"}
RELEASE_TAG = "crosspost-media"   # public release on this repo that hosts each Short's mp4 for Buffer to fetch
KEEP_ASSETS = 90   # room for the whole back catalogue while it is backfilled


def public_video_url(sec: dict, video: Path, video_id: str = "") -> str:
    """Host the mp4 as an asset on this repo's public 'crosspost-media' release and return its download link, so
    Buffer can fetch the actual video. Free (GitHub's own storage); keeps the newest KEEP_ASSETS files."""
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    tok = sec.get("github_token") or sec.get("GITHUB_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
    if not (repo and tok and video.exists()):
        print("buffer: no public video link (not on GitHub Actions or no token); video-only channels are skipped")
        return ""
    api = f"https://api.github.com/repos/{repo}"
    hdr = {"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"}
    try:
        r = requests.get(f"{api}/releases/tags/{RELEASE_TAG}", headers=hdr, timeout=30)
        if r.status_code == 404:
            r = requests.post(f"{api}/releases", headers=hdr, timeout=30, json={
                "tag_name": RELEASE_TAG, "name": "Cross-post media",
                "body": "Short videos hosted for cross-posting. Old files are removed automatically."})
        r.raise_for_status()
        rel = r.json()
        name = f"{video_id or int(time.time())}-{video.name}"
        up = requests.post(rel["upload_url"].split("{")[0], params={"name": name}, timeout=600,
                           headers={**hdr, "Content-Type": "video/mp4"}, data=video.read_bytes())
        up.raise_for_status()
        url = up.json()["browser_download_url"]
        assets = sorted(rel.get("assets", []), key=lambda a: a.get("created_at", ""), reverse=True)
        for old in assets[KEEP_ASSETS - 1:]:
            requests.delete(f"{api}/releases/assets/{old['id']}", headers=hdr, timeout=30)
        print(f"buffer: video hosted at {url}")
        return url
    except Exception as e:
        print(f"buffer: could not host the video ({e}); video-only channels are skipped")
        return ""


def _gql(hdr: dict, query: str, variables: dict | None = None) -> dict:
    res = requests.post(BUFFER_GQL, json={"query": query, "variables": variables or {}}, headers=hdr, timeout=30).json()
    if res.get("errors"):
        raise RuntimeError("; ".join(str(e.get("message", e)) for e in res["errors"])[:300])
    return res.get("data") or {}


def _unwrap(t: dict) -> tuple[str, bool]:
    is_list = False
    while t and t.get("kind") in ("NON_NULL", "LIST"):
        is_list = is_list or t["kind"] == "LIST"
        t = t.get("ofType") or {}
    return (t or {}).get("name", ""), is_list


_TYPE_Q = ("query($n:String!){ __type(name:$n){ inputFields{ name type{ kind name ofType{ kind name "
           "ofType{ kind name ofType{ kind name } } } } } } }")


def _fields(hdr: dict, name: str) -> dict:
    try:
        data = _gql(hdr, _TYPE_Q, {"n": name})
        return {f["name"]: f["type"] for f in ((data.get("__type") or {}).get("inputFields") or [])}
    except Exception:
        return {}


_ENUM_Q = "query($n:String!){ __type(name:$n){ enumValues{ name } } }"


def _enum(hdr: dict, name: str) -> list[str]:
    try:
        data = _gql(hdr, _ENUM_Q, {"n": name})
        return [e["name"] for e in ((data.get("__type") or {}).get("enumValues") or [])]
    except Exception:
        return []


IG_REEL = {"type": "reel", "shouldShareToFeed": True}


def buffer_metadata(hdr: dict, svc: str):
    """Buffer requires metadata.instagram {type, shouldShareToFeed} on every Instagram post; without it the post
    is refused or never published as a Reel. Read the shape by introspection; if the schema can't be read, send
    Buffer's documented shape (developers.buffer.com/types/InstagramPostMetadataInput)."""
    if svc != "instagram":
        return None
    root = _fields(hdr, "CreatePostInput")
    if not root:                                            # schema unreadable: documented default
        return {"instagram": dict(IG_REEL)}
    if "metadata" not in root:
        return None
    meta = _fields(hdr, _unwrap(root["metadata"])[0])
    if "instagram" not in meta:
        return {"instagram": dict(IG_REEL)} if not meta else None
    igf = _fields(hdr, _unwrap(meta["instagram"])[0])
    out = {}
    if "type" in igf or not igf:
        vals = _enum(hdr, _unwrap(igf["type"])[0]) if "type" in igf else []
        out["type"] = next((v for v in vals if v.lower() == "reel"), "reel")
    if "shouldShareToFeed" in igf or not igf:
        out["shouldShareToFeed"] = True
    return {"instagram": out}


def due_at(rec: dict) -> str:
    """ISO UTC time the Short goes public on YouTube, if that is still ahead (Buffer then posts at the same
    moment, so the caption's YouTube link works); '' means post now."""
    raw = rec.get("publish_at") or rec.get("publish_at_et") or ""
    if not raw:
        return ""
    try:
        t = dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return ""
    if t.tzinfo is None:
        t = t.replace(tzinfo=dt.timezone.utc)
    t = t.astimezone(dt.timezone.utc)
    if t <= dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5):
        return ""
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def write_health(keys: list[str], gus: list[str], services: list[str]) -> None:
    try:
        HEALTH_FILE.write_text(json.dumps({"date": time.strftime("%Y-%m-%d", time.gmtime()),
                                           "keys_checked": keys, "gus_channels": sorted(set(gus)),
                                           "all_services_seen": sorted(set(services))}, indent=1),
                               encoding="utf-8")
    except Exception as e:
        print(f"crosspost health not written: {e}")


def buffer_assets(hdr: dict, image_url: str, video_url: str):
    """Build CreatePostInput.assets in whatever shape Buffer's schema says (read by introspection), so the video
    itself is attached. Falls back to a list of {video|image: {url}} when the schema can't be read."""
    if not (image_url or video_url):
        return None
    f = _fields(hdr, "CreatePostInput").get("assets")
    if f:
        tname, is_list = _unwrap(f)
        sub = _fields(hdr, tname) if tname else {}
        if is_list and sub:
            if video_url and "video" in sub:
                vf = _fields(hdr, _unwrap(sub["video"])[0])
                v = {"url": video_url}
                if image_url and "thumbnailUrl" in vf:
                    v["thumbnailUrl"] = image_url
                return [{"video": v}]
            if image_url and "image" in sub:
                return [{"image": {"url": image_url}}]
        if not is_list and sub:
            if video_url and "videos" in sub:
                vf = _fields(hdr, _unwrap(sub["videos"])[0])
                v = {"url": video_url}
                if image_url and "thumbnailUrl" in vf:
                    v["thumbnailUrl"] = image_url
                return {"videos": [v]}
            if image_url and "images" in sub:
                return {"images": [{"url": image_url}]}
    return [{"video": {"url": video_url}}] if video_url else [{"image": {"url": image_url}}]


def buffer_post(sec: dict, rec: dict, text: str) -> dict[str, str]:
    """Queue the Short on every connected Buffer channel (Instagram, Facebook, TikTok, X, Threads, Pinterest,
    LinkedIn ...), with the video attached. Every channel found, posted, skipped or refused is printed."""
    vid = rec.get("video_id", "")
    thumb = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else ""
    video_url = rec.get("video_url", "")
    posted: dict[str, str] = {}
    _bs = BUFFER_STATE
    keys_checked: list[str] = []
    gus_seen: list[str] = []
    services_seen: list[str] = []
    when = due_at(rec)
    _done = {}
    if _bs.exists():
        try: _done = json.loads(_bs.read_text(encoding="utf-8"))
        except Exception: _done = {}
    q_org = "{ account { organizations { id } } }"
    q_ch = "query($orgId: OrganizationId!){ channels(input:{organizationId:$orgId}){ id service name } }"
    mut = (
        "mutation($input: CreatePostInput!){ createPost(input:$input){ "
        "... on PostActionSuccess{ post{ id } } ... on MutationError{ message } } }"
    )
    for k, tok in buffer_tokens(sec):
        keys_checked.append(k)
        hdr = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
        try:
            orgs = _gql(hdr, q_org)["account"]["organizations"]
        except Exception as e:
            # Name the secret (never its value) so a dead token is diagnosable.
            print(f"buffer {k} failed: {e}")
            continue
        media = None
        for org in orgs:
            try:
                chs = _gql(hdr, q_ch, {"orgId": org["id"]})["channels"]
            except Exception as e:
                print(f"buffer {k} channel list failed: {e}")
                continue
            print(f"buffer {k}: connected channels: " + (", ".join(sorted({c.get('service', '?') for c in chs})) or "none"))
            for ch in chs:
                svc = ch.get("service", "")
                services_seen.append(svc)
                if svc not in BUFFER_SKIP and is_gus_channel(ch.get("name")):
                    gus_seen.append(f"{svc} {ch.get('name')}")
                key = f"buffer_{svc}" if f"buffer_{svc}" not in posted else f"buffer_{svc}_{ch['id'][-4:]}"
                if svc in BUFFER_SKIP:
                    continue
                if vid and f"{vid}:{ch['id']}" in _done:
                    print(f"buffer skip {svc} '{ch.get('name')}': already crossposted {vid} (dedup)")
                    continue
                if not is_gus_channel(ch.get("name")):
                    print(f"buffer skip {svc} '{ch.get('name')}': not a Gus channel (brand separation)")
                    continue
                if svc in BUFFER_VIDEO_ONLY and not video_url:
                    print(f"buffer skip {svc}: needs the video and no public video link was made")
                    continue
                if svc == "instagram":                              # same one-a-day Instagram cap as the Meta path
                    ok_ig, why_ig = can_post_instagram(vid)
                    if not ok_ig:
                        print(f"buffer skip instagram: {why_ig}")
                        continue
                if media is None:
                    media = buffer_assets(hdr, thumb, video_url)
                msg = text[:265] if svc == "twitter" else text
                mode = rec.get("buffer_mode") or ("customScheduled" if when else "shareNow")
                inp: dict = {"channelId": ch["id"], "text": msg, "mode": mode, "schedulingType": "automatic"}
                if mode == "customScheduled" and when:
                    inp["dueAt"] = when
                if media:
                    inp["assets"] = media
                meta = buffer_metadata(hdr, svc)
                if meta:
                    inp["metadata"] = meta
                try:
                    res = _gql(hdr, mut, {"input": inp})
                    cp = res.get("createPost") or {}
                    pid = (cp.get("post") or {}).get("id")
                    if not pid and inp.get("mode") == "shareNow":   # immediate publish refused: queue it instead
                        print(f"buffer {svc} shareNow refused ({cp.get('message', '')}); queueing")
                        inp["mode"] = "addToQueue"
                        cp = _gql(hdr, mut, {"input": inp}).get("createPost") or {}
                        pid = (cp.get("post") or {}).get("id")
                    if not pid and media and svc not in BUFFER_VIDEO_ONLY:   # text-capable channel: retry plain text
                        print(f"buffer {svc} refused the video ({cp.get('message', '')}); posting text and link")
                        inp.pop("assets", None)
                        cp = _gql(hdr, mut, {"input": inp}).get("createPost") or {}
                        pid = (cp.get("post") or {}).get("id")
                    if pid:
                        posted[key] = pid
                        if vid:
                            _done[f"{vid}:{ch['id']}"] = {"post_id": pid, "service": svc,
                                "channel": ch.get("name"), "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                            _bs.write_text(json.dumps(_done, indent=1), encoding="utf-8")
                        if svc == "instagram":
                            record_instagram_post(vid)
                    else:
                        print(f"buffer {svc} refused: {cp.get('message', 'no post id returned')}")
                except Exception as e:
                    print(f"buffer {svc} failed: {e}")
    if keys_checked:
        write_health(keys_checked, gus_seen, services_seen)
        if not gus_seen:
            print("crosspost ACTION NEEDED: none of the Buffer keys in this repo (" + ", ".join(keys_checked)
                  + ") reaches a Gus channel, so nothing can go to Gus's Instagram/TikTok/X. Fix: on the PC run "
                  "python shorts/set_buffer_gus_secret.py (sets BUFFER_GUS_TOKEN from the Gus Buffer account).")
    return posted


def main(argv: list[str]) -> int:
    video, rec = Path(argv[0]), json.loads(Path(argv[1]).read_text())
    sec = secrets()
    ok, why = enabled(sec)
    if not ok:
        print(f"skip cross-post: {why}")
        return 0
    if rec.get("privacy") != "public":
        print("skip cross-post: the Short is not public on YouTube yet")
        return 0
    text = caption(rec)
    out: dict = {}
    if sec.get("META_PAGE_ID") and sec.get("META_PAGE_TOKEN") and meta_page_is_gus(sec):
        try:
            out["facebook"] = facebook_reel(sec, video, text)
        except Exception as e:
            print(f"facebook failed: {e}")
        try:
            ig_id = resolve_ig_user_id(sec)
            if ig_id:
                vid = rec.get("video_id", "")
                ok_ig, why_ig = can_post_instagram(vid)
                if ok_ig:
                    out["instagram"] = instagram_reel(sec, video, text, ig_user_id=ig_id)
                    record_instagram_post(vid)
                else:
                    print(f"skip instagram: {why_ig}")
            else:
                print("skip instagram: no IG user id resolved")
        except Exception as e:
            print(f"instagram failed: {e}")
    if buffer_tokens(sec):
        try:
            rec.setdefault("video_url", public_video_url(sec, video, rec.get("video_id", "")))
            out.update(buffer_post(sec, rec, text))
        except Exception as e:
            print(f"buffer failed: {e}")
        if os.environ.get("CROSSPOST_BACKFILL", "1") != "0":   # old Shorts, paced (owner 2027-01-02)
            try:
                import buffer_backfill
                buffer_backfill.backfill(sec)
            except Exception as e:
                print(f"buffer backfill skipped: {e}")
    print(json.dumps(out))
    print("crosspost posted to: " + (", ".join(sorted(out)) or "nothing"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
