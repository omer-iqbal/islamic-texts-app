"""Download every copy of the classical hadith commentaries into data/raw (no import).

Usage (from the project root, in the background: about 2 GB):
    .venv\\Scripts\\python.exe -I code/pipeline/hc_download.py            # fetch what is missing
    .venv\\Scripts\\python.exe -I code/pipeline/hc_download.py --list     # show the plan, fetch nothing

The copies are listed in data/overrides/hadith_commentary_copies.csv, one row per copy:
- openiti: a version file of the OpenITI corpus, with its version, book and author .yml
  files (the edition and the digitiser's notes). Each repository is pinned to the commit
  that master pointed at when the download started.
- shamela4: a book of the Shamela 4 export on Hugging Face (AuthenticIlm/Shamela4_Full_DB),
  every file of its folder (pages, table of contents, metadata with the print card). The
  dataset is pinned to one revision.

Every file is checked against the hash the server publishes (git blob SHA-1, or the LFS
SHA-256) and the run stops on a mismatch. Files already present with the right hash are kept.
data/raw/hadith/commentaries/manifest.json records the revisions, and for every copy its
files with size and SHA-256; Arabic folder names are kept as JSON escapes. Prints only
ids, counts and sizes, never text.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OVERRIDES_DIR, RAW_DIR, utf8_console  # noqa: E402

COPIES_CSV = OVERRIDES_DIR / "hadith_commentary_copies.csv"
OUT_DIR = RAW_DIR / "hadith" / "commentaries"
MANIFEST = OUT_DIR / "manifest.json"

GITHUB_RAW = "https://raw.githubusercontent.com/OpenITI"
HF_DATASET = "AuthenticIlm/Shamela4_Full_DB"
HF_API = "https://huggingface.co/api/datasets/" + HF_DATASET
HF_FILES = "https://huggingface.co/datasets/" + HF_DATASET + "/resolve"
# The hadith-commentary shelf of Shamela 4 (category 7); its folder name is Arabic.
HF_CATEGORY_PREFIX = "07__"
SOURCES = ("openiti", "shamela4")
USER_AGENT = "pipeline-download/1.0"


# ---------------------------------------------------------------- pure helpers (tested)

def read_copies(path: Path) -> list[dict]:
    """The copy list, checked: unique ids, a known source, the id built from the ref."""
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    seen = set()
    for r in rows:
        if r["source"] not in SOURCES:
            raise ValueError(f"{r['copy']}: unknown source {r['source']!r}")
        if r["copy"] in seen:
            raise ValueError(f"duplicate copy id {r['copy']}")
        seen.add(r["copy"])
        if r["copy"] != expected_copy_id(r["source"], r["ref"]):
            raise ValueError(f"{r['copy']}: id does not match its ref {r['ref']}")
        int(r["author_death"])
    return rows


def expected_copy_id(source: str, ref: str) -> str:
    if source == "shamela4":
        return "shamela4-%d" % int(ref)
    return "openiti-" + openiti_version_id(ref)


def openiti_version_id(ref: str) -> str:
    """'0852AH/data/.../0852IbnHajarCasqalani.FathBari.JK000166-ara1' -> 'JK000166'."""
    name = ref.rsplit("/", 1)[-1]
    parts = name.split(".")
    if len(parts) < 3 or not re.fullmatch(r"\d{4}[A-Za-z]+", parts[0]):
        raise ValueError(f"not an OpenITI version file: {ref}")
    return parts[2].split("-")[0]


def openiti_side_files(path: str) -> list[str]:
    """The .yml files that describe a version file: version, book and author.

    data/0852IbnHajarCasqalani/0852IbnHajarCasqalani.FathBari/
        0852IbnHajarCasqalani.FathBari.JK000166-ara1(.completed|.mARkdown|.inProgress)
    """
    folder, name = path.rsplit("/", 1)
    version = re.sub(r"\.(completed|mARkdown|inProgress)$", "", name)
    author, book = version.split(".")[:2]
    author_folder = folder.rsplit("/", 1)[0]
    return [f"{folder}/{version}.yml", f"{folder}/{author}.{book}.yml", f"{author_folder}/{author}.yml"]


def git_blob_sha1(data: bytes) -> str:
    """The id git gives a file: SHA-1 of 'blob <size>\\0' and the bytes."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def book_folder(names: list[str], book_id: int) -> str:
    """The Shamela 4 folder of a book: '<book_id>__<title>'. Exactly one must match."""
    hits = [n for n in names if n.rsplit("/", 1)[-1].split("__", 1)[0] == str(book_id)]
    if len(hits) != 1:
        raise ValueError(f"book {book_id}: {len(hits)} folders match")
    return hits[0]


