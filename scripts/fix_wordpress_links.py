#!/usr/bin/env python3
"""Replace WordPress page-ID links with the exported site's canonical URLs.

The export includes links such as ``https://washdish.github.io/?page_id=2089``.
The script derives the ID-to-URL mapping from each exported page's canonical
and shortlink metadata, then updates HTML files in place.

Run from the top dir:
  python3 scripts/fix_wordpress_links.py
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit


SHORTLINK_RE = re.compile(
    r'<link\s+[^>]*rel=["\']shortlink["\'][^>]*href=["\']([^"\']+)["\']',
    re.IGNORECASE,
)
SHORTLINK_REVERSE_RE = re.compile(
    r'<link\s+[^>]*href=["\']([^"\']+)["\'][^>]*rel=["\']shortlink["\']',
    re.IGNORECASE,
)
CANONICAL_RE = re.compile(
    r'<link\s+[^>]*rel=["\']canonical["\'][^>]*href=["\']([^"\']+)["\']',
    re.IGNORECASE,
)
CANONICAL_REVERSE_RE = re.compile(
    r'<link\s+[^>]*href=["\']([^"\']+)["\'][^>]*rel=["\']canonical["\']',
    re.IGNORECASE,
)
POST_ID_RE = re.compile(r"[?&](?:page_id|p)=(\d+)")
ARTICLE_POST_ID_RE = re.compile(
    r"<article\b[^>]*\bid=[\"']post-(\d+)[\"']",
    re.IGNORECASE,
)


def find_attribute_url(html: str, forward: re.Pattern[str], reverse: re.Pattern[str]) -> str | None:
    match = forward.search(html) or reverse.search(html)
    return match.group(1) if match else None


def build_link_map(root: Path) -> tuple[dict[int, str], str | None]:
    link_map: dict[int, str] = {}
    host: str | None = None

    for html_file in sorted(root.rglob("*.html")):
        try:
            html = html_file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        canonical = find_attribute_url(html, CANONICAL_RE, CANONICAL_REVERSE_RE)
        if not canonical:
            continue

        article_match = ARTICLE_POST_ID_RE.search(html)
        shortlink = find_attribute_url(html, SHORTLINK_RE, SHORTLINK_REVERSE_RE)
        shortlink_match = POST_ID_RE.search(shortlink) if shortlink else None
        post_id_match = article_match or shortlink_match
        if not post_id_match:
            continue

        post_id = int(post_id_match.group(1))
        link_map[post_id] = canonical
        if host is None:
            host = urlsplit(canonical).netloc

    return link_map, host


def replace_wordpress_links(
    html: str,
    link_map: dict[int, str],
    host: str | None,
    query_parameter: str = "page_id",
) -> tuple[str, int]:
    if not host:
        return html, 0

    replacements = 0

    def replace(pattern: re.Pattern[str]) -> str:
        nonlocal html, replacements

        def replacement(match: re.Match[str]) -> str:
            nonlocal replacements
            post_id = int(match.group(1))
            canonical = link_map.get(post_id)
            if canonical is None:
                return match.group(0)
            replacements += 1
            return canonical

        html = pattern.sub(replacement, html)
        return html

    replace(
        re.compile(
            rf"https?://{re.escape(host)}/?\?{query_parameter}=(\d+)\+?"
        )
    )
    replace(re.compile(rf"/\?{query_parameter}=(\d+)\+?"))
    replace(re.compile(rf"\?{query_parameter}=(\d+)\+?"))
    return html, replacements


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "root",
        nargs="?",
        type=Path,
        default=Path("."),
        help="export directory to scan (default: current directory)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list changes without writing files",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2

    link_map, host = build_link_map(root)
    if not link_map:
        print("No canonical/shortlink mappings found.", file=sys.stderr)
        return 1

    changed_files = 0
    replacement_count = 0
    for html_file in sorted(root.rglob("*.html")):
        original = html_file.read_text(encoding="utf-8")
        updated, count = replace_wordpress_links(original, link_map, host)
        if count == 0:
            continue

        changed_files += 1
        replacement_count += count
        relative = html_file.relative_to(root)
        print(f"{relative}: {count} replacement{'s' if count != 1 else ''}")
        if not args.dry_run:
            html_file.write_text(updated, encoding="utf-8")

    print(
        f"{'Would change' if args.dry_run else 'Changed'} "
        f"{replacement_count} link(s) in {changed_files} file(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
