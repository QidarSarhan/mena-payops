#!/usr/bin/env python3
"""Flag physical (left/right) CSS and Tailwind utilities that break RTL layouts.

Usage: python3 rtl_lint.py [--json] PATH [PATH ...]    (files or directories)
Exit codes: 0 clean, 1 findings, 2 usage or input error.
Scans .css .scss .less .html .jsx .tsx .vue .svelte. Standard library only.
Every finding names the logical replacement, for example `ml-4 -> ms-4`.
"""
import json
import os
import re
import stat
import sys
from pathlib import Path

EXTS = (".css", ".scss", ".less", ".html", ".jsx", ".tsx", ".vue", ".svelte")
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".next"}
MAX_SOURCE_BYTES = 1024 * 1024
SIDE = {"left": "start", "right": "end", "l": "s", "r": "e"}
CORNER = {"tl": "ss", "tr": "se", "bl": "es", "br": "ee"}

# A Tailwind class token may carry variants (md:, hover:) and a leading "-" for negatives.
_TW = r"(?<![\w-])(?P<neg>-?)"
_TW_END = r"(?![\w-])"

RULES = [
    # ---- CSS properties
    ("css-margin-padding", re.compile(r"(?<![\w-])(?P<p>margin|padding)-(?P<s>left|right)(?=\s*:)"),
     lambda m: "%s-inline-%s" % (m["p"], SIDE[m["s"]])),
    ("css-border", re.compile(r"(?<![\w-])border-(?P<s>left|right)(?P<rest>-(?:width|style|color))?(?=\s*:)"),
     lambda m: "border-inline-%s%s" % (SIDE[m["s"]], m["rest"] or "")),
    ("css-radius", re.compile(r"(?<![\w-])border-(?P<v>top|bottom)-(?P<h>left|right)-radius(?=\s*:)"),
     lambda m: "border-%s-%s-radius" % ("start" if m["v"] == "top" else "end", SIDE[m["h"]])),
    ("css-float", re.compile(r"(?<![\w-])(?P<p>float|clear)\s*:\s*(?P<s>left|right)\b"),
     lambda m: "%s: inline-%s" % (m["p"], SIDE[m["s"]])),
    ("css-text-align", re.compile(r"(?<![\w-])text-align\s*:\s*(?P<s>left|right)\b"),
     lambda m: "text-align: %s" % SIDE[m["s"]]),
    ("css-inset", re.compile(r"(?<![\w-])(?P<s>left|right)(?=\s*:\s*[-\w.%(])"),
     lambda m: "inset-inline-%s" % SIDE[m["s"]]),
    # ---- Tailwind utilities
    ("tw-spacing", re.compile(_TW + r"(?P<p>m|p|scroll-m|scroll-p)(?P<s>l|r)-(?P<v>[\w.\[\]%/#()-]+)" + _TW_END),
     lambda m: "%s%s%s-%s" % (m["neg"], m["p"], SIDE[m["s"]], m["v"])),
    ("tw-text-align", re.compile(r"(?<![\w-])text-(?P<s>left|right)" + _TW_END),
     lambda m: "text-%s" % SIDE[m["s"]]),
    ("tw-inset", re.compile(_TW + r"(?P<s>left|right)-(?P<v>[\w.\[\]%/-]+)" + _TW_END),
     lambda m: "%s%s-%s" % (m["neg"], SIDE[m["s"]], m["v"])),
    ("tw-float", re.compile(r"(?<![\w-])(?P<p>float|clear)-(?P<s>left|right)" + _TW_END),
     lambda m: "%s-%s" % (m["p"], SIDE[m["s"]])),
    ("tw-border", re.compile(r"(?<![\w-])border-(?P<s>l|r)(?P<v>-[\w.\[\]#/-]+)?" + _TW_END),
     lambda m: "border-%s%s" % (SIDE[m["s"]], m["v"] or "")),
    ("tw-rounded-side", re.compile(r"(?<![\w-])rounded-(?P<s>l|r)(?P<v>-[\w.\[\]-]+)?" + _TW_END),
     lambda m: "rounded-%s%s" % (SIDE[m["s"]], m["v"] or "")),
    ("tw-rounded-corner", re.compile(r"(?<![\w-])rounded-(?P<c>tl|tr|bl|br)(?P<v>-[\w.\[\]-]+)?" + _TW_END),
     lambda m: "rounded-%s%s" % (CORNER[m["c"]], m["v"] or "")),
]

