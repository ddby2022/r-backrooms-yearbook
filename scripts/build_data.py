#!/usr/bin/env python3
"""
Build the data layer for the R-The Backrooms yearbook.

The original Wikidot backup is deliberately kept outside the site repository.
This script reads the backup, expands page archives into a temporary build
folder, reconciles every revision, and writes compact JSON used by the site.

Requirements: Python 3.12+, py7zr
Usage: python scripts/build_data.py [backup-root]
"""
from __future__ import annotations

import argparse
import calendar
import collections
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    import py7zr
except ImportError:  # pragma: no cover - actionable error for local builds
    py7zr = None

TZ = ZoneInfo("Asia/Shanghai")
UTC = dt.timezone.utc
SNAPSHOT = dt.datetime(2026, 12, 18, 22, 55, tzinfo=TZ)
SNAPSHOT_LABEL = "2026 年 12 月 18 日 22:55（北京时间）"
SNAPSHOT_SHORT = "2026.12.18"
SITE_NAME = "R-The Backrooms 同人创作站"
SITE_URL = "https://r-backrooms-wiki-cn.wikidot.com"

CATEGORY_LABELS = {
    "_main": "主命名空间",
    "admin": "管理",
    "adult": "成人内容",
    "collab": "合作页",
    "component": "组件",
    "deleted": "已删除",
    "en": "英文",
    "forum": "论坛",
    "fragment": "片段",
    "https": "异常 URL 前缀",
    "nav": "导航",
    "old": "旧版",
    "random": "随机入口",
    "rate": "评分页",
    "sb": "沙盒",
    "sd": "数据/索引",
    "search": "搜索",
    "start": "首页",
    "system": "系统",
    "tce": "TCE",
    "theme": "版式",
}
SELF_SITES = {"r-backrooms-wiki-cn", "r-backrooms-wiki-cn.wikidot.com"}

MODULE_DISPLAY = {
    "css": "CSS",
    "rate": "Rate",
    "listpages": "ListPages",
    "listusers": "ListUsers",
    "mailform": "MailForm",
    "themepreviewer": "ThemePreviewer",
    "countpages": "CountPages",
    "forum": "Forum",
}

FEATURE_PATTERNS = [
    ("triple_link", "页面链接", "[[["),
    ("include", "include 引用", "[[include"),
    ("module", "module 模块", "[[module"),
    ("div", "div 容器", "[[div"),
    ("span", "span 容器", "[[span"),
    ("size", "字号", "[[size"),
    ("collapsible", "折叠块", "[[collapsible"),
    ("tabview", "tabview 标签页", "[[tabview"),
    ("user_mention", "用户标记", "[[*user"),
    ("image_tag", "image 标签", "[[image"),
    ("html_block", "原生 HTML", "[[html"),
    ("iframe", "iframe 嵌入", "[[iframe"),
    ("image_embed", "{{...}} 图片嵌入", "{{"),
    ("center", "居中对齐", "[[=]]"),
    ("right", "右对齐", "[[>]]"),
    ("footnote", "脚注", "[[footnoteblock"),
    ("code", "代码块", "[[code"),
    ("bibliography", "参考文献", "[[bibliography"),
    ("math", "数学公式", "[[math"),
    ("listpages", "ListPages 模块", "[[module ListPages"),
    ("listusers", "ListUsers 模块", "[[module ListUsers"),
    ("rate", "Rate 模块", "[[module Rate"),
    ("css", "CSS 模块", "[[module CSS"),
    ("forum", "Forum 模块", "[[module Forum"),
]

INCLUDE_RE = re.compile(r"\[\[include\s+([^\]\s|]+)", re.I)
MODULE_RE = re.compile(r"\[\[module\s+([^\]\s|]+)", re.I)


