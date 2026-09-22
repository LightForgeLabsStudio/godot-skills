#!/usr/bin/env python3
"""Flag GDScript that bypasses Godot's native primitives.

Usage: smell_check.py [--report] [--exclude PATTERN ...] [--baseline FILE]
                      [--write-baseline FILE] [PATH ...]

Scans .gd and .tscn files under each PATH (default: the current directory)
and prints one line per finding. Exits 1 when anything is found, unless --report is set.
Tag a deliberate exception with `# godot-ok: <reason>` on the line or on a
comment line directly above it. The rules map to the primitives table in
SKILL.md.

--exclude skips any file or folder whose name matches a glob pattern
(`debug`, `*Sandbox*`). --baseline FILE ignores the findings recorded in FILE,
so an existing codebase can adopt the check and fail only on new findings;
--write-baseline FILE records the current findings there.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
import re
import sys

DEFAULT_EXCLUDES = {"addons", ".godot", ".git", ".venv", "node_modules"}
OK_TAG = re.compile(r"[#;]\s*godot-ok:\s*\S")
FUNC = re.compile(r"^(?:static\s+)?func\s+(\w+)")
STRING = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
UI_TYPES = (
    "Label|RichTextLabel|Button|Panel|PanelContainer|MarginContainer|HBoxContainer|"
    "VBoxContainer|GridContainer|CenterContainer|TextureRect|ColorRect"
)


@dataclass(frozen=True)
class Rule:
    code: str
    name: str
    pattern: re.Pattern[str]
    message: str
    only_in: tuple[str, ...] = ()


RULES = (
    Rule(
        "G01",
        "drawn-text",
        re.compile(r"\bdraw_(?:string|char|multiline_string)(?:_outline)?\s*\("),
        "text drawn in _draw; use a Label styled by the theme",
    ),
    Rule(
        "G02",
        "fallback-font",
        re.compile(r"\bThemeDB\.fallback_font\b"),
        "engine placeholder font; assign a real font in the theme",
    ),
    Rule(
        "G03",
        "meta-state",
        re.compile(r"\b[sg]et_meta\s*\("),
        "state held in metadata; use a typed var",
    ),
    Rule(
        "G04",
        "stylebox-in-code",
        re.compile(r"\bStyleBox\w*\.new\s*\("),
        "StyleBox built in script; put it in the Theme",
    ),
    Rule(
        "G05",
        "ui-in-code",
        re.compile(rf"\b(?:{UI_TYPES})\.new\s*\("),
        "UI node built in script; author it in a .tscn",
    ),
    Rule(
        "G07",
        "rect-hit-test",
        re.compile(r"\bRect2i?\s*\(.*\.has_point\s*\("),
        "hit test by rectangle maths; use Area2D picking or a Control",
    ),
    Rule(
        "G08",
        "redraw-every-frame",
        re.compile(r"\bqueue_redraw\s*\(\s*\)"),
        "repaint every frame; make the visuals nodes and update them on change",
        only_in=("_process", "_physics_process"),
    ),
    Rule(
        "G09",
        "untyped-onready",
        re.compile(r"^@onready\s+var\s+\w+\s*:?=\s*(?:\$|%|get_node\b)"),
        "untyped node reference; declare the type (@onready var x: Type = %Name)",
    ),
    Rule(
        "G10",
        "literal-viewport",
        re.compile(r"\b(?:1280|1366|1600|1920|2560|3840)(?:\.0)?\s*,\s*\d"),
        "literal screen size; use anchors, containers or a Camera2D",
    ),
    Rule(
        "G11",
        "visuals-in-physics",
        re.compile(r"\.(?:text|modulate|self_modulate)\s*=|\.refresh\s*\("),
        "visual update in _physics_process; refresh views in _process or on signals",
        only_in=("_physics_process",),
    ),
)
CONTAINER_TYPES = {
    "AspectRatioContainer", "BoxContainer", "CenterContainer", "FlowContainer",
    "FoldableContainer", "GridContainer", "HBoxContainer", "HFlowContainer",
    "HSplitContainer", "MarginContainer", "PanelContainer", "ScrollContainer",
    "SplitContainer", "SubViewportContainer", "TabContainer", "VBoxContainer",
    "VFlowContainer", "VSplitContainer",
}
NODE_HEADER = re.compile(r"^\[node\s+(.*)\]\s*$")
HEADER_ATTR = re.compile(r'(\w+)="([^"]*)"')
PLACED = re.compile(r"^(?:layout_mode\s*=\s*[01]|offset_(?:left|top|right|bottom)\s*=)")
REBUILD_LOOP = re.compile(r"^\s*for\s+(\w+)\s+in\s+.*\bget_children\s*\(\s*\)")


@dataclass(frozen=True)
class Finding:
    path: Path
    line: int
    code: str
    name: str
    message: str
    text: str = ""

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: {self.code} {self.name}: {self.message}"

    def baseline_key(self) -> str:
        """Path, rule and source text, without the line number, so edits elsewhere don't stale it."""
        return f"{self.path.as_posix()}\t{self.code}\t{self.text}"


def code_only(line: str) -> str:
    """Blank out string literals, then drop any trailing comment."""
    blanked = STRING.sub('""', line)
    return blanked.split("#", 1)[0]


def is_excepted(lines: list[str], index: int) -> bool:
    if OK_TAG.search(lines[index]):
        return True
    above = index - 1
    return above >= 0 and lines[above].strip().startswith(("#", ";")) and bool(OK_TAG.search(lines[above]))


