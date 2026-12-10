#!/usr/bin/env python3
"""Structural inventory of a Vue 3 source tree.

Produces leads for the vue-component-analyzer skill: per-file sizes and
reactivity usage, plus cross-file signals (duplicated function names,
index-keyed v-for, deep watchers, repeated CSS class roots, static route
imports). Everything here is a heuristic; the skill verifies each lead by
reading the code.

Usage: python scan_components.py <src-root> [--json]
Stdlib only, so it runs anywhere Python 3.8+ is available.
"""
import json
import re
import statistics
import sys
from collections import defaultdict
from pathlib import Path

SKIP_DIRS = {"node_modules", "dist", ".git", ".vite", "coverage"}

BLOCK_RE = re.compile(r"<(template|script|style)\b([^>]*)>(.*?)</\1>", re.S)
# Named functions: `function foo(`, `const foo = (`, `const foo = async (`, `const foo = x =>`
FUNC_RE = re.compile(
    r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\("
    r"|^\s*(?:export\s+)?const\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>",
    re.M,
)
IMPORT_RE = re.compile(r"""^\s*import\s+(?:(\w+)|\{[^}]*\}|\*\s+as\s+\w+)?[^'"]*?from\s+['"]([^'"]+)['"]""", re.M)
VFOR_RE = re.compile(r'v-for="([^"]+)"([^>]*)')
INDEX_KEY_RE = re.compile(r':key="\s*(index|idx|i|n|k)\s*"')
# Static class attributes only; the lookbehind skips `:class="..."` bindings,
# whose contents are JS expressions, not class names.
CLASS_RE = re.compile(r'(?<![:\w-])class="([^"]+)"')
# Very common names that are rarely worth extracting on their own.
COMMON_FUNCS = {"setup", "data", "close", "open", "toggle", "handleClick", "onClose", "submit", "load", "init"}


def split_blocks(text):
    blocks = {"template": "", "script": "", "style": "", "script_attrs": ""}
    # The outer <template> may contain nested <template> tags, so take the
    # outermost one by first-open / last-close instead of the lazy regex.
    t_open = re.search(r"<template\b[^>]*>", text)
    t_close = text.rfind("</template>")
    if t_open and t_close > t_open.end():
        blocks["template"] = text[t_open.end():t_close]
    for m in BLOCK_RE.finditer(text):
        tag, attrs, body = m.group(1), m.group(2), m.group(3)
        if tag == "script":
            blocks["script"] += body
            blocks["script_attrs"] += attrs
        elif tag == "style":
            blocks["style"] += body
    return blocks


def count_lines(s):
    return len(s.strip().splitlines()) if s.strip() else 0


def line_of(text, needle_pos):
    return text.count("\n", 0, needle_pos) + 1


def analyze_vue(path, root):
    text = path.read_text(encoding="utf-8", errors="replace")
    b = split_blocks(text)
    script = b["script"]
    rel = path.relative_to(root).as_posix()
    info = {
        "file": rel,
        "lines": count_lines(text),
        "template_lines": count_lines(b["template"]),
        "script_lines": count_lines(script),
        "style_lines": count_lines(b["style"]),
        "script_setup": "setup" in b["script_attrs"],
        "options_setup": bool(re.search(r"\bsetup\s*\(", script)),
        "imports": [m.group(2) for m in IMPORT_RE.finditer(script)],
        "child_components": sorted({m.group(1) for m in IMPORT_RE.finditer(script) if m.group(1) and m.group(2).endswith(".vue")}),
        "counts": {
            "ref": len(re.findall(r"\bref\(", script)),
            "reactive": len(re.findall(r"\breactive\(", script)),
            "computed": len(re.findall(r"\bcomputed\(", script)),
            "watch": len(re.findall(r"\bwatch\(", script)),
            "watchEffect": len(re.findall(r"\bwatchEffect\(", script)),
            "v-for": len(VFOR_RE.findall(b["template"])),
            "v-if": len(re.findall(r"\bv-(?:else-)?if=", b["template"])),
        },
        "functions": [],
        "index_keys": [],
        "deep_watchers": [],
        "inline_collection_ops_in_vfor": [],
        "global_listeners_without_cleanup": False,
        "class_roots": set(),
    }
    for m in FUNC_RE.finditer(script):
        name = m.group(1) or m.group(2)
        info["functions"].append(name)
    for m in VFOR_RE.finditer(text):
        expr, rest = m.group(1), m.group(2)
        ln = line_of(text, m.start())
        if INDEX_KEY_RE.search(rest) or (":key" not in rest and "key=" not in rest):
            info["index_keys"].append({"line": ln, "v_for": expr.strip(), "key": (INDEX_KEY_RE.search(rest) or [None, "missing"])[1] if INDEX_KEY_RE.search(rest) else "missing"})
        if re.search(r"\.(filter|sort|map|slice|reverse)\(", expr):
            info["inline_collection_ops_in_vfor"].append({"line": ln, "v_for": expr.strip()})
    for m in re.finditer(r"deep\s*:\s*true", text):
        info["deep_watchers"].append(line_of(text, m.start()))
    if re.search(r"(window|document)\.addEventListener|setInterval\(", script) and not re.search(
        r"removeEventListener|clearInterval|onUnmounted|onBeforeUnmount|beforeUnmount|unmounted", script
    ):
        info["global_listeners_without_cleanup"] = True
    for m in CLASS_RE.finditer(b["template"]):
        for cls in m.group(1).split():
            # Root of BEM-ish names: modal-header -> modal, stat-card__title -> stat
            root_name = re.split(r"[-_]", cls)[0]
            if len(root_name) > 2 and root_name.isalpha():
                info["class_roots"].add(root_name)
    return info


def find_router_static_imports(root):
    hits = []
    for p in root.rglob("*.js"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if "router" not in p.as_posix().lower() and p.name != "main.js":
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if "createRouter" not in text:
            continue
        static = re.findall(r"^\s*import\s+(\w+)\s+from\s+['\"]([^'\"]+\.vue)['\"]", text, re.M)
        lazy = len(re.findall(r"\(\)\s*=>\s*import\(", text))
        hits.append({"file": p.relative_to(root).as_posix(), "static_view_imports": [f"{n} <- {s}" for n, s in static], "lazy_routes": lazy})
    return hits


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    if not args:
        print(__doc__)
        sys.exit(1)
    root = Path(args[0]).resolve()
    files = [p for p in root.rglob("*.vue") if not any(part in SKIP_DIRS for part in p.parts)]
    infos = [analyze_vue(p, root) for p in sorted(files)]

    # Cross-file: function names defined in more than one file (incl. .js modules,
    # so a helper that already exists in utils/ shows up next to its copies).
    func_files = defaultdict(list)
    for i in infos:
        for f in set(i["functions"]):
            func_files[f].append(i["file"])
    for p in root.rglob("*.js"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in FUNC_RE.finditer(text):
            name = m.group(1) or m.group(2)
            rel = p.relative_to(root).as_posix()
            if rel not in func_files[name]:
                func_files[name].append(rel)
    dup_funcs = {k: v for k, v in sorted(func_files.items()) if len(v) > 1 and k not in COMMON_FUNCS}

    # Cross-file: class roots shared by 3+ components hint at copy-pasted skeletons.
    root_files = defaultdict(list)
    for i in infos:
        for r in i["class_roots"]:
            root_files[r].append(i["file"])
    generic = {"btn", "button", "text", "flex", "icon", "card", "row", "col", "container", "label", "value", "item", "title"}
    shared_roots = {k: v for k, v in sorted(root_files.items(), key=lambda kv: -len(kv[1])) if len(v) >= 3 and k not in generic}

    sizes = [i["lines"] for i in infos] or [0]
    median = statistics.median(sizes)
    oversized = [{"file": i["file"], "lines": i["lines"]} for i in sorted(infos, key=lambda x: -x["lines"]) if i["lines"] >= max(400, 2 * median)]

    for i in infos:
        i["class_roots"] = sorted(i["class_roots"])
    report = {
        "root": str(root),
        "file_count": len(infos),
        "median_lines": median,
        "oversized": oversized,
        "duplicated_function_names": dup_funcs,
        "shared_class_roots": shared_roots,
        "index_or_missing_keys": [{"file": i["file"], **k} for i in infos for k in i["index_keys"]],
        "inline_collection_ops_in_vfor": [{"file": i["file"], **k} for i in infos for k in i["inline_collection_ops_in_vfor"]],
        "deep_watchers": [{"file": i["file"], "line": ln} for i in infos for ln in i["deep_watchers"]],
        "global_listeners_without_cleanup": [i["file"] for i in infos if i["global_listeners_without_cleanup"]],
        "router": find_router_static_imports(root),
        "files": infos,
    }

    if as_json:
        print(json.dumps(report, indent=2))
        return

    print(f"Vue inventory: {report['root']}  ({report['file_count']} .vue files, median {median:.0f} lines)\n")
    print("Files (lines: total = template/script/style | computed watch v-for):")
    for i in sorted(infos, key=lambda x: -x["lines"]):
        c = i["counts"]
        style = "script setup" if i["script_setup"] else ("setup()" if i["options_setup"] else "options")
        print(f"  {i['lines']:5d} = {i['template_lines']:4d}/{i['script_lines']:4d}/{i['style_lines']:4d} | "
              f"{c['computed']:2d} {c['watch'] + c['watchEffect']:2d} {c['v-for']:2d}  {i['file']}  [{style}]")

    def section(title, items, fmt):
        print(f"\n{title}:")
        if not items:
            print("  (none)")
        for it in items:
            print("  " + fmt(it))

    section("Oversized components (>= max(400, 2x median) lines)", oversized, lambda o: f"{o['file']} ({o['lines']} lines)")
    section("Function names defined in more than one file", list(dup_funcs.items()), lambda kv: f"{kv[0]}: {', '.join(kv[1])}")
    section("CSS class roots shared by 3+ components (possible copy-pasted skeletons)", list(shared_roots.items())[:15],
            lambda kv: f"{kv[0]}-*: {len(kv[1])} files ({', '.join(kv[1])})")
    section("v-for with index or missing :key", report["index_or_missing_keys"], lambda k: f"{k['file']}:{k['line']}  v-for=\"{k['v_for']}\"  key={k['key']}")
    section("Collection ops inside v-for expression", report["inline_collection_ops_in_vfor"], lambda k: f"{k['file']}:{k['line']}  v-for=\"{k['v_for']}\"")
    section("Deep watchers", report["deep_watchers"], lambda d: f"{d['file']}:{d['line']}")
    section("window/document listeners or intervals with no cleanup hook", report["global_listeners_without_cleanup"], str)
    section("Router setup", report["router"], lambda r: f"{r['file']}: {len(r['static_view_imports'])} static view imports, {r['lazy_routes']} lazy routes")
    print("\nThese are leads. Verify each one by reading the code before reporting it.")


if __name__ == "__main__":
    main()