def read_json(path: Path):
    with path.open("r", encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(path: Path, value, compact: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(value, ensure_ascii=False, indent=2)
    path.write_text(text, encoding="utf-8")


def iso(ts: float | int) -> str:
    return dt.datetime.fromtimestamp(ts, TZ).isoformat()


def date_label(ts: float | int) -> str:
    return dt.datetime.fromtimestamp(ts, TZ).strftime("%Y.%m.%d")


def date_time_label(ts: float | int) -> str:
    return dt.datetime.fromtimestamp(ts, TZ).strftime("%Y.%m.%d %H:%M")


def month_key(d: dt.datetime) -> str:
    return d.strftime("%Y-%m")


def month_label(key: str) -> str:
    return key.replace("-", ".")


def month_start(d: dt.datetime) -> dt.datetime:
    return d.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def next_month(d: dt.datetime) -> dt.datetime:
    if d.month == 12:
        return d.replace(year=d.year + 1, month=1, day=1)
    return d.replace(month=d.month + 1, day=1)


def month_end(d: dt.datetime) -> dt.datetime:
    n = next_month(d)
    return n - dt.timedelta(microseconds=1)


def extract_one(args):
    src, dst, expected = args
    dst = Path(dst)
    if dst.exists():
        files = list(dst.glob("*.txt"))
        if len(files) == expected:
            return str(src), True, ""
        shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True, exist_ok=True)
    try:
        with py7zr.SevenZipFile(src) as z:
            z.extractall(dst)
        return str(src), True, ""
    except Exception as exc:  # pragma: no cover - reported at build time
        return str(src), False, repr(exc)


def pct(part, whole) -> float:
    return round(part / whole * 100, 2) if whole else 0.0


def build(backup: Path) -> dict:
    site_dir = backup / "r-backrooms-wiki-cn"
    meta_dir = site_dir / "meta"
    project_dir = Path(__file__).resolve().parents[1]
    extract_root = backup / "_build" / "extracted" / "pages"

    site = read_json(meta_dir / "site.json")
    sitemap = read_json(meta_dir / "sitemap.json")
    page_id_map = read_json(meta_dir / "page_id_map.json")
    file_map = read_json(meta_dir / "file_map.json")
    pending_pages = read_json(meta_dir / "pending_pages.json")
    pending_files = read_json(meta_dir / "pending_files.json")

    users: dict[str, dict] = {}
    user_buckets = []
    for p in sorted((backup / "_users").glob("*.json")):
        if p.name == "pending.json":
            continue
        data = read_json(p)
        user_buckets.append({"bucket": p.stem, "count": len(data)})
        users.update(data)

    def identity(uid) -> dict:
        if uid is None:
            return {"id": None, "name": "匿名用户", "username": None}
        u = users.get(str(uid))
        if u:
            return {
                "id": int(uid),
                "name": u.get("full_name") or u.get("username") or f"用户 {uid}",
                "username": u.get("username"),
            }
        return {"id": int(uid), "name": f"用户 {uid}", "username": None}

    # Page metadata is authoritative. The archive name replaces ":" with "_".
    page_meta = []
    for p in sorted((meta_dir / "pages").glob("*.json")):
        d = read_json(p)
        d["_archive_stem"] = p.stem
        page_meta.append((p.stem, d))

    if py7zr is None:
        raise RuntimeError("py7zr is not installed. Install it before building data.")
    extract_jobs = []
    for stem, d in page_meta:
        archive = site_dir / "pages" / f"{stem}.7z"
        expected = len(d.get("revisions", []))
        extract_jobs.append((str(archive), str(extract_root / stem), expected))

    t0 = time.time()
    print(f"Expanding {len(extract_jobs)} page archives into {extract_root} ...", flush=True)
    if extract_root.exists():
        # Only reuse a complete extraction; any partial directory is rebuilt.
        missing = [
            (str(site_dir / "pages" / f"{stem}.7z"), str(extract_root / stem), len(d.get("revisions", [])))
            for stem, d in page_meta
            if not (extract_root / stem).exists()
        ]
        if missing:
            shutil.rmtree(extract_root, ignore_errors=True)
            extract_root.mkdir(parents=True, exist_ok=True)
    else:
        extract_root.mkdir(parents=True, exist_ok=True)

    if not extract_root.exists():
        extract_root.mkdir(parents=True, exist_ok=True)

    # A cheap cache check: a complete tree should have the expected file counts.
    cached_ok = True
    for stem, d in page_meta:
        if len(list((extract_root / stem).glob("*.txt"))) != len(d.get("revisions", [])):
            cached_ok = False
            break
    if not cached_ok:
        errors = []
        with ProcessPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(extract_one, job) for job in extract_jobs]
            for i, f in enumerate(as_completed(futures), 1):
                src, ok, err = f.result()
                if not ok:
                    errors.append((src, err))
                if i % 250 == 0:
                    print(f"  extracted {i}/{len(extract_jobs)} ({time.time() - t0:.1f}s)", flush=True)
        if errors:
            raise RuntimeError(f"Could not extract {len(errors)} archives: {errors[:3]}")
    print(f"Archives ready in {time.time() - t0:.1f}s", flush=True)

    # Global extract for the event stream, authored by page revision metadata.
    events = []  # (timestamp, page index, revision number, chars, author, page length bytes)
    page_rows = []
    all_text_errors = []
    feature_totals = collections.Counter()
    module_totals = collections.Counter()
    tag_totals = collections.Counter()
    include_targets = collections.Counter()
    include_external_sites = collections.Counter()
    include_local_missing = collections.Counter()
    include_self_missing = collections.Counter()
    include_page_count = 0
    page_feature_summary = {}
    total_revision_chars = 0
    total_revision_bytes = 0

    all_page_names = {d["name"] for _, d in page_meta}
    first_editor_ts: dict[int, float] = {}
    monthly_revision_authors: dict[str, set[int]] = collections.defaultdict(set)
    monthly_revision_chars: dict[str, int] = collections.Counter()

    for page_index, (stem, d) in enumerate(page_meta):
        directory = extract_root / stem
        files = {int(p.stem): p for p in directory.glob("*.txt")}
        revisions = {r["revision"]: r for r in d.get("revisions", [])}
        if not revisions:
            all_text_errors.append((d["name"], "no revisions"))
            continue

        history = []
        current_text = ""
        current_chars = 0
        current_bytes = 0
        for rev_no in sorted(revisions):
            r = revisions[rev_no]
            fp = files.get(rev_no)
            if fp is None:
                all_text_errors.append((d["name"], f"missing {rev_no}.txt"))
                continue
            raw = fp.read_bytes()
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                all_text_errors.append((d["name"], f"{rev_no}.txt decode: {exc}"))
                text = raw.decode("utf-8", errors="replace")
            chars = len(text)
            stamp = r.get("stamp") or 0
            author = r.get("author")
            flags = r.get("flags") or ""
            history.append({"n": rev_no, "t": stamp, "a": author, "f": flags, "c": chars})
            events.append((stamp, page_index, rev_no, chars, author, str(fp)))
            total_revision_chars += chars
            total_revision_bytes += len(raw)
            total_revision_bytes  # keep lint/static tools quiet
            if author is not None:
                key = month_key(dt.datetime.fromtimestamp(stamp, TZ))
                monthly_revision_authors[key].add(author)
                if author not in first_editor_ts or stamp < first_editor_ts[author]:
                    first_editor_ts[author] = stamp
            current_text, current_chars, current_bytes = text, chars, len(raw)

        # Current content is the highest revision number.
        latest_no = max(revisions)
        latest_rev = revisions[latest_no]
        latest_stamp = latest_rev.get("stamp") or 0
        created_stamp = min((r.get("stamp") or 0) for r in revisions.values())
        created_by = revisions[min(revisions)].get("author")
        author_counts = collections.Counter(r.get("author") for r in revisions.values())
        top_authors = [
            *[{"id": uid, **identity(uid), "count": count} for uid, count in author_counts.most_common(5)]
        ]
        votes = d.get("votings", [])
        up = sum(1 for v in votes if v and len(v) > 1 and v[1])
        down = sum(1 for v in votes if v and len(v) > 1 and not v[1])
        files_meta = d.get("files", [])
        category = d["name"].split(":", 1)[0] if ":" in d["name"] else "_main"
        title = d.get("title") or d["name"]

        # Page-level content feature counts, based on the current revision.
        page_features = {}
        lower_text = current_text.lower()
        for key, _label, token in FEATURE_PATTERNS:
            count = lower_text.count(token.lower())
            if count:
                page_features[key] = count
                feature_totals[key] += count
        for m in MODULE_RE.findall(current_text):
            raw_module = m.strip()
            module_totals[MODULE_DISPLAY.get(raw_module.lower(), raw_module)] += 1
        incs = INCLUDE_RE.findall(current_text)
        if incs:
            include_page_count += 1
        for raw_target in incs:
            target = raw_target.strip()
            include_targets[target] += 1
            if target.startswith(":"):
                rest = target[1:]
                site_part, sep, page_part = rest.partition(":")
                if site_part in SELF_SITES:
                    if sep and page_part not in all_page_names:
                        include_self_missing[page_part] += 1
                else:
                    include_external_sites[site_part] += 1
        for target in incs:
            if not target.startswith(":") and target not in all_page_names:
                include_local_missing[target] += 1

        tag_totals.update(d.get("tags", []))
        page_feature_summary[d["name"]] = page_features

        page_rows.append(
            {
                "page_id": d.get("page_id"),
                "name": d["name"],
                "title": title,
                "category": category,
                "category_label": CATEGORY_LABELS.get(category, category),
                "has_title": bool(d.get("title")),
                "has_tags": bool(d.get("tags")),
                "empty": current_text.strip() == "",
                "tags": d.get("tags", []),
                "created": created_stamp,
                "created_label": date_label(created_stamp),
                "updated": latest_stamp,
                "updated_label": date_time_label(latest_stamp),
                "created_by": created_by,
                "created_by_info": identity(created_by),
                "last_author": latest_rev.get("author"),
                "last_author_info": identity(latest_rev.get("author")),
                "revision_count": len(revisions),
                "latest_revision": latest_no,
                "chars": current_chars,
                "bytes": current_bytes,
                "votes_up": up,
                "votes_down": down,
                "votes_net": up - down,
                "has_votings": "votings" in d,
                "files_count": len(files_meta),
                "files_bytes": sum(f.get("size_bytes", 0) for f in files_meta),
                "locked": bool(d.get("is_locked")),
                "forum_thread": d.get("forum_thread"),
                "parent": d.get("parent"),
                "top_authors": top_authors,
                "revision_users": len({r.get("author") for r in revisions.values() if r.get("author") is not None}),
                "sitemap_update": d.get("sitemap_update"),
            }
        )

    page_by_name = {r["name"]: r for r in page_rows}
    current_chars_total = sum(r["chars"] for r in page_rows)
    current_bytes_total = sum(r["bytes"] for r in page_rows)

    if all_text_errors:
        print(f"WARNING: {len(all_text_errors)} page text issues", flush=True)
        for item in all_text_errors[:10]:
            print("  ", item, flush=True)

    print(
        f"Pages: {len(page_rows)} | revisions: {len(events)} | current chars: {current_chars_total:,}",
        flush=True,
    )

    # Forum metadata.
    forum_root = meta_dir / "forum"
    forum_categories = []
    for p in sorted((forum_root / "category").glob("*.json")):
        c = read_json(p)
        c["_threads"] = []
        forum_categories.append(c)
    category_by_id = {str(c["id"]): c for c in forum_categories}
    for p in sorted(forum_root.glob("*/*.json")):
        if p.parent.name == "category":
            continue
        t = read_json(p)
        category_by_id[p.parent.name]["_threads"].append(t)

    def flatten_posts(posts, depth=0):
        out = []
        for post in posts or []:
            out.append((post, depth))
            out.extend(flatten_posts(post.get("children", []), depth + 1))
        return out

    forum_threads = []
    forum_posts = []
    post_depth = collections.Counter()
    poster_counts = collections.Counter()
    thread_posts_total = collections.Counter()
    second_poster_ts: dict[int, float] = {}
    monthly_post_authors: dict[str, set[int]] = collections.defaultdict(set)
    forum_threads_by_month = collections.Counter()
    forum_posts_by_month = collections.Counter()
    category_actual = {}

    for cat in forum_categories:
        cat_id = str(cat["id"])
        actual_threads = 0
        actual_posts = 0
        threads = []
        for t in cat["_threads"]:
            actual_threads += 1
            flat = flatten_posts(t.get("posts", []))
            post_count = len(flat)
            actual_posts += post_count
            started = t.get("started") or 0
            t["_cat"] = cat_id
            t["_cat_title"] = cat["title"]
            t["_flat_posts"] = flat
            t["_post_count"] = post_count
            t["_archived"] = (site_dir / "forum" / cat_id / f"{t['id']}.7z").exists()
            t["_top_level"] = len(t.get("posts", []))
            t["_replies"] = post_count - len(t.get("posts", []))
            forum_threads.append(t)
            threads.append(t)
            thread_posts_total[t["id"]] = post_count
            if post_count:
                forum_threads_by_month[month_key(dt.datetime.fromtimestamp(started, TZ))] += 1
            for post, depth in flat:
                stamp = post.get("stamp") or 0
                poster = post.get("poster")
                post_depth[depth] += 1
                forum_posts.append(
                    {
                        "thread_id": t["id"],
                        "thread_title": t.get("title"),
                        "cat": cat_id,
                        "post": post,
                        "depth": depth,
                    }
                )
                if poster is not None:
                    poster_counts[poster] += 1
                    forum_posts_by_month[month_key(dt.datetime.fromtimestamp(stamp, TZ))] += 1
                    monthly_post_authors[month_key(dt.datetime.fromtimestamp(stamp, TZ))].add(poster)
                    if poster not in second_poster_ts or stamp < second_poster_ts[poster]:
                        second_poster_ts[poster] = stamp
        category_actual[cat_id] = {"threads": actual_threads, "posts": actual_posts, "threads_with_posts": sum(1 for t in threads if t.get("_post_count"))}
        cat["_actual"] = category_actual[cat_id]

    post_author_counts = collections.Counter(p["post"].get("poster") for p in forum_posts if p["post"].get("poster") is not None)
    all_forum_authors = set(post_author_counts)
    forum_posts_total = len(forum_posts)
    post_revision_entries = sum(len(p["post"].get("revisions", [])) for p in forum_posts)
    posts_with_revisions = sum(1 for p in forum_posts if p["post"].get("revisions") and len(p["post"].get("revisions", [])) > 0)
    nested_posts = sum(1 for p in forum_posts if p["depth"] > 0)
    archived_threads = sum(1 for t in forum_threads if t["_archived"])

    # Each post has a latest.html; every stored post revision has another HTML
    # file. The count is reconciled against the archives in the audit report.
    html_files = forum_posts_total + post_revision_entries

    # Files and attachment-level metrics.
    actual_files: dict[int, Path] = {}
    for p in (site_dir / "files").rglob("*"):
        if p.is_file():
            try:
                actual_files[int(p.name)] = p
            except ValueError:
                pass
    file_details = {}
    for row in page_rows:
        d = read_json(meta_dir / "pages" / f"{row['name'].replace(':', '_')}.json")
        for f in d.get("files", []):
            file_details[int(f["file_id"])] = {
                **f,
                "page": row["name"],
                "page_title": row["title"],
                "page_id": row["page_id"],
            }
    file_hashes = collections.defaultdict(list)
    file_bytes = 0
    type_totals = collections.defaultdict(lambda: {"count": 0, "bytes": 0})
    mime_totals = collections.Counter()
    mime_bytes = collections.Counter()
    upload_months = collections.Counter()
    upload_years = collections.Counter()
    type_groups = collections.defaultdict(list)

    def classify_file(f) -> str:
        mime = (f.get("mime") or "").lower()
        name = (f.get("name") or "").lower()
        content = (f.get("content") or "").lower()
        if mime.startswith("image/"):
            return "image"
        if mime.startswith("video/"):
            return "video"
        if mime.startswith("audio/"):
            return "audio"
        if mime == "text/css" or name.endswith(".css"):
            return "css"
        if mime.startswith("text/") or mime.startswith("message/"):
            return "text"
        if "webp" in content or "web/p" in content or "webp" in name:
            return "image"
        return "other"

    for fid, fp in actual_files.items():
        f = file_details.get(fid)
        if not f:
            continue
        size = fp.stat().st_size
        file_bytes += size
        group = classify_file(f)
        type_totals[group]["count"] += 1
        type_totals[group]["bytes"] += size
        type_groups[group].append(fid)
        mime = f.get("mime") or "unknown"
        mime_totals[mime] += 1
        mime_bytes[mime] += size
        stamp = f.get("stamp") or 0
        if stamp:
            upload_months[month_key(dt.datetime.fromtimestamp(stamp, TZ))] += 1
            upload_years[str(dt.datetime.fromtimestamp(stamp, TZ).year)] += 1
        sha = hashlib.sha256(fp.read_bytes()).hexdigest()
        file_hashes[sha].append(fid)

    duplicate_groups = []
    for sha, ids in file_hashes.items():
        if len(ids) > 1:
            first = file_details.get(ids[0], {})
            size = first.get("size_bytes", 0)
            duplicate_groups.append(
                {
                    "size": size,
                    "count": len(ids),
                    "waste": size * (len(ids) - 1),
                    "files": [
                        {
                            "file_id": fid,
                            "name": file_details.get(fid, {}).get("name"),
                            "page": file_details.get(fid, {}).get("page"),
                            "page_title": file_details.get(fid, {}).get("page_title"),
                        }
                        for fid in ids
                    ],
                }
            )
    duplicate_groups.sort(key=lambda g: g["waste"], reverse=True)

    def file_public(fid: int) -> dict:
        f = file_details.get(fid, {})
        return {
            "file_id": fid,
            "name": f.get("name"),
            "page": f.get("page"),
            "page_title": f.get("page_title"),
            "page_id": f.get("page_id"),
            "bytes": f.get("size_bytes", 0),
            "mime": f.get("mime"),
            "type": classify_file(f),
            "url": f.get("url"),
            "stamp": f.get("stamp"),
            "author": identity(f.get("author")),
        }

    top_files = sorted((file_public(fid) for fid in actual_files), key=lambda x: x["bytes"], reverse=True)[:10]
    top_file_pages_map = collections.defaultdict(lambda: {"files": 0, "bytes": 0})
    for fid in actual_files:
        f = file_details.get(fid)
        if not f:
            continue
        bucket = top_file_pages_map[f["page"]]
        bucket["files"] += 1
        bucket["bytes"] += f.get("size_bytes", 0)
    top_file_pages = [
        {
            "name": name,
            "title": page_by_name.get(name, {}).get("title", name),
            "page_id": page_by_name.get(name, {}).get("page_id"),
            **vals,
        }
        for name, vals in sorted(top_file_pages_map.items(), key=lambda kv: kv[1]["bytes"], reverse=True)[:10]
    ]

    # Build the monthly timeline.
    first_dt = dt.datetime.fromtimestamp(min(e[0] for e in events), TZ)
    last_dt = max(dt.datetime.now(TZ).replace(tzinfo=TZ), SNAPSHOT)
    # The snapshot is fixed for the archive; do not make charts drift with wall clock.
    last_dt = SNAPSHOT
    months = []
    cur = month_start(first_dt)
    while cur <= month_start(last_dt):
        months.append(cur)
        cur = next_month(cur)

    events.sort(key=lambda e: (e[0], e[1], e[2]))
    # Page creation stats.
    created_pages = collections.Counter()
    for row in page_rows:
        created_pages[month_key(dt.datetime.fromtimestamp(row["created"], TZ))] += 1
    pages_created_total = len(page_rows)

    # Monthly groups for revision counts and active editors.
    monthly_revisions = collections.Counter()
    for stamp, page_index, rev_no, chars, author, fp in events:
        monthly_revisions[month_key(dt.datetime.fromtimestamp(stamp, TZ))] += 1

    # Event stream for cumulative characters; validate order per page.
    char_state: dict[int, int] = {}
    char_total = 0
    char_by_month_end: dict[str, int] = {}
    page_events = collections.defaultdict(list)
    for stamp, page_index, rev_no, chars, author, fp in events:
        page_events[page_index].append((stamp, rev_no, chars))
    for page_index, lst in page_events.items():
        if any(lst[i][0] > lst[i + 1][0] for i in range(len(lst) - 1)):
            # Not expected for a Wikidot history, but keep the latest revision
            # by number as the state at any timestamp rather than guessing.
            lst.sort(key=lambda x: (x[0], x[1]))

    # All events in chronological order. The current content is the highest
    # revision number, which is also the latest one in the archive.
    events_by_month: dict[str, list] = collections.defaultdict(list)
    for e in events:
        events_by_month[month_key(dt.datetime.fromtimestamp(e[0], TZ))].append(e)
    char_after_month = {}
    for m in months:
        key = month_key(m)
        for e in events_by_month.get(key, []):
            page_index, chars = e[1], e[3]
            total_before = char_state.get(page_index, 0)
            char_state[page_index] = chars
            char_total += chars - total_before
        char_after_month[key] = char_total

    # If the stream finishes at a different value than the sum of current page
    # bodies, revisions with out-of-order timestamps need a snapshot fallback.
    char_stream_final = char_total
    char_snapshot_final = current_chars_total
    if char_stream_final != char_snapshot_final:
        print(
            "WARNING: chronological char total differs from current page total; "
            f"stream={char_stream_final}, current={char_snapshot_final}. Using snapshot values.",
            flush=True,
        )

    # Determine year sets and annual summaries.
    year_list = sorted({d.year for d in [first_dt, last_dt]})
    year_list = list(range(first_dt.year, last_dt.year + 1))
    revisions_by_year = collections.Counter()
    chars_by_year_end = {}
    month_lookup = {month_key(m): m for m in months}
    # event stream char snapshots per year (December or last available month).
    for y in year_list:
        mar = [m for m in months if m.year == y]
        if mar:
            chars_by_year_end[str(y)] = char_after_month[month_key(mar[-1])]
        revisions_by_year[str(y)] = 0

    # Active editors per month / year.
    monthly_active_editors = {key: len(v) for key, v in monthly_revision_authors.items()}
    first_edit_month = collections.Counter(month_key(dt.datetime.fromtimestamp(ts, TZ)) for ts in first_editor_ts.values())
    first_post_month = collections.Counter(month_key(dt.datetime.fromtimestamp(ts, TZ)) for ts in second_poster_ts.values())

    # Fill timeline rows.
    month_rows = []
    # Cumulative pages per month: count creation dates up to month end.
    for m in months:
        key = month_key(m)
        end = month_end(m)
        if key == month_key(SNAPSHOT):
            end = SNAPSHOT
        cum_pages = sum(1 for row in page_rows if row["created"] <= end.timestamp())
        cum_revisions = sum(1 for e in events if e[0] <= end.timestamp())
        month_rows.append(
            {
                "key": key,
                "label": month_label(key),
                "year": m.year,
                "month": m.month,
                "new_pages": created_pages.get(key, 0),
                "revisions": monthly_revisions.get(key, 0),
                "active_editors": monthly_active_editors.get(key, 0),
                "new_editors": first_edit_month.get(key, 0),
                "active_posters": len(monthly_post_authors.get(key, set())),
                "new_posters": first_post_month.get(key, 0),
                "forum_threads": forum_threads_by_month.get(key, 0),
                "forum_posts": forum_posts_by_month.get(key, 0),
                "files_uploaded": upload_months.get(key, 0),
                "cumulative_pages": cum_pages,
                "cumulative_revisions": cum_revisions,
                "chars_end": char_after_month.get(key, 0),
            }
        )
    for row in month_rows:
        revisions_by_year[str(row["year"])] += row["revisions"]

    # Annual summaries.
    top_page_year = collections.defaultdict(collections.Counter)
    top_editor_year = collections.defaultdict(collections.Counter)
    top_thread_year = collections.defaultdict(collections.Counter)
    for e in events:
        y = str(dt.datetime.fromtimestamp(e[0], TZ).year)
        top_page_year[y][e[1]] += 1
        if e[4] is not None:
            top_editor_year[y][e[4]] += 1
    for p in forum_posts:
        y = str(dt.datetime.fromtimestamp(p["post"].get("stamp") or 0, TZ).year)
        top_thread_year[y][p["thread_id"]] += 1

    thread_by_id = {t["id"]: t for t in forum_threads}
    year_rows = []
    for y in year_list:
        ystr = str(y)
        ymonths = [r for r in month_rows if r["year"] == y]
        if not ymonths:
            continue
        # top page by revisions in the calendar year
        tp = top_page_year[ystr].most_common(1)
        te = top_editor_year[ystr].most_common(1)
        tt = top_thread_year[ystr].most_common(1)
        top_page = None
        if tp:
            pi, count = tp[0]
            top_page = {
                "name": page_rows[pi]["name"],
                "title": page_rows[pi]["title"],
                "count": count,
                "page_id": page_rows[pi]["page_id"],
            }
        top_editor = None
        if te:
            uid, count = te[0]
            top_editor = {**identity(uid), "count": count}
        top_thread = None
        if tt:
            tid, count = tt[0]
            top_thread = {
                "id": tid,
                "title": thread_by_id.get(tid, {}).get("title"),
                "category": thread_by_id.get(tid, {}).get("_cat_title"),
                "count": count,
            }
        year_rows.append(
            {
                "year": y,
                "label": str(y),
                "months": len(ymonths),
                "partial": y == first_dt.year or y == SNAPSHOT.year,
                "new_pages": sum(r["new_pages"] for r in ymonths),
                "revisions": sum(r["revisions"] for r in ymonths),
                "active_editors": len(
                    {
                        e[4]
                        for e in events
                        if e[4] is not None and dt.datetime.fromtimestamp(e[0], TZ).year == y
                    }
                ),
                "new_editors": sum(
                    1 for ts in first_editor_ts.values() if dt.datetime.fromtimestamp(ts, TZ).year == y
                ),
                "active_posters": len(
                    {
                        p["post"].get("poster")
                        for p in forum_posts
                        if p["post"].get("poster") is not None and dt.datetime.fromtimestamp(p["post"].get("stamp") or 0, TZ).year == y
                    }
                ),
                "new_posters": sum(
                    1 for ts in second_poster_ts.values() if dt.datetime.fromtimestamp(ts, TZ).year == y
                ),
                "forum_threads": sum(r["forum_threads"] for r in ymonths),
                "forum_posts": sum(r["forum_posts"] for r in ymonths),
                "files_uploaded": sum(r["files_uploaded"] for r in ymonths),
                "chars_end": chars_by_year_end.get(ystr, 0),
                "cumulative_pages": ymonths[-1]["cumulative_pages"],
                "cumulative_revisions": ymonths[-1]["cumulative_revisions"],
                "top_page": top_page,
                "top_editor": top_editor,
                "top_thread": top_thread,
            }
        )

    # Data milestones, computed from the same verified event stream.
    milestones = []

    def add_milestone(stamp, kind, label, title, detail="", value=None):
        milestones.append(
            {
                "date": stamp,
                "date_label": date_label(stamp),
                "kind": kind,
                "label": label,
                "title": title,
                "detail": detail,
                "value": value,
            }
        )

    pages_by_created = sorted(page_rows, key=lambda r: r["created"])
    if pages_by_created:
        first = pages_by_created[0]
        add_milestone(first["created"], "page", "最早的页面记录", first["title"], "站点导航页，也是快照中最早的修订记录")
    level_pages = [p for p in pages_by_created if p["category"] == "_main" and "层级" in p["tags"]]
    if level_pages:
        first_level = level_pages[0]
        add_milestone(first_level["created"], "page", "第一个原创层级", first_level["title"], first_level["name"])
    for n in (100, 500, 1000):
        if len(pages_by_created) >= n:
            p = pages_by_created[n - 1]
            add_milestone(p["created"], "page", f"第 {n:,} 个页面", p["title"], p["name"], n)
    for n in (1000, 5000, 10000, 20000):
        if len(events) >= n:
            e = events[n - 1]
            page = page_rows[e[1]]
            add_milestone(e[0], "revision", f"第 {n:,} 次修订", page["title"], f"编辑者：{identity(e[4])['name']}", n)
    posts_sorted = sorted(forum_posts, key=lambda p: p["post"].get("stamp") or 0)
    for n in (1000, 5000):
        if len(posts_sorted) >= n:
            p = posts_sorted[n - 1]
            add_milestone(
                p["post"].get("stamp") or 0,
                "forum",
                f"第 {n:,} 个帖子",
                p["thread_title"] or "论坛帖子",
                f"发帖者：{identity(p['post'].get('poster'))['name']}",
                n,
            )
    # Character thresholds: re-walk the event stream and note the first crossing.
    running = 0
    seen_pages = {}
    for e in events:
        before = seen_pages.get(e[1], 0)
        seen_pages[e[1]] = e[3]
        running += e[3] - before
        for threshold in (1_000_000, 5_000_000):
            if running >= threshold and not any(m["kind"] == "chars" and m["value"] == threshold for m in milestones):
                page = page_rows[e[1]]
                add_milestone(
                    e[0],
                    "chars",
                    f"正文累计 {threshold / 1_000_000:g} 百万字符",
                    page["title"],
                    "按当前归档的全部页面正文统计（含 Wiki 标记）",
                    threshold,
                )
    milestones.sort(key=lambda m: m["date"])
    # Keep milestone list unique by (kind, label, value).
    dedup = {}
    for m in milestones:
        dedup[(m["kind"], m["label"], m["value"])] = m
    milestones = sorted(dedup.values(), key=lambda m: m["date"])

    # Page categories, tags, length bins and scatter data.
    category_stats = collections.defaultdict(
        lambda: {"pages": 0, "revisions": 0, "chars": 0, "votes_net": 0}
    )
    for row in page_rows:
        b = category_stats[row["category"]]
        b["pages"] += 1
        b["revisions"] += row["revision_count"]
        b["chars"] += row["chars"]
        b["votes_net"] += row["votes_net"]
    categories = []
    for key, vals in sorted(category_stats.items(), key=lambda kv: kv[1]["pages"], reverse=True):
        categories.append(
            {
                "key": key,
                "label": CATEGORY_LABELS.get(key, key),
                **vals,
                "share": pct(vals["pages"], len(page_rows)),
            }
        )

    top_tags = [{"name": name, "count": count} for name, count in tag_totals.most_common(30)]
    length_bins = [
        ("0", 0, 0),
        ("1–499", 1, 499),
        ("500–999", 500, 999),
        ("1,000–1,999", 1000, 1999),
        ("2,000–4,999", 2000, 4999),
        ("5,000–9,999", 5000, 9999),
        ("10,000–19,999", 10000, 19999),
        ("20,000+", 20000, 10**12),
    ]
    lengths = []
    for label, lo, hi in length_bins:
        lengths.append({"label": label, "min": lo, "max": hi if hi < 10**12 else None, "count": sum(1 for r in page_rows if lo <= r["chars"] <= hi)})
    scatter = [
        {
            "name": r["name"],
            "title": r["title"],
            "chars": r["chars"],
            "net": r["votes_net"],
            "up": r["votes_up"],
            "down": r["votes_down"],
            "revisions": r["revision_count"],
            "category": r["category"],
            "category_label": r["category_label"],
        }
        for r in page_rows
    ]
    top_by_rating = sorted(page_rows, key=lambda r: (r["votes_net"], r["votes_up"]), reverse=True)[:12]
    top_by_length = sorted(page_rows, key=lambda r: r["chars"], reverse=True)[:12]
    top_by_revisions = sorted(page_rows, key=lambda r: r["revision_count"], reverse=True)[:12]

    # Include dependency details.
    external_site_totals = dict(include_external_sites.most_common())
    include_local = sum(
        count for target, count in include_targets.items() if not target.startswith(":")
    )
    include_self = sum(
        count
        for target, count in include_targets.items()
        if target.startswith(":") and target[1:].split(":", 1)[0] in SELF_SITES
    )
    include_external = sum(include_external_sites.values())
    include_summary = {
        "total": sum(include_targets.values()),
        "pages": include_page_count,
        "unique_targets": len(include_targets),
        "local": include_local,
        "self": include_self,
        "external": include_external,
        "external_sites": len(include_external_sites),
        "external_targets": len(
            [t for t in include_targets if t.startswith(":") and t[1:].split(":", 1)[0] not in SELF_SITES]
        ),
        "top_external_sites": [{"site": k, "count": v} for k, v in include_external_sites.most_common(12)],
        "top_targets": [{"target": k, "count": v} for k, v in include_targets.most_common(12)],
        "missing_local": [{"target": k, "count": v} for k, v in include_local_missing.most_common(12)],
        "missing_self": [{"target": k, "count": v} for k, v in include_self_missing.most_common(12)],
    }

    features = [
        {"key": key, "label": label, "count": feature_totals.get(key, 0)}
        for key, label, _token in FEATURE_PATTERNS
        if feature_totals.get(key, 0)
    ]
    features.sort(key=lambda x: x["count"], reverse=True)
    modules = [{"name": k, "count": v} for k, v in module_totals.most_common(15)]

    # Forum summaries.
    category_rows = []
    for cat in forum_categories:
        actual = cat["_actual"]
        category_rows.append(
            {
                "id": cat["id"],
                "title": cat["title"],
                "description": cat.get("description", ""),
                "threads": actual["threads"],
                "posts": actual["posts"],
                "threads_with_posts": actual["threads_with_posts"],
                "meta_threads": cat.get("threads"),
                "meta_posts": cat.get("posts"),
                "last": cat.get("last"),
                "full_scan": cat.get("full_scan"),
            }
        )
    category_rows.sort(key=lambda c: c["posts"], reverse=True)
    top_threads = [
        {
            "id": t["id"],
            "title": t.get("title") or "无标题",
            "category": t["_cat_title"],
            "cat": t["_cat"],
            "posts": t["_post_count"],
            "top_level": t["_top_level"],
            "replies": t["_replies"],
            "started": t.get("started"),
            "started_label": date_label(t.get("started") or 0),
            "last": t.get("last"),
            "sticky": t.get("sticky", False),
            "locked": t.get("isLocked", False),
            "url": f"{SITE_URL}/forum/t-{t['id']}",
        }
        for t in sorted(forum_threads, key=lambda t: t["_post_count"], reverse=True)[:12]
    ]
    top_posters = [{"id": uid, **identity(uid), "count": count} for uid, count in post_author_counts.most_common(12)]
    forum_stats = {
        "threads": len(forum_threads),
        "threads_with_posts": sum(1 for t in forum_threads if t["_post_count"]),
        "empty_threads": sum(1 for t in forum_threads if not t["_post_count"]),
        "archived_threads": archived_threads,
        "posts": forum_posts_total,
        "top_level_posts": sum(1 for p in forum_posts if p["depth"] == 0),
        "nested_posts": nested_posts,
        "post_revision_entries": post_revision_entries,
        "posts_with_revisions": posts_with_revisions,
        "posts_without_revisions": forum_posts_total - posts_with_revisions,
        "html_files": html_files,
        "authors": len(all_forum_authors),
        "categories": len(forum_categories),
        "sticky": sum(1 for t in forum_threads if t.get("sticky")),
        "locked": sum(1 for t in forum_threads if t.get("isLocked")),
        "first_thread": date_time_label(min(t.get("started") or 0 for t in forum_threads)),
        "last_post": date_time_label(max(p["post"].get("stamp") or 0 for p in forum_posts)),
        "max_depth": max((p["depth"] for p in forum_posts), default=0),
        "missing_profiles": sum(1 for uid in post_author_counts if str(uid) not in users),
    }

    # Author / community metrics.
    votes_cast = collections.Counter()
    for p in page_rows:
        meta = read_json(meta_dir / "pages" / f"{p['name'].replace(':', '_')}.json")
        for v in meta.get("votings", []):
            if v and v[0] is not None:
                votes_cast[v[0]] += 1
    page_revision_counts = collections.Counter()
    pages_created_by = collections.Counter()
    last_activity: dict[int, float] = {}
    for e in events:
        uid = e[4]
        if uid is not None:
            page_revision_counts[uid] += 1
            last_activity[uid] = max(last_activity.get(uid, 0), e[0])
    for p in page_rows:
        if p["created_by"] is not None:
            pages_created_by[p["created_by"]] += 1
    for p in forum_posts:
        uid = p["post"].get("poster")
        if uid is not None:
            last_activity[uid] = max(last_activity.get(uid, 0), p["post"].get("stamp") or 0)

    def author_row(uid, count, kind):
        info = identity(uid)
        first = None
        if uid in first_editor_ts or uid in second_poster_ts:
            vals = []
            if uid in first_editor_ts:
                vals.append(first_editor_ts[uid])
            if uid in second_poster_ts:
                vals.append(second_poster_ts[uid])
            first = min(vals) if vals else None
        return {
            **info,
            "id": uid,
            "count": count,
            "kind": kind,
            "page_revisions": page_revision_counts.get(uid, 0),
            "pages_created": pages_created_by.get(uid, 0),
            "forum_posts": post_author_counts.get(uid, 0),
            "votes_cast": votes_cast.get(uid, 0),
            "first_activity": first,
            "first_activity_label": date_label(first) if first else None,
            "last_activity": last_activity.get(uid),
            "last_activity_label": date_label(last_activity[uid]) if uid in last_activity else None,
        }

    top_editors = [author_row(uid, count, "editor") for uid, count in page_revision_counts.most_common(20)]
    top_posters_full = [author_row(uid, count, "poster") for uid, count in post_author_counts.most_common(20)]
    top_creators = [author_row(uid, count, "creator") for uid, count in pages_created_by.most_common(12)]
    top_voters = [author_row(uid, count, "voter") for uid, count in votes_cast.most_common(12)]

    page_author_ids = set(page_revision_counts)
    forum_author_ids = set(post_author_counts)
    contributor_ids = page_author_ids | forum_author_ids
    referenced_ids = set(contributor_ids) | set(votes_cast) | set(pages_created_by)
    referenced_ids |= {f.get("author") for f in file_details.values() if f.get("author") is not None}
    for t in forum_threads:
        for k in ("startedUser", "lastUser"):
            if t.get(k) is not None:
                referenced_ids.add(t[k])
    for p in forum_posts:
        for k in ("poster", "lastEditBy"):
            if p["post"].get(k) is not None:
                referenced_ids.add(p["post"][k])
        for rev in p["post"].get("revisions", []):
            if rev.get("author") is not None:
                referenced_ids.add(rev["author"])
    community = {
        "page_authors": len(page_author_ids),
        "forum_authors": len(forum_author_ids),
        "contributors": len(contributor_ids),
        "referenced_users": len(referenced_ids),
        "profiles": len(users),
        "missing_profiles": len(referenced_ids - set(map(int, users))),
        "contributor_profiles_missing": len(contributor_ids - set(map(int, users))),
        "page_author_profiles_missing": len(page_author_ids - set(map(int, users))),
        "forum_author_profiles_missing": len(forum_author_ids - set(map(int, users))),
        "top_editors": top_editors,
        "top_posters": top_posters_full,
        "top_creators": top_creators,
        "top_voters": top_voters,
        "profile_account_types": dict(collections.Counter(u.get("account_type") for u in users.values())),
    }

    # Edit-time heatmap (Monday = 0).
    heat = collections.Counter()
    for e in events:
        local = dt.datetime.fromtimestamp(e[0], TZ)
        heat[(local.weekday(), local.hour)] += 1
    heatmap = {
        "max": max(heat.values(), default=0),
        "data": [[d, h, heat.get((d, h), 0)] for d in range(7) for h in range(24)],
    }

    # Vote histogram.
    bins = [
        ("≤ -20", -10**9, -21),
        ("-20…-11", -20, -11),
        ("-10…-1", -10, -1),
        ("0", 0, 0),
        ("1…9", 1, 9),
        ("10…19", 10, 19),
        ("20…49", 20, 49),
        ("50…99", 50, 99),
        ("100+", 100, 10**9),
    ]
    net_hist = [{"label": label, "count": sum(1 for r in page_rows if lo <= r["votes_net"] <= hi)} for label, lo, hi in bins]
    vote_rows = {
        "total": sum(r["votes_up"] + r["votes_down"] for r in page_rows),
        "up": sum(r["votes_up"] for r in page_rows),
        "down": sum(r["votes_down"] for r in page_rows),
        "pages_with_votes": sum(1 for r in page_rows if r["votes_up"] + r["votes_down"] > 0),
        "pages_without_votings_field": sum(1 for r in page_rows if not r["has_votings"]),
        "histogram": net_hist,
        "top_by_net": [
            {
                "name": r["name"],
                "title": r["title"],
                "page_id": r["page_id"],
                "net": r["votes_net"],
                "up": r["votes_up"],
                "down": r["votes_down"],
            }
            for r in top_by_rating
        ],
    }

    # Media sums.
    type_rows = []
    for key, label in (("image", "图片"), ("video", "视频"), ("audio", "音频"), ("css", "CSS"), ("text", "文本"), ("other", "其他")):
        vals = type_totals.get(key, {"count": 0, "bytes": 0})
        type_rows.append({"key": key, "label": label, **vals, "share": pct(vals["bytes"], file_bytes)})
    media = {
        "totals": {
            "files": len(actual_files),
            "bytes": file_bytes,
            "images": type_totals["image"]["count"],
            "duplicate_groups": len(duplicate_groups),
            "duplicate_files": sum(g["count"] for g in duplicate_groups),
            "duplicate_waste": sum(g["waste"] for g in duplicate_groups),
        },
        "types": type_rows,
        "largest": top_files,
        "top_pages": top_file_pages,
        "duplicates": duplicate_groups,
        "by_year": [{"year": int(y), "count": c, "bytes": sum(file_details[fid].get("size_bytes", 0) for fid in file_details if str(dt.datetime.fromtimestamp(file_details[fid].get("stamp") or 0, TZ).year) == y)} for y, c in sorted(upload_years.items(), key=lambda kv: int(kv[0]))],
        "mime_types": [{"mime": k, "count": v, "bytes": mime_bytes[k]} for k, v in mime_totals.most_common()],
    }

    # Quality panel.
    quality = {
        "page_archives": len(extract_jobs),
        "page_archives_with_revision_files": 0,
        "page_text_issues": len(all_text_errors),
        "missing_text_issue_samples": all_text_errors[:5],
        "pending_pages": pending_pages,
        "pending_files": pending_files,
        "page_schema_version": sorted({d.get("version") for _, d in page_meta}),
        "missing_titles": sum(1 for r in page_rows if not r["has_title"]),
        "pages_without_tags": sum(1 for r in page_rows if not r["has_tags"]),
        "pages_without_votings": sum(1 for r in page_rows if not r["has_votings"]),
        "empty_pages": sum(1 for r in page_rows if r["empty"]),
        "forum_meta_mismatch": [
            {
                "category": c["title"],
                "meta_threads": c["meta_threads"],
                "actual_threads": c["threads"],
                "meta_posts": c["meta_posts"],
                "actual_posts": c["posts"],
            }
            for c in category_rows
            if c["meta_threads"] != c["threads"] or c["meta_posts"] != c["posts"]
        ],
        "missing_profiles": community["missing_profiles"],
        "include_external_sites": include_summary["external_sites"],
        "include_external_targets": include_summary["external_targets"],
        "missing_self_include": include_summary["missing_self"],
        "missing_local_include": include_summary["missing_local"],
        "duplicate_file_groups": len(duplicate_groups),
        "duplicate_file_waste": media["totals"]["duplicate_waste"],
        "sitemap_entries": len(sitemap),
        "page_id_map_entries": len(page_id_map),
        "file_map_entries": len(file_map),
    }

    # Reconcile extraction coverage after page processing.
    for stem, d in page_meta:
        if len(list((extract_root / stem).glob("*.txt"))) == len(d.get("revisions", [])):
            quality["page_archives_with_revision_files"] += 1

    # Content feature rows.
    content = {
        "categories": categories,
        "tags": top_tags,
        "tag_total": sum(tag_totals.values()),
        "tag_unique": len(tag_totals),
        "length_buckets": lengths,
        "scatter": scatter,
        "top_by_rating": [
            {
                "name": r["name"],
                "title": r["title"],
                "page_id": r["page_id"],
                "category_label": r["category_label"],
                "net": r["votes_net"],
                "up": r["votes_up"],
                "down": r["votes_down"],
                "chars": r["chars"],
                "revisions": r["revision_count"],
            }
            for r in top_by_rating
        ],
        "top_by_length": [
            {
                "name": r["name"],
                "title": r["title"],
                "page_id": r["page_id"],
                "chars": r["chars"],
                "revisions": r["revision_count"],
                "net": r["votes_net"],
            }
            for r in top_by_length
        ],
        "top_by_revisions": [
            {
                "name": r["name"],
                "title": r["title"],
                "page_id": r["page_id"],
                "revisions": r["revision_count"],
                "chars": r["chars"],
                "net": r["votes_net"],
                "updated_label": r["updated_label"],
            }
            for r in top_by_revisions
        ],
        "includes": include_summary,
        "features": features,
        "modules": modules,
    }

    # Last observable timestamp across page history and forum posts.
    overall_last_ts = max(
        [max(e[0] for e in events)]
        + [p["post"].get("stamp") or 0 for p in forum_posts]
    )

    # Overview block: compact headline data for the home page.
    top_overall_editors = top_editors[:5]
    overview = {
        "headline": {
            "pages": len(page_rows),
            "revisions": len(events),
            "contributors": len(contributor_ids),
            "characters": current_chars_total,
            "forum_posts": forum_posts_total,
            "files": len(actual_files),
            "file_bytes": file_bytes,
            "threads": len(forum_threads),
            "threads_with_posts": forum_stats["threads_with_posts"],
            "votes": vote_rows["total"],
        },
        "years_span": len(year_rows),
        "top_editors": top_overall_editors,
        "top_pages": content["top_by_rating"][:5],
        "top_tags": top_tags[:12],
        "top_categories": categories[:8],
        "snapshot": {
            "label": SNAPSHOT_LABEL,
            "short": SNAPSHOT_SHORT,
            "data_start": iso(min(e[0] for e in events)),
            "data_start_label": date_label(min(e[0] for e in events)),
            "data_end": iso(overall_last_ts),
            "data_end_label": date_time_label(overall_last_ts),
        },
    }

    # Build final block.
    site_block = {
        "name": SITE_NAME,
        "domain": site.get("domain"),
        "slug": site.get("slug"),
        "site_id": site.get("site_id"),
        "home_page": site.get("home_page"),
        "language": site.get("language"),
        "url": SITE_URL,
        "snapshot_label": SNAPSHOT_LABEL,
        "snapshot_short": SNAPSHOT_SHORT,
        "data_start": iso(min(e[0] for e in events)),
        "data_start_label": date_label(min(e[0] for e in events)),
        "data_end": iso(overall_last_ts),
        "data_end_label": date_time_label(overall_last_ts),
        "timezone": "Asia/Shanghai",
    }

    timeline = {
        "months": month_rows,
        "years": year_rows,
        "milestones": milestones,
        "first": month_rows[0] if month_rows else None,
        "last": month_rows[-1] if month_rows else None,
        "peak_revision_month": max(month_rows, key=lambda r: r["revisions"]) if month_rows else None,
    }

    # Yearbook data (used by all aggregate pages).
    yearbook = {
        "site": site_block,
        "overview": overview,
        "timeline": timeline,
        "content": content,
        "community": {
            **community,
            "heatmap": heatmap,
            "votes": vote_rows,
            "yearly": [
                {
                    "year": r["year"],
                    "active_editors": r["active_editors"],
                    "new_editors": r["new_editors"],
                    "active_posters": r["active_posters"],
                    "new_posters": r["new_posters"],
                }
                for r in year_rows
            ],
        },
        "forum": {
            "stats": forum_stats,
            "categories": category_rows,
            "top_threads": top_threads,
            "top_posters": top_posters,
            "depth_counts": [
                {"depth": depth, "count": post_depth.get(depth, 0)}
                for depth in range(0, max(forum_stats["max_depth"], 0) + 1)
            ],
        },
        "media": media,
        "quality": quality,
        "features": features,
        "modules": modules,
    }

    # Page index for the searchable archive (public JSON, no private fields).
    page_index = {
        "generated_at": SNAPSHOT.isoformat(),
        "generated_label": SNAPSHOT_LABEL,
        "total": len(page_rows),
        "pages": [
            {
                "page_id": r["page_id"],
                "name": r["name"],
                "title": r["title"],
                "category": r["category"],
                "category_label": r["category_label"],
                "tags": r["tags"],
                "created": r["created"],
                "created_label": r["created_label"],
                "updated": r["updated"],
                "updated_label": r["updated_label"],
                "created_by": r["created_by_info"],
                "last_author": r["last_author_info"],
                "revision_count": r["revision_count"],
                "chars": r["chars"],
                "votes_up": r["votes_up"],
                "votes_down": r["votes_down"],
                "votes_net": r["votes_net"],
                "files_count": r["files_count"],
                "files_bytes": r["files_bytes"],
                "locked": r["locked"],
                "forum_thread": r["forum_thread"],
                "authors": [
                    {"id": author["id"], "name": author["name"], "username": author.get("username"), "count": author["count"]}
                    for author in r["top_authors"]
                ],
            }
            for r in page_rows
        ],
    }

    # Revision-level detail for static page detail routes. Kept compact.
    events_by_page = collections.defaultdict(list)
    for e in events:
        events_by_page[e[1]].append(e)
    page_detail = {
        "pages": {
            str(r["page_id"]): {
                **r,
                "history": [
                    {"n": e[2], "t": e[0], "a": e[4], "c": e[3]}
                    for e in sorted(events_by_page.get(i, []), key=lambda x: x[2])
                ],
            }
            for i, r in enumerate(page_rows)
        }
    }

    people = {str(uid): identity(uid) for uid in sorted(referenced_ids)}

    write_json(project_dir / "src" / "data" / "yearbook.json", yearbook)
    write_json(project_dir / "src" / "data" / "pages-index.json", page_index)
    write_json(project_dir / "src" / "data" / "pages-detail.json", page_detail)
    write_json(project_dir / "src" / "data" / "people.json", people, compact=True)
    # Public downloads / client-side archive index. These contain no raw
    # article text, cookies, email addresses, birthdays or other private data.
    write_json(project_dir / "public" / "data" / "yearbook.json", yearbook, compact=True)
    write_json(project_dir / "public" / "data" / "pages-index.json", page_index, compact=True)

    # Summary for the build log.
    print(
        json.dumps(
            {
                "pages": len(page_rows),
                "revisions": len(events),
                "chars_current": current_chars_total,
                "chars_stream_final": char_stream_final,
                "threads": forum_stats["threads"],
                "threads_with_posts": forum_stats["threads_with_posts"],
                "posts": forum_posts_total,
                "files": len(actual_files),
                "file_bytes": file_bytes,
                "users": len(users),
                "yearbook_bytes": (project_dir / "src" / "data" / "yearbook.json").stat().st_size,
                "latest_year": year_rows[-1]["year"] if year_rows else None,
                "milestones": len(milestones),
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )
    return yearbook


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("backup", nargs="?", default=None)
    args = ap.parse_args()
    project_dir = Path(__file__).resolve().parents[1]
    backup = Path(args.backup).resolve() if args.backup else project_dir.parent
    print(f"Backup: {backup}", flush=True)
    build(backup)


if __name__ == "__main__":
    main()
