"""Put the Gus Asks Why Buffer key into this repo's secrets (run on the owner's PC, e.g. by Antigravity).

Why (2027-01-02): the Buffer keys in the repo (BUFFER_ACCOUNT_1/2_TOKEN) only reach Blobby World channels, so
every Gus cross-post was (rightly) skipped by brand separation and nothing ever reached Gus's Instagram.

  python shorts/set_buffer_gus_secret.py                 scan .env files on this PC for Buffer keys
  python shorts/set_buffer_gus_secret.py --paste         type/paste a key (hidden) instead of scanning

It tests each Buffer key against Buffer's API, keeps the one whose account holds Gus's own channels
(crosspost.is_gus_channel), saves it as repo secret BUFFER_GUS_TOKEN with the GitHub CLI (value sent on stdin,
never printed or written anywhere), then starts one audit run and one backfill run on GitHub Actions.
Prints only secret names, file paths and channel names.
"""
from __future__ import annotations
import argparse
import getpass
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("CROSSPOST_ENABLED", "1")
import crosspost  # noqa: E402

REPO = "blobbyworldllc-lab/gus-asks-why-pipeline"
SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "AppData", "site-packages", ".cache"}
MAX_DEPTH = 5


def run(args, **kw):
    return subprocess.run(args, **kw).returncode


def default_roots() -> list[Path]:
    home = Path.home()
    return [p for p in (home / "Projects", home / "Videos", home / "Documents", home / "Desktop", home) if p.exists()]


def env_files(roots: list[Path]):
    """Every .env* file under the roots (the home folder itself: top level only)."""
    seen = set()
    for root in roots:
        root = Path(root)
        top_only = root == Path.home()
        base = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            depth = len(Path(dirpath).parts) - base
            dirnames[:] = [] if top_only else [d for d in dirnames if d not in SKIP_DIRS and depth < MAX_DEPTH]
            for f in sorted(filenames):
                p = (Path(dirpath) / f)
                if f.startswith(".env") and p.resolve() not in seen:
                    seen.add(p.resolve())
                    yield p


def buffer_keys(path: Path):
    try:
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
    except Exception:
        return
    for line in text.splitlines():
        line = line.replace("\ufeff", "").strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.replace("export ", "").strip()
        if "BUFFER" in k.upper():
            v = crosspost._clean(v)
            if v:
                yield k, v


def channels_for(tok: str) -> list[tuple[str, str]]:
    hdr = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
    out = []
    orgs = crosspost._gql(hdr, "{ account { organizations { id } } }")["account"]["organizations"]
    for org in orgs:
        chs = crosspost._gql(hdr, "query($orgId: OrganizationId!){ channels(input:{organizationId:$orgId}){ id service name } }",
                             {"orgId": org["id"]})["channels"]
        out += [(c.get("service", ""), c.get("name", "")) for c in chs]
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--roots", nargs="*", default=None)
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--paste", action="store_true")
    a = ap.parse_args(argv)

    found: list[tuple[str, str, str]] = []          # (where, name, value)
    if a.paste:
        v = crosspost._clean(getpass.getpass("Gus Buffer API key (hidden): "))
        if v:
            found.append(("typed", "BUFFER_GUS_TOKEN", v))
    else:
        for p in env_files([Path(r) for r in a.roots] if a.roots else default_roots()):
            for k, v in buffer_keys(p):
                found.append((str(p), k, v))

    best, best_gus, tried = "", [], set()
    for where, k, v in found:
        if v in tried:
            continue
        tried.add(v)
        try:
            chs = channels_for(v)
        except Exception as e:
            print(f"{k} in {where}: Buffer refused it ({str(e)[:120]})")
            continue
        gus = [f"{s} '{n}'" for s, n in chs if s != "youtube" and crosspost.is_gus_channel(n)]
        print(f"{k} in {where}: channels " + (", ".join(f"{s} '{n}'" for s, n in chs) or "none")
              + (f"  -> Gus: {', '.join(gus)}" if gus else ""))
        if len(gus) > len(best_gus):
            best, best_gus = v, gus

    if not best:
        print("no Buffer key here reaches a Gus channel. Sign in to Buffer with the Gus Asks Why account, open "
              "publish.buffer.com/settings/api, create an API key, then run: python shorts/set_buffer_gus_secret.py --paste")
        return 2
    if not any(g.startswith("instagram") for g in best_gus):
        print("note: this Buffer account has no Gus Instagram channel connected; connect it in Buffer "
              "(Instagram business or creator account) so Reels can post")
    rc = run(["gh", "secret", "set", "BUFFER_GUS_TOKEN", "-R", a.repo], input=best, text=True)
    if rc != 0:
        print("gh secret set failed (is the GitHub CLI signed in with access to the repo? run: gh auth login)")
        return 1
    print(f"saved BUFFER_GUS_TOKEN on {a.repo}: reaches {', '.join(best_gus)}")
    run(["gh", "workflow", "run", "daily.yml", "-R", a.repo, "-f", "mode=buffer-audit"])
    run(["gh", "workflow", "run", "daily.yml", "-R", a.repo, "-f", "mode=buffer-backfill", "-f", "limit=2"])
    print("started the Buffer audit and a 2-Short backfill on GitHub Actions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