_COMMENTS = re.compile(r"/\*.*?\*/|<!--.*?-->", re.S)


def strip_comments(text):
    """Blank CSS and HTML comments, keeping line and column positions."""
    return _COMMENTS.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def scan_text(text):
    """Return findings as dicts: line, col, rule, found, replace. Every match on every line."""
    findings = []
    for lineno, line in enumerate(strip_comments(text).splitlines(), 1):
        taken = []
        for rule, pattern, fix in RULES:
            for m in pattern.finditer(line):
                span = m.span()
                if any(span[0] < e and s < span[1] for s, e in taken):
                    continue  # already reported by a more specific rule
                taken.append(span)
                findings.append({"line": lineno, "col": span[0] + 1, "rule": rule,
                                 "found": m.group(0).strip(), "replace": fix(m)})
    findings.sort(key=lambda f: (f["line"], f["col"]))
    return findings


def _resolve_inside(path, boundary):
    target = Path(path).resolve(strict=True)
    try:
        target.relative_to(boundary)
    except ValueError:
        raise ValueError("%s: resolves outside input directory %s" % (path, boundary)) from None
    return target


def iter_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p, _resolve_inside(p, Path(p).parent.resolve(strict=True))
        elif os.path.isdir(p):
            boundary = Path(p).resolve(strict=True)
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                for d in dirs[:]:
                    path = Path(root, d)
                    target = _resolve_inside(path, boundary)
                    # Do not traverse links or junctions, including internal cycles.
                    if path.is_symlink() or target != Path(root).resolve(strict=True) / d:
                        dirs.remove(d)
                for f in sorted(files):
                    if f.endswith(EXTS):
                        path = os.path.join(root, f)
                        yield path, _resolve_inside(path, boundary)
        else:
            raise FileNotFoundError(p)


def main(argv=None):
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            if _stream.isatty():
                _stream.reconfigure(errors="backslashreplace")
            else:  # pipes and files: always UTF-8, so Arabic reads the same everywhere
                _stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    argv = sys.argv[1:] if argv is None else list(argv)
    as_json = "--json" in argv
    paths = [a for a in argv if a != "--json"]
    if not paths or any(a in ("-h", "--help") for a in paths):
        print(__doc__)
        return 2
    results = []
    try:
        for path, target in iter_files(paths):
            try:
                if not stat.S_ISREG(target.stat().st_mode):
                    raise ValueError("%s: expected a regular file" % path)
                with target.open("rb") as fh:
                    raw = fh.read(MAX_SOURCE_BYTES + 1)
                if len(raw) > MAX_SOURCE_BYTES:
                    raise ValueError("%s: source exceeds %d bytes" % (path, MAX_SOURCE_BYTES))
                text = raw.decode("utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                print("%s: skipped (%s)" % (path, exc.__class__.__name__), file=sys.stderr)
                continue
            for f in scan_text(text):
                f["file"] = path
                results.append(f)
    except FileNotFoundError as exc:
        print("rtl_lint: no such file or directory: %s" % exc, file=sys.stderr)
        return 2
    except (OSError, ValueError, RuntimeError) as exc:
        print("rtl_lint: %s" % exc, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps({"findings": results, "count": len(results)}, ensure_ascii=False, indent=2))
    else:
        for f in results:
            print("%s:%d:%d: %s -> %s" % (f["file"], f["line"], f["col"], f["found"], f["replace"]))
        print("%d finding(s)" % len(results))
    return 1 if results else 0


if __name__ == "__main__":
    sys.exit(main())
