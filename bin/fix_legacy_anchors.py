
import argparse
import csv
import re
from pathlib import Path
from collections import Counter

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=".")
parser.add_argument("--file")
parser.add_argument("--apply", action="store_true")
args = parser.parse_args()

root = Path(args.root).resolve()

anchor_re = re.compile(
    r'^( {0,3})&aname\(([A-Za-z0-9_.:-]+)\)'
    r'(?:\{\})?;?[ \t]*$'
)

# Heading with a trailing legacy anchor
heading_suffix_re = re.compile(
    r'^( {0,3})(#{1,6})[ \t]+(.+?)'
    r'[ \t]*&aname\(([A-Za-z0-9_.:-]+)\);[ \t]*$'
)

# Heading with a label inside the legacy anchor
heading_label_re = re.compile(
    r'^( {0,3})(#{1,6})[ \t]+'
    r'&aname\(([A-Za-z0-9_.:-]+)\)'
    r'\{([^{}]+)\};[ \t]*$'
)

# Paragraph with a trailing legacy anchor
inline_anchor_re = re.compile(
    r'^(.+?)&aname\(([A-Za-z0-9_.:-]+)\);[ \t]*$'
)

existing_id_re = re.compile(
    r"""\b(?:id|name)\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE
)

fence_re = re.compile(r"^ {0,3}(`{3,}|~{3,})")

counts = Counter()
results = []

if args.file:
    files = [(root / args.file).resolve()]
    if not files[0].is_relative_to(root):
        parser.error("--file must be inside --root")
else:
    files = sorted(
        list((root / "ja").rglob("*.md"))
        + list((root / "en").rglob("*.md"))
    )

for path in files:
    original = path.read_bytes().decode("utf-8")

    if "&aname(" not in original:
        continue

    counts["Files with legacy anchors"] += 1

    lines = original.splitlines(keepends=True)
    output = []

    in_frontmatter = False
    in_comment = False
    fence = None

    candidates = []

    existing_ids = set(
        existing_id_re.findall(original)
    )

    relative_path = str(path.relative_to(root))

    def record(line_no, status, anchor, detail):
        results.append({
            "file": relative_path,
            "line": line_no,
            "status": status,
            "anchor": anchor,
            "detail": detail,
        })
        counts[status] += 1

    for i, raw in enumerate(lines):
        line = raw.rstrip("\r\n")
        ending = raw[len(line):]

        output.append(raw)

        # YAML front matter
        if i == 0 and line.strip() == "---":
            in_frontmatter = True
            continue

        if in_frontmatter:
            if line.strip() in ("---", "..."):
                in_frontmatter = False
            continue

        # Fenced code blocks
        if not in_comment:
            match = fence_re.match(line)

            if fence:
                if match:
                    marker = match.group(1)
                    if (
                        marker[0] == fence[0]
                        and len(marker) >= len(fence)
                        and not line[match.end():].strip()
                    ):
                        fence = None

                if "&aname(" in line:
                    record(
                        i + 1, "SKIP_CODE", "", line
                    )
                continue

            if match:
                fence = match.group(1)
                continue

        # HTML comments, including multiline comments
        was_in_comment = in_comment

        for token in re.findall(r"<!--|-->", line):
            if token == "<!--":
                in_comment = True
            else:
                in_comment = False

        if was_in_comment or "<!--" in line:
            if "&aname(" in line:
                record(
                    i + 1, "SKIP_COMMENT", "", line
                )
            continue

        if "&aname(" not in line:
            continue

        # Indented code blocks
        if line.startswith(("    ", "\t")):
            record(
                i + 1, "SKIP_INDENTED", "", line
            )
            continue

        newline = ending or "\n"

        # 1. Standalone anchor
        match = anchor_re.fullmatch(line)

        if match:
            indent, anchor = match.groups()
            replacement = (
                f'{indent}<a id="{anchor}"></a>'
                + newline
                + newline
            )

        # 2. Heading with a trailing anchor
        elif (match := heading_suffix_re.fullmatch(line)):
            indent, hashes, heading, anchor = match.groups()
            replacement = (
                f'{indent}<a id="{anchor}"></a>'
                + newline
                + newline
                + f'{indent}{hashes} {heading.rstrip()}'
                + newline
            )

        # 3. Heading with a label inside the anchor
        elif (match := heading_label_re.fullmatch(line)):
            indent, hashes, anchor, heading = match.groups()
            replacement = (
                f'{indent}<a id="{anchor}"></a>'
                + newline
                + newline
                + f'{indent}{hashes} {heading}'
                + newline
            )

        # 4. Paragraph with a trailing anchor
        elif (
            line.count("&aname(") == 1
            and "`" not in line
            and not line.lstrip().startswith(
                ("#", "<", "|", ">", "-", "*")
            )
            and (match := inline_anchor_re.fullmatch(line))
        ):
            body, anchor = match.groups()
            replacement = (
                body
                + f'<a id="{anchor}"></a>'
                + newline
            )

        # 5. Unsupported patterns
        else:
            record(i + 1, "REVIEW_COMPLEX", "", line)
            continue

        candidates.append((i, anchor, replacement, line))

    # Detect duplicate legacy anchors
    anchor_counts = Counter(
        anchor for _, anchor, _, _ in candidates
    )

    changed = False

    for i, anchor, replacement, line in candidates:
        if (
            anchor_counts[anchor] > 1
            or anchor in existing_ids
        ):
            record(
                i + 1, "REVIEW_DUPLICATE",
                anchor, line
            )
            continue

        output[i] = replacement
        changed = True

        record(
            i + 1,
            "CONVERTED" if args.apply else "WOULD_CONVERT",
            anchor,
            line + " => " + replacement.rstrip().replace("\n", "\\n")
        )


    if changed:
        counts["Files to change"] += 1

        if args.apply:
            path.write_bytes(
                "".join(output).encode("utf-8")
            )

report = (
    root
    / "bin"
    / "legacy_anchor_report.tsv"
)

report.parent.mkdir(parents=True, exist_ok=True)

with report.open(
    "w", encoding="utf-8", newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "file", "line", "status",
            "anchor", "detail"
        ],
        delimiter="\t",
        lineterminator="\n"
    )
    writer.writeheader()
    writer.writerows(results)

print("===== Legacy Anchor Analysis =====")
print("Mode:", "APPLY" if args.apply else "DRY RUN")
print("Root:", root)
print()

for key, value in counts.items():
    print(f"{key:28s}: {value}")

print()
print("Report:", report)

if not args.apply:
    print("No Markdown files were modified.")
