#!/usr/bin/env python3

import argparse
import re
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

updates = {}
count = 0


def get_text(path):
    if path not in updates:
        updates[path] = path.read_text(encoding="utf-8")
    return updates[path]


# 1. ANCHOR_NOT_FOUND: 4 anchors

for lang in ("ja", "en"):
    for year in (2013, 2014):
        path = Path(
            f"{lang}/content/content/"
            f"rtmcontest{year}/index.md"
        )

        text = get_text(path)

        pattern = (
            r'(?m)^[ \t]{4,}-[ \t]*\n'
            r'(?=<a id="registration"></a>)'
        )

        updated, n = re.subn(pattern, "", text)

        if n != 1:
            raise SystemExit(f"ERROR: {path}: {n} matches")

        updates[path] = updated
        count += 1

        print(f"REGISTRATION: {path}")


# 2. DUPLICATE_ID: 12 anchors

targets = []

base = (
    "doc/developersguide/"
    "advanced_rt_system_programming/"
    "openrtm_cpp_cmake_build"
)

for lang in ("ja", "en"):
    for page in ("omniorb_build", "tao_build"):
        for anchor, heading in (
            ("windows", "Windows"),
            ("ubuntu", "Ubuntu"),
        ):
            targets.append((
                f"{lang}/{base}/{page}/index.md",
                anchor,
                heading
            ))

    targets.append((
        f"{lang}/doc/faq/faq_rtp_tools/index.md",
        "eclipse",
        "Eclipse"
    ))

targets.extend([
    (
        "en/doc/toolmanuals/rtsystemeditor-1_2_0/"
        "rtse-1_2_0_setting/index.md",
        "icon",
        "Icon"
    ),
    (
        "en/download/tools/openrtp_1_2_2/index.md",
        "package",
        "Package"
    ),
])

for filename, anchor, heading in targets:
    path = Path(filename)
    text = get_text(path)

    anchor_pattern = (
        r'(?m)^[ \t]*<a id="'
        + re.escape(anchor)
        + r'"></a>[ \t]*\n'
    )

    heading_pattern = (
        r'(?m)^(#{1,6}[ \t]+'
        + re.escape(heading)
        + r')[ \t]*$'
    )

    updated, n1 = re.subn(
        anchor_pattern, "", text
    )

    updated, n2 = re.subn(
        heading_pattern,
        lambda m: m.group(1) + " {#" + anchor + "}",
        updated
    )

    if n1 != 1 or n2 != 1:
        raise SystemExit(
            f"ERROR: {path} #{anchor}: "
            f"anchors={n1}, headings={n2}"
        )

    updates[path] = updated
    count += 1

    print(f"DUPLICATE: {path} #{anchor}")


# Validate before writing

if count != 16 or len(updates) != 12:
    raise SystemExit("ERROR: Unexpected target count")

print("\n===== Summary =====")
print(f"Mode: {'APPLY' if args.apply else 'DRY RUN'}")
print(f"Anchors : {count}")
print(f"Files   : {len(updates)}")

if args.apply:
    for path, text in updates.items():
        path.write_text(text, encoding="utf-8")
    print("All target files updated.")
else:
    print("No files were modified.")
