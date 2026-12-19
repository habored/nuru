#!/usr/bin/env python3
"""List or check links in the generated Jekyll site."""

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SITE_DIR = ROOT / "_site"
TIMEOUT_SECONDS = 15
USER_AGENT = "PasserellesLinkChecker/1.0"


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.anchors = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        element_id = attributes.get("id")
        if element_id:
            self.anchors.add(element_id)

        if tag == "a":
            name = attributes.get("name")
            if name:
                self.anchors.add(name)
            href = attributes.get("href")
            if href is not None:
                self.links.append((href.strip(), self.getpos()[0]))


def parse_html(path):
    parser = LinkParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return parser


def is_within_site(path):
    try:
        return os.path.commonpath((str(SITE_DIR.resolve()), str(path.resolve()))) == str(SITE_DIR.resolve())
    except ValueError:
        return False


def resolve_internal_target(source, href):
    parsed = urlsplit(href)
    if parsed.scheme in ("http", "https") or parsed.netloc:
        return None, None
    if parsed.scheme in ("mailto", "tel"):
        return None, None
    if parsed.scheme:
        return None, f"unsupported URL scheme: {parsed.scheme}"

    path_part = unquote(parsed.path)
    if path_part.startswith("/"):
        target = SITE_DIR / path_part.lstrip("/")
    elif path_part:
        target = source.parent / path_part
    else:
        target = source

    target = target.resolve()
    if not is_within_site(target):
        return None, "path resolves outside the generated site"

    candidates = [target]
    if target.is_dir():
        candidates.insert(0, target / "index.html")
    elif not target.suffix:
        candidates.extend((target.with_suffix(".html"), target / "index.html"))

    target_file = next((candidate for candidate in candidates if candidate.is_file()), None)
    if target_file is None:
        return None, "target file does not exist"

    fragment = unquote(parsed.fragment)
    return (target_file, fragment), None


def check_internal_links(pages):
    errors = []
    checked = 0
    anchor_cache = {path: parser.anchors for path, parser in pages.items()}

    for source, parser in pages.items():
        for href, line in parser.links:
            result, error = resolve_internal_target(source, href)
            if result is None and error is None:
                continue
            checked += 1
            location = f"{source.relative_to(SITE_DIR)}:{line}"
            if error is not None or result is None:
                errors.append(f"{location}: {href!r}: {error or 'Unknown error'}")
                continue
            target, fragment = result
            if fragment:
                target_anchors = anchor_cache.get(target)
                if target_anchors is None:
                    target_anchors = parse_html(target).anchors
                    anchor_cache[target] = target_anchors
                if fragment not in target_anchors:
                    errors.append(
                        f"{location}: {href!r}: fragment #{fragment} not found "
                        f"in {target.relative_to(SITE_DIR)}"
                    )

    for error in errors:
        print(f"ERROR {error}")
    if errors:
        print(f"Internal links: {len(errors)} error(s), {checked} checked.")
        return False

    print(f"Internal links: {checked} checked, no errors.")
    return True


def external_urls(pages):
    urls = {}
    for source, parser in pages.items():
        for href, line in parser.links:
            parsed = urlsplit(href)
            if parsed.scheme.lower() in ("http", "https"):
                url = href
            elif parsed.netloc:
                url = f"https:{href}"
            else:
                continue
            urls.setdefault(url, []).append(
                f"{source.relative_to(SITE_DIR)}:{line}"
            )
    return urls


def request_url(url):
    request = Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"},
        method="HEAD",
    )
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return "OK", response.status
    except HTTPError as error:
        error.close()
        if error.code in (403, 404, 405, 501):
            return request_with_get(url)
        if error.code == 410:
            return "ERROR", error.code
        if error.code == 429 or error.code >= 500:
            return "WARN", error.code
        return "ERROR", error.code
    except (TimeoutError, URLError, OSError) as error:
        return "WARN", str(error)


def request_with_get(url):
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,*/*;q=0.8",
            "Range": "bytes=0-0",
        },
        method="GET",
    )
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            response.read(1)
            return "OK", response.status
    except HTTPError as error:
        error.close()
        if error.code in (403, 429) or error.code >= 500:
            return "WARN", error.code
        return "ERROR", error.code
    except (TimeoutError, URLError, OSError) as error:
        return "WARN", str(error)


def check_external_links(pages):
    urls = external_urls(pages)
    errors = []
    warnings = []
    with ThreadPoolExecutor(max_workers=8) as executor:
        checks = {executor.submit(request_url, url): url for url in urls}
        for future in as_completed(checks):
            url = checks[future]
            status, detail = future.result()
            locations = ", ".join(urls[url])
            if status == "ERROR":
                errors.append(f"{url} ({detail}) — {locations}")
            elif status == "WARN":
                warnings.append(f"{url} ({detail}) — {locations}")
            else:
                print(f"OK {url}")

    for warning in warnings:
        print(f"WARN {warning}")
    for error in errors:
        print(f"ERROR {error}")
    print(
        f"External links: {len(urls)} checked, "
        f"{len(errors)} error(s), {len(warnings)} warning(s)."
    )
    return not errors


def main():
    argument_parser = argparse.ArgumentParser(description=__doc__)
    argument_parser.add_argument(
        "--list",
        action="store_true",
        help="list every anchor link found in the generated site",
    )
    argument_parser.add_argument(
        "--check-internal",
        action="store_true",
        help="check internal paths and page fragments",
    )
    argument_parser.add_argument(
        "--check-external",
        action="store_true",
        help="request external HTTP(S) links",
    )
    args = argument_parser.parse_args()

    if not SITE_DIR.is_dir():
        print("Generated site not found; run `jekyll build --destination _site` first.", file=sys.stderr)
        return 2

    pages = {
        path: parse_html(path)
        for path in sorted(SITE_DIR.rglob("*.html"))
    }
    if not pages:
        print("No generated HTML pages found in _site.", file=sys.stderr)
        return 2

    if args.list:
        for source, parser in pages.items():
            relative_source = source.relative_to(SITE_DIR)
            for href, line in parser.links:
                print(f"{relative_source}:{line}\t{href}")

    if not (args.list or args.check_internal or args.check_external):
        args.check_internal = True

    success = True
    if args.check_internal:
        success = check_internal_links(pages) and success
    if args.check_external:
        success = check_external_links(pages) and success
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
