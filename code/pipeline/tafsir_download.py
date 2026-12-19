"""Download the copies of the classical Arabic Quran commentaries (tafsir) into data/raw (no import).

Usage (from the project root, in the background: about 0.94 GB):
    .venv\\Scripts\\python.exe -I code/pipeline/tafsir_download.py            # fetch what is missing
    .venv\\Scripts\\python.exe -I code/pipeline/tafsir_download.py --list     # show the plan, fetch nothing

The copies are listed in data/overrides/tafsir_copies.csv, one row per copy:
- shamela4: a book of the Shamela 4 export on Hugging Face (AuthenticIlm/Shamela4_Full_DB),
  every file of its folder (pages, table of contents, metadata with the print card), from the
  tafsir shelf (category 3). With them, Shamela's own ayah table and its links from each
  tafsir page to the ayahs it explains (_meta/quran_verses.jsonl, _meta/tafsir_xrefs.jsonl).
  The dataset is pinned to one revision.
- openiti: a version file of the OpenITI corpus, with its version, book and author .yml files.
  Each repository is pinned to the commit master pointed at when the download started.
- quranpedia: a tafsir dump of Quranpedia (quranpedia.net/dumps, tafsir-book-<id>.json.gz: the
  text of every ayah), checked against the SHA-256 in its manifest.json; the manifest and the
  dump licence (LICENSE.md) are saved with them.

Every file is checked against the hash the server publishes (LFS SHA-256 or git blob SHA-1)
and the run stops on a mismatch. Files already present with the right hash are kept.
data/raw/tafsir/manifest.json records the revisions and, for every copy, its files with size
and SHA-256. Prints only ids, counts and sizes, never text.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import OVERRIDES_DIR, RAW_DIR, utf8_console  # noqa: E402
from hc_download import (  # noqa: E402
    GITHUB_RAW,
    HF_API,
    HF_DATASET,
    HF_FILES,
    book_folder,
    expected_hash,
    fetch,
    fetch_json,
    git_blob_sha1,
    hf_tree,
    openiti_commit,
    openiti_side_files,
    openiti_version_id,
    save_checked,
)

COPIES_CSV = OVERRIDES_DIR / "tafsir_copies.csv"
OUT_DIR = RAW_DIR / "tafsir"
MANIFEST = OUT_DIR / "manifest.json"
# The tafsir shelf of Shamela 4 (category 3); its folder name is Arabic.
HF_CATEGORY_PREFIX = "03__"
# Dataset-wide files the tafsir copies need: Shamela's ayah table and its tafsir-to-ayah links.
HF_META_FILES = ("_meta/quran_verses.jsonl", "_meta/tafsir_xrefs.jsonl")
QURANPEDIA = "https://quranpedia.net/dumps"
SOURCES = ("openiti", "shamela4", "quranpedia")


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
    if source == "openiti":
        return "openiti-" + openiti_version_id(ref)
    return "%s-%d" % (source, int(ref))


def quranpedia_file(manifest: dict, book_id: int) -> dict:
    """The manifest entry of one tafsir dump. Exactly one must match."""
    name = f"tafsir-book-{book_id}.json.gz"
    hits = [f for f in manifest["files"] if f.get("name") == name]
    if len(hits) != 1 or not re.fullmatch(r"[0-9a-f]{64}", hits[0].get("sha256", "")):
        raise ValueError(f"{name}: {len(hits)} manifest entries with a SHA-256")
    return hits[0]


def write_atomic(dst: Path, data: bytes) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".part")
    tmp.write_bytes(data)
    tmp.replace(dst)


def download_openiti(rows: list[dict], listing_only: bool, old: dict) -> dict:
    """Each file comes from raw.githubusercontent.com at the pinned commit (an immutable address);
    its git blob id is recorded so it can be checked against the repository."""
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
                write_atomic(dst, data)
                fetched += 1
            files.append({"path": rel, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                          "git_blob": git_blob_sha1(data)})
        copies[r["copy"]] = {"repo": repo, "commit": commits[repo], "files": files}
        print(f"  {r['copy']}: {sum(f.get('size', 0) for f in files) / 1e6:.1f} MB", flush=True)
    print(f"openiti: {len(rows)} copies, {fetched} files fetched, {missing} .yml files not upstream")
    return {"commits": commits, "copies": copies}


def meta_file_entry(revision: str, path: str) -> dict:
    """The tree entry of one file of the dataset's _meta folder."""
    folder, name = path.rsplit("/", 1)
    hits = [e for e in hf_tree(revision, folder) if e["type"] == "file" and e["path"] == path]
    if len(hits) != 1:
        raise SystemExit(f"{path}: {len(hits)} entries")
    return hits[0]