def check_source(path: Path, source: str) -> list[Finding]:
    lines = source.splitlines()
    findings: list[Finding] = []
    current_func = ""
    for index, raw in enumerate(lines):
        match = FUNC.match(raw)
        if match:
            current_func = match.group(1)
        elif raw and not raw[0].isspace() and not raw.startswith("#"):
            current_func = ""
        code = code_only(raw)
        if not code.strip() or is_excepted(lines, index):
            continue
        for rule in RULES:
            if rule.only_in and current_func not in rule.only_in:
                continue
            if rule.pattern.search(code):
                findings.append(
                    Finding(path, index + 1, rule.code, rule.name, rule.message, raw.strip())
                )
        loop = REBUILD_LOOP.match(code)
        if loop:
            freed = re.compile(rf"\b{re.escape(loop.group(1))}\.(?:queue_free|free)\s*\(")
            if any(freed.search(code_only(body)) for body in lines[index + 1 : index + 5]):
                findings.append(
                    Finding(
                        path,
                        index + 1,
                        "G06",
                        "rebuild-by-free",
                        "children freed and rebuilt; keep one persistent view per item",
                        raw.strip(),
                    )
                )
    return findings


def check_scene(path: Path, source: str) -> list[Finding]:
    """G12: a child of a Container placed by offsets or anchors, which the container ignores."""
    lines = source.splitlines()
    types: dict[str, str] = {}
    findings: list[Finding] = []
    current_parent_type = ""
    current_line = 0
    current_name = ""
    current_header = ""
    flagged = False
    excepted = False
    for index, raw in enumerate(lines):
        header = NODE_HEADER.match(raw)
        if header:
            attrs = dict(HEADER_ATTR.findall(header.group(1)))
            name = attrs.get("name", "")
            parent = attrs.get("parent")
            node_path = "." if parent is None else name if parent == "." else f"{parent}/{name}"
            types[node_path] = attrs.get("type", "")
            current_parent_type = "" if parent is None else types.get(parent, "")
            current_line, current_name, current_header = index + 1, name, raw.strip()
            flagged = False
            excepted = is_excepted(lines, index)
            continue
        if raw.startswith("["):
            current_parent_type = ""
            continue
        if (
            current_parent_type in CONTAINER_TYPES
            and not flagged
            and not excepted
            and PLACED.match(raw.strip())
        ):
            flagged = True
            findings.append(
                Finding(
                    path,
                    current_line,
                    "G12",
                    "container-child-offsets",
                    f"{current_name} is placed by offsets inside a {current_parent_type}, which"
                    " ignores them; make it a sibling of the container under a plain Control",
                    current_header,
                )
            )
    return findings


def is_excluded(parts: tuple[str, ...], excludes: set[str]) -> bool:
    return any(fnmatchcase(part, pattern) for part in parts for pattern in excludes)


def source_files(root: Path, excludes: set[str]) -> list[Path]:
    suffixes = {".gd", ".tscn"}
    if root.is_file():
        return [root] if root.suffix in suffixes else []
    return sorted(
        path
        for path in root.rglob("*")
        if path.suffix in suffixes and not is_excluded(path.relative_to(root).parts, excludes)
    )


def read_baseline(path: Path) -> Counter[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return Counter(line for line in lines if line and not line.startswith("#"))


def apply_baseline(findings: list[Finding], baseline: Counter[str]) -> tuple[list[Finding], int]:
    """Drop findings the baseline records; return the new ones and how many entries went unused."""
    remaining = baseline.copy()
    new: list[Finding] = []
    for finding in findings:
        key = finding.baseline_key()
        if remaining[key] > 0:
            remaining[key] -= 1
        else:
            new.append(finding)
    return new, sum(remaining.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", nargs="*", default=["."], type=Path)
    parser.add_argument("--report", action="store_true", help="always exit 0")
    parser.add_argument(
        "--exclude", action="append", default=[], help="glob for a file or folder name to skip"
    )
    parser.add_argument("--baseline", type=Path, help="ignore the findings recorded in this file")
    parser.add_argument("--write-baseline", type=Path, help="record the current findings here")
    args = parser.parse_args(argv)

    excludes = DEFAULT_EXCLUDES | set(args.exclude)
    findings: list[Finding] = []
    for root in args.paths:
        if not root.exists():
            print(f"smell_check: no such path: {root}", file=sys.stderr)
            return 2
        for path in source_files(root, excludes):
            source = path.read_text(encoding="utf-8")
            check = check_scene if path.suffix == ".tscn" else check_source
            findings.extend(check(path, source))

    if args.write_baseline:
        header = "# smell_check baseline: known findings, ignored. Fix one, then delete its line.\n"
        body = "".join(f"{finding.baseline_key()}\n" for finding in findings)
        args.write_baseline.write_text(header + body, encoding="utf-8", newline="\n")
        print(f"smell_check: wrote {len(findings)} finding(s) to {args.write_baseline}")
        return 0

    known = 0
    if args.baseline:
        if not args.baseline.exists():
            print(f"smell_check: no such baseline: {args.baseline}", file=sys.stderr)
            return 2
        total = len(findings)
        findings, unused = apply_baseline(findings, read_baseline(args.baseline))
        known = total - len(findings)
        if unused:
            print(
                f"smell_check: {unused} baseline entr{'y' if unused == 1 else 'ies'} no longer"
                f" found; delete them from {args.baseline}"
            )

    for finding in findings:
        print(finding)
    counts: dict[str, int] = {}
    for finding in findings:
        key = f"{finding.code} {finding.name}"
        counts[key] = counts.get(key, 0) + 1
    summary = ", ".join(f"{key} x{count}" for key, count in sorted(counts.items()))
    baselined = f" ({known} known, in baseline)" if args.baseline else ""
    print(
        f"smell_check: {len(findings)} finding(s){baselined}"
        + (f" - {summary}" if summary else "")
    )
    return 0 if args.report or not findings else 1


if __name__ == "__main__":
    sys.exit(main())
