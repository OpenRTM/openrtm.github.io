#!/usr/bin/env python3

import csv
import re
from pathlib import Path
from collections import Counter
from html.parser import HTMLParser

ROOT = Path.cwd()
SITE = ROOT / "_site"
REPORT = ROOT / "bin" / "legacy_anchor_validation.tsv"
SOURCE = ROOT / "bin" / "legacy_anchor_targets.tsv"


class AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = Counter()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "id" and value:
                self.ids[value] += 1


targets = []

# 一括変換前のレポートから647箇所を取得
with SOURCE.open(encoding="utf-8") as f:
    for row in csv.DictReader(f, delimiter="\t"):
        if row["status"] == "WOULD_CONVERT":
            targets.append((row["file"], row["anchor"]))

# 試験変換した9箇所
for n in range(1, 6):
    targets.append((
        "ja/tutorials/summercamp2015/index.md",
        f"summercamp2015_group{n}"
    ))

for anchor in ("source", "winpkg", "linuxpkg", "note"):
    targets.append((
        "en/download/openrtm-aist-python/"
        "openrtm-aist-python_1_0_0_release/index.md",
        anchor
    ))

# 個別修正した重複アンカー4箇所
for lang in ("ja", "en"):
    for page in ("rtctree", "rtsprofile"):
        targets.append((
            f"{lang}/doc/toolmanuals/rtshell/{page}/index.md",
            "repo"
        ))

# 個別修正したAntbuild
targets.append((
    "en/doc/casestudy/rtc_development/"
    "about_rtc_creation/index.md",
    "Antbuild"
))

if len(targets) != 661 or len(set(targets)) != 661:
    raise SystemExit(
        f"ERROR: Expected 661 unique targets, "
        f"found {len(targets)}"
    )

results = []
counts = Counter()
cache = {}

for filename, anchor in targets:
    md = ROOT / filename
    html = SITE / Path(filename).with_suffix(".html")

    if not md.is_file():
        status = "MARKDOWN_NOT_FOUND"

    elif not re.search(
        r'<a\s+id="' + re.escape(anchor) + r'"\s*>'
        + r'|(?m:^[ \t]{0,3}#{1,6}[ \t]+[^\n]+'
        + r'\{#' + re.escape(anchor) + r'\}[ \t]*$)',
        md.read_text(encoding="utf-8")
    ):
        status = "MARKDOWN_ANCHOR_NOT_FOUND"

    elif not html.is_file():
        status = "HTML_NOT_FOUND"

    else:
        if html not in cache:
            parser = AnchorParser()
            parser.feed(html.read_text(encoding="utf-8"))
            cache[html] = parser.ids

        count = cache[html][anchor]

        if count == 0:
            status = "ANCHOR_NOT_FOUND"
        elif count > 1:
            status = "DUPLICATE_ID"
        else:
            status = "OK"

    counts[status] += 1

    results.append([
        filename,
        anchor,
        str(html.relative_to(ROOT)),
        status
    ])

with REPORT.open("w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f, delimiter="\t")
    writer.writerow(["file", "anchor", "html", "status"])
    writer.writerows(results)

print("===== Legacy Anchor Validation =====")
print(f"Total anchors : {len(targets)}")
print(f"Target files  : {len(set(f for f, a in targets))}")

for status, count in sorted(counts.items()):
    print(f"{status:28s}: {count}")

print(f"\nReport: {REPORT}")
print("No Markdown or HTML files were modified.")