def download_shamela4(rows: list[dict], listing_only: bool) -> dict:
    info = fetch_json(HF_API)
    revision = info["sha"]
    print(f"shamela4 {HF_DATASET} at {revision[:12]} (last modified {info.get('lastModified')})")
    top = [e["path"] for e in hf_tree(revision, "") if e["type"] == "directory"]
    cats = [p for p in top if p.startswith(HF_CATEGORY_PREFIX)]
    if len(cats) != 1:
        raise SystemExit(f"{len(cats)} category folders start with {HF_CATEGORY_PREFIX}")
    category = cats[0]
    books = [e["path"] for e in hf_tree(revision, category) if e["type"] == "directory"]
    print(f"shamela4 tafsir shelf: {len(books)} books")
    fetched = 0
    meta = []
    for path in HF_META_FILES:
        e = meta_file_entry(revision, path)
        rel = f"shamela4/{path}"
        if listing_only:
            meta.append({"path": rel, "size": e["size"]})
            continue
        kind, value = expected_hash(e)
        size, sha, got = save_checked(OUT_DIR / rel, f"{HF_FILES}/{revision}/{path}", kind, value)
        fetched += got
        meta.append({"path": rel, "size": size, "sha256": sha})
    copies = {}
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
            "category_folder": category, "meta_files": meta, "copies": copies}


def download_quranpedia(rows: list[dict], listing_only: bool) -> dict:
    """The dumps have no fixed address per version: the manifest names the version and each
    file's SHA-256, and both are saved, so a later run can tell whether the dumps changed."""
    body, _ = fetch(f"{QURANPEDIA}/manifest.json")
    manifest = json.loads(body)
    print(f"quranpedia dumps version {manifest.get('version')} ({len(manifest['files'])} files)")
    meta = []
    if not listing_only:
        lic, _ = fetch(f"{QURANPEDIA}/LICENSE.md")
        for name, data in (("manifest.json", body), ("LICENSE.md", lic)):
            write_atomic(OUT_DIR / "quranpedia" / name, data)
            meta.append({"path": f"quranpedia/{name}", "size": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    copies, fetched = {}, 0
    for r in rows:
        entry = quranpedia_file(manifest, int(r["ref"]))
        rel = f"quranpedia/{entry['name']}"
        if listing_only:
            copies[r["copy"]] = {"files": [{"path": rel, "size": entry.get("bytes", 0)}]}
            continue
        size, sha, got = save_checked(OUT_DIR / rel, f"{QURANPEDIA}/{entry['name']}", "sha256", entry["sha256"])
        fetched += got
        copies[r["copy"]] = {"built_at": entry.get("built_at"), "files": [{"path": rel, "size": size, "sha256": sha}]}
        print(f"  {r['copy']}: {size / 1e6:.1f} MB", flush=True)
    print(f"quranpedia: {len(rows)} copies, {fetched} files fetched")
    return {"version": manifest.get("version"), "generated_at": manifest.get("generated_at"),
            "meta_files": meta, "copies": copies}


def total_size(manifest: dict) -> int:
    out = 0
    for s in SOURCES:
        if s not in manifest:
            continue
        out += sum(f.get("size", 0) for f in manifest[s].get("meta_files", []))
        out += sum(f.get("size", 0) for c in manifest[s]["copies"].values() for f in c["files"])
    return out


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
    for source in SOURCES:
        if args.source and args.source != source:
            if source in old:
                manifest[source] = old[source]
            continue
        mine = [r for r in rows if r["source"] == source]
        if source == "openiti":
            manifest[source] = download_openiti(mine, args.list, old.get(source, {}))
        elif source == "shamela4":
            manifest[source] = download_shamela4(mine, args.list)
        else:
            manifest[source] = download_quranpedia(mine, args.list)
    print(f"total {total_size(manifest) / 1e9:.2f} GB")
    if args.list:
        return 0
    manifest["finished"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=True), encoding="utf-8")
    print(f"wrote {MANIFEST.relative_to(RAW_DIR.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