def expected_hash(entry: dict) -> tuple[str, str]:
    """('sha256', oid) for an LFS file, else ('git', blob id), from a tree listing entry."""
    lfs = entry.get("lfs")
    if lfs and lfs.get("oid"):
        return "sha256", lfs["oid"]
    return "git", entry.get("oid") or entry["sha"]


def hash_matches(data: bytes, kind: str, value: str) -> bool:
    if kind == "sha256":
        return hashlib.sha256(data).hexdigest() == value
    return git_blob_sha1(data) == value


# ---------------------------------------------------------------- network

def fetch(url: str, attempts: int = 8) -> tuple[bytes, dict]:
    """The body of url. Read in chunks with a short timeout, so a stalled connection is
    dropped and retried instead of hanging; 404 is final."""
    for i in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                headers = dict(r.headers)
                chunks = []
                while chunk := r.read(1 << 20):
                    chunks.append(chunk)
            data = b"".join(chunks)
            length = headers.get("Content-Length") or headers.get("content-length")
            if length is not None and "gzip" not in (headers.get("Content-Encoding") or "") and int(length) != len(data):
                raise OSError(f"short read {len(data)} of {length}")
            return data, headers
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise FileNotFoundError(url) from e
            if i == attempts - 1:
                raise RuntimeError(f"failed: {url}: {e!r}") from e
        except Exception as e:  # noqa: BLE001  retry network faults, then give up
            if i == attempts - 1:
                raise RuntimeError(f"failed: {url}: {e!r}") from e
        print(f"  retry {i + 1}: {url.rsplit('/', 1)[-1]}", flush=True)
        time.sleep(5 * (i + 1))
    raise AssertionError


def fetch_json(url: str):
    return json.loads(fetch(url)[0])


def hf_tree(revision: str, folder: str) -> list[dict]:
    """Every entry of a folder in the dataset, following the paging links."""
    url = f"{HF_API}/tree/{revision}/{urllib.parse.quote(folder)}" if folder else f"{HF_API}/tree/{revision}"
    out = []
    while url:
        body, headers = fetch(url)
        out += json.loads(body)
        m = re.search(r'<([^>]+)>;\s*rel="next"', headers.get("Link", "") or headers.get("link", ""))
        url = m[1] if m else None
    return out


def openiti_commit(repo: str) -> str:
    """The commit master points at now (git ls-remote: no API allowance used)."""
    out = subprocess.run(["git", "ls-remote", f"https://github.com/OpenITI/{repo}.git", "refs/heads/master"],
                         check=True, capture_output=True, timeout=120).stdout.decode().split()
    if len(out) != 2 or not re.fullmatch(r"[0-9a-f]{40}", out[0]):
        raise SystemExit(f"{repo}: no master commit")
    return out[0]


# ---------------------------------------------------------------- download

def save_checked(dst: Path, url: str, kind: str, value: str) -> tuple[int, str, bool]:
    """Fetch url to dst unless dst already has the expected hash. Returns size, sha256, fetched."""
    if dst.exists():
        data = dst.read_bytes()
        if hash_matches(data, kind, value):
            return len(data), hashlib.sha256(data).hexdigest(), False
    data, _ = fetch(url)
    if not hash_matches(data, kind, value):
        raise SystemExit(f"hash mismatch: {url}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    tmp.write_bytes(data)
    tmp.replace(dst)
    return len(data), hashlib.sha256(data).hexdigest(), True


def download_openiti(rows: list[dict], listing_only: bool, old: dict) -> dict:
    """Each file is fetched from raw.githubusercontent.com at the pinned commit (an immutable
    address); its git blob id is recorded so it can be checked against the repository."""
    repos = sorted({r["ref"].split("/", 1)[0] for r in rows})
    commits = {repo: openiti_commit(repo) for repo in repos}
    for repo in repos:
        print(f"openiti {repo} at {commits[repo][:12]}")
    copies, fetched, missing = {}, 0, 0
    for r in rows:
        repo, path = r["ref"].split("/", 1)
        files = []
        for i, p in enumerate([path] + openiti_side_files(path)):
            rel = f"openiti/{repo}/{p}"
            if listing_only:
                files.append({"path": rel})
                continue
            dst = OUT_DIR / rel
            if dst.exists() and old.get("commits", {}).get(repo) == commits[repo]:
                data = dst.read_bytes()
            else:
                try:
                    data, _ = fetch(f"{GITHUB_RAW}/{repo}/{commits[repo]}/{urllib.parse.quote(p)}")
                except FileNotFoundError:
                    if i == 0:
                        raise SystemExit(f"{r['copy']}: {p} not in {repo} at {commits[repo]}")
                    files.append({"path": rel, "missing_upstream": True})
                    missing += 1
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                tmp = dst.with_name(dst.name + ".part")
                tmp.write_bytes(data)
                tmp.replace(dst)
                fetched += 1
            files.append({"path": rel, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                          "git_blob": git_blob_sha1(data)})
        copies[r["copy"]] = {"repo": repo, "commit": commits[repo], "files": files}
    print(f"openiti: {len(rows)} copies, {fetched} files fetched, {missing} .yml files not upstream")
    return {"commits": commits, "copies": copies}


def download_shamela4(rows: list[dict], listing_only: bool, old: dict) -> dict:
    info = fetch_json(HF_API)
    revision = info["sha"]
    print(f"shamela4 {HF_DATASET} at {revision[:12]} (last modified {info.get('lastModified')})")
    top = [e["path"] for e in hf_tree(revision, "") if e["type"] == "directory"]
    cats = [p for p in top if p.startswith(HF_CATEGORY_PREFIX)]
    if len(cats) != 1:
        raise SystemExit(f"{len(cats)} category folders start with {HF_CATEGORY_PREFIX}")
    category = cats[0]
    books = [e["path"] for e in hf_tree(revision, category) if e["type"] == "directory"]
    print(f"shamela4 shelf: {len(books)} books")
    copies, fetched = {}, 0
    for r in rows:
        folder = book_folder(books, int(r["ref"]))
        files = []
        for e in hf_tree(revision, folder):
            if e["type"] != "file":
                continue
            name = e["path"].rsplit("/", 1)[-1]
            rel = f"shamela4/{int(r['ref'])}/{name}"
            if listing_only:
                files.append({"path": rel, "size": e["size"]})
                continue
            kind, value = expected_hash(e)
            url = f"{HF_FILES}/{revision}/{urllib.parse.quote(e['path'])}"
            size, sha, got = save_checked(OUT_DIR / rel, url, kind, value)
            fetched += got
            files.append({"path": rel, "size": size, "sha256": sha})
        copies[r["copy"]] = {"hf_folder": folder, "files": files}
        print(f"  {r['copy']}: {len(files)} files, {sum(f['size'] for f in files) / 1e6:.1f} MB", flush=True)
    print(f"shamela4: {len(rows)} copies, {fetched} files fetched")
    return {"dataset": HF_DATASET, "revision": revision, "last_modified": info.get("lastModified"),
            "category_folder": category, "copies": copies}


def main(argv: list[str] | None = None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="show the plan and sizes, fetch nothing")
    ap.add_argument("--source", choices=SOURCES, help="only this source")
    args = ap.parse_args(argv)
    rows = read_copies(COPIES_CSV)
    print(f"{len(rows)} copies in {COPIES_CSV.name}")
    manifest = {"started": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                "copies_csv_sha256": hashlib.sha256(COPIES_CSV.read_bytes()).hexdigest()}
    old = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    for source, fn in (("openiti", download_openiti), ("shamela4", download_shamela4)):
        if args.source and args.source != source:
            if source in old:
                manifest[source] = old[source]
            continue
        manifest[source] = fn([r for r in rows if r["source"] == source], args.list, old.get(source, {}))
    total = sum(f.get("size", 0) for s in SOURCES if s in manifest
                for c in manifest[s]["copies"].values() for f in c["files"])
    print(f"total {total / 1e9:.2f} GB")
    if args.list:
        return 0
    manifest["finished"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=True), encoding="utf-8")
    print(f"wrote {MANIFEST.relative_to(RAW_DIR.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
