#!/usr/bin/env python3
import ast
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP_PATH = ROOT / "FEATURE_MAP.md"
SECTIONS = [
    "Invariants",
    "Wiring",
    "Feature index",
    "Where to change X",
]
WIRING_HEADER = ["Output", "Source", "Imports"]
FEATURE_HEADER = ["Feature", "Files", "Anchor"]
WHERE_HEADER = ["Task", "Edit", "Also touch"]
SKIP_COVERAGE = {"flake.lock", "uv.lock"}
PATH_SUFFIXES = (
    ".nix",
    ".md",
    ".py",
    ".sh",
    ".yml",
    ".yaml",
    ".json",
    ".lock",
    ".toml",
    ".txt",
)
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_'-]*")


def tokens_of(cell):
    if cell.strip() == "":
        return []
    found = re.findall(r"`([^`]*)`", cell)
    rebuilt = " ".join(f"`{item}`" for item in found)
    if rebuilt != cell.strip():
        return None
    return found


def table_parts(lines):
    header = None
    separators = 0
    data = []
    for line in lines:
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            separators += 1
            continue
        if header is None:
            header = cells
        else:
            data.append(cells)
    return header, separators, data


def split_sections(lines):
    indexes = [index for index, line in enumerate(lines) if line.startswith("## ")]
    names = [lines[index][3:].strip() for index in indexes]
    chunks = []
    for number, index in enumerate(indexes):
        end = indexes[number + 1] if number + 1 < len(indexes) else len(lines)
        chunks.append(lines[index + 1 : end])
    return names, chunks


def skip_nix_string(text, index):
    if text.startswith("''", index):
        index += 2
        while index < len(text):
            if text.startswith("'''", index):
                index += 3
                continue
            if text.startswith("''", index):
                return index + 2
            index += 1
        return index
    if index < len(text) and text[index] == '"':
        index += 1
        while index < len(text):
            if text[index] == "\\":
                index += 2
                continue
            if text[index] == '"':
                return index + 1
            index += 1
        return index
    return index + 1


def skip_nix_trivia(text, index):
    while index < len(text):
        if text[index] in " \t\r\n":
            index += 1
            continue
        if text[index] == "#":
            newline = text.find("\n", index)
            return len(text) if newline < 0 else skip_nix_trivia(text, newline + 1)
        break
    return index


def ident_at(text, index):
    match = IDENT.match(text, index)
    if match is None:
        return None
    before_ok = index == 0 or not (text[index - 1].isalnum() or text[index - 1] in "_'-")
    if not before_ok:
        return None
    return match.group(0)


def find_matching_brace(text, open_index):
    depth = 0
    index = open_index
    while index < len(text):
        char = text[index]
        if char == "#":
            newline = text.find("\n", index)
            index = len(text) if newline < 0 else newline + 1
            continue
        if char == '"' or text.startswith("''", index):
            index = skip_nix_string(text, index)
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
        index += 1
    return -1


def attrset_keys(text, open_index):
    keys = []
    index = open_index + 1
    depths = (1, 0, 0)
    while index < len(text) and depths[0]:
        char = text[index]
        if char == "#":
            newline = text.find("\n", index)
            index = len(text) if newline < 0 else newline + 1
            continue
        if char == '"' or text.startswith("''", index):
            index = skip_nix_string(text, index)
            continue
        if depths == (1, 0, 0):
            ident = ident_at(text, index)
            if ident:
                after = skip_nix_trivia(text, index + len(ident))
                if after < len(text) and text[after] == "=":
                    keys.append(ident)
                    index = after + 1
                    continue
                index += len(ident)
                continue
        depths = scan_depth_delta(char, depths)
        index += 1
    return keys


def scan_depth_delta(char, depths):
    brace, paren, bracket = depths
    if char == "{":
        brace += 1
    elif char == "}":
        brace -= 1
    elif char == "(":
        paren += 1
    elif char == ")":
        paren -= 1
    elif char == "[":
        bracket += 1
    elif char == "]":
        bracket -= 1
    return brace, paren, bracket


def find_toplevel_in(text, start):
    index = start
    depths = (0, 0, 0)
    while index < len(text):
        char = text[index]
        if char == "#":
            newline = text.find("\n", index)
            index = len(text) if newline < 0 else newline + 1
            continue
        if char == '"' or text.startswith("''", index):
            index = skip_nix_string(text, index)
            continue
        if depths == (0, 0, 0) and ident_at(text, index) == "in":
            return index
        depths = scan_depth_delta(char, depths)
        index += 1
    return -1


def value_end(text, start, limit):
    index = start
    depths = (0, 0, 0)
    while index < limit:
        char = text[index]
        if char == "#":
            newline = text.find("\n", index)
            index = limit if newline < 0 else newline + 1
            continue
        if char == '"' or text.startswith("''", index):
            index = skip_nix_string(text, index)
            continue
        if char == ";" and depths == (0, 0, 0):
            return index
        depths = scan_depth_delta(char, depths)
        index += 1
    return limit


def outputs_attrset_index(text):
    match = re.search(r"(?m)^[ \t]*outputs\s*=", text)
    if match is None:
        return -1
    index = skip_nix_trivia(text, match.end())
    if index < len(text) and text[index] == "{":
        close = find_matching_brace(text, index)
        if close < 0:
            return -1
        index = skip_nix_trivia(text, close + 1)
        if index < len(text) and text[index] == ":":
            index = skip_nix_trivia(text, index + 1)
    if ident_at(text, index) == "let":
        in_index = find_toplevel_in(text, index + 3)
        if in_index < 0:
            return -1
        index = skip_nix_trivia(text, in_index + 2)
    if index < len(text) and text[index] == "{":
        return index
    return -1


def group_value_span(text, outputs_open, group):
    close = find_matching_brace(text, outputs_open)
    if close < 0:
        return None
    pattern = rf"(?m)^[ \t]*{re.escape(group)}\s*="
    match = re.search(pattern, text[outputs_open:close])
    if match is None:
        return None
    start = outputs_open + match.end()
    return start, value_end(text, start, close)


def last_in_attrset(text, start, end):
    last = -1
    index = start
    while index < end:
        char = text[index]
        if char == "#":
            newline = text.find("\n", index)
            index = end if newline < 0 else newline + 1
            continue
        if char == '"' or text.startswith("''", index):
            index = skip_nix_string(text, index)
            continue
        if ident_at(text, index) == "in":
            brace = skip_nix_trivia(text, index + 2)
            if brace < end and text[brace] == "{":
                last = brace
            index += 2
            continue
        index += 1
    return last


def for_all_systems_keys(text, start, end):
    slice_text = text[start:end]
    direct = re.search(r"\(system:\s*\{", slice_text)
    if direct:
        return attrset_keys(text, start + direct.end() - 1)
    brace = last_in_attrset(text, start, end)
    if brace >= 0:
        return attrset_keys(text, brace)
    return []


def flake_outputs(text):
    outputs_open = outputs_attrset_index(text)
    if outputs_open < 0:
        return []
    names = []
    for group in attrset_keys(text, outputs_open):
        span = group_value_span(text, outputs_open, group)
        if span is None:
            names.append(group)
            continue
        start, end = span
        value = text[start:end]
        if "forAllSystems" in value:
            inner = for_all_systems_keys(text, start, end)
            if inner:
                names.extend(f"{group}.{item}" for item in inner)
                continue
        names.append(group)
    return names


def project_scripts():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    scripts = data.get("project", {}).get("scripts", {})
    return list(scripts.items())


def module_to_path(module):
    parts = module.split(".")
    file_path = ROOT / "src" / Path(*parts[:-1]) / f"{parts[-1]}.py"
    if file_path.is_file():
        return file_path.relative_to(ROOT).as_posix()
    init_path = ROOT / "src" / Path(*parts) / "__init__.py"
    if init_path.is_file():
        return init_path.relative_to(ROOT).as_posix()
    flat = ROOT / Path(*parts[:-1]) / f"{parts[-1]}.py"
    if flat.is_file():
        return flat.relative_to(ROOT).as_posix()
    return None


def resolve_script(target):
    module, _, symbol = target.partition(":")
    return module_to_path(module), symbol or None


def package_root():
    src = ROOT / "src"
    return src if src.is_dir() else ROOT


def module_name_for(path):
    rel = path.resolve().relative_to(package_root().resolve())
    parts = list(rel.parts)
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = parts[-1][:-3]
    return ".".join(parts)


def local_imports(py_path):
    py_path = py_path.resolve()
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    current = module_name_for(py_path)
    found = set()
    rel_self = py_path.relative_to(ROOT.resolve()).as_posix()
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = current.split(".")
                if py_path.name != "__init__.py":
                    base = base[:-1]
                if node.level > 1:
                    base = base[: -(node.level - 1)]
                prefix = ".".join(part for part in base if part)
                if node.module:
                    names = [f"{prefix}.{node.module}" if prefix else node.module]
                else:
                    names = [
                        f"{prefix}.{alias.name}" if prefix else alias.name for alias in node.names
                    ]
            elif node.module:
                names = [node.module]
        for name in names:
            resolved = module_to_path(name)
            if resolved and resolved != rel_self:
                found.add(resolved)
    return sorted(found)


def src_python_files():
    root = package_root()
    files = []
    for path in sorted(root.rglob("*.py")):
        if path.is_file():
            files.append(path)
    return files


def looks_like_path(token):
    if token.startswith("/") or "\\" in token or " " in token or "\n" in token:
        return True
    if "/" in token or token.startswith("."):
        return True
    if token.endswith(PATH_SUFFIXES):
        return True
    return (ROOT / token).exists()


def path_exists(token):
    if token.startswith("/") or ".." in token.split("/"):
        return False
    candidate = (ROOT / token).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        return False
    return candidate.exists()


def tracked_files():
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    files = []
    for line in result.stdout.splitlines():
        if line in SKIP_COVERAGE:
            continue
        files.append(line)
    return files


def unexpected_lines(lines, allowed):
    bad = []
    for line in lines:
        if line.strip() == "":
            continue
        if not allowed(line):
            bad.append(line)
    return bad


def check_sorted(rows, label, errors):
    ordered = sorted(rows, key=lambda row: tuple(row))
    if rows != ordered:
        errors.append(f"{label} is not sorted")


def check_invariants(lines, errors):
    bad = unexpected_lines(lines, lambda line: line.startswith("- "))
    for line in bad:
        errors.append(f"Invariants has unexpected line: {line}")
    bullets = [line for line in lines if line.startswith("- ")]
    if not 4 <= len(bullets) <= 6:
        errors.append(f"Invariants has {len(bullets)} bullets; expected 4 to 6")
    if bullets != sorted(bullets):
        errors.append("Invariants bullets are not sorted")


def expected_wiring():
    rows = []
    flake = (ROOT / "flake.nix").read_text(encoding="utf-8")
    for name in flake_outputs(flake):
        rows.append((name, "flake.nix", []))
    for script, target in project_scripts():
        source, _symbol = resolve_script(target)
        imports = local_imports(ROOT / source) if source else []
        rows.append((script, source, imports))
    return rows


def parse_imports_cell(cell, errors, label):
    if cell.strip() == "none":
        return []
    found = tokens_of(cell)
    if not found:
        errors.append(f"{label} must be none or backtick paths: {cell}")
        return None
    return found


def check_wiring(lines, errors):
    bad = unexpected_lines(
        lines,
        lambda line: line.startswith("|") or line.startswith("- "),
    )
    for line in bad:
        errors.append(f"Wiring has unexpected line: {line}")
    header, separators, data = table_parts(lines)
    if header != WIRING_HEADER:
        errors.append(f"Wiring header is {header}")
        return
    if separators != 1:
        errors.append(f"Wiring table separator count is {separators}")
    if any(len(row) != len(WIRING_HEADER) for row in data):
        errors.append("Wiring rows must have 3 columns")
        return
    expected = expected_wiring()
    if len(data) != len(expected):
        errors.append(f"Wiring row count {len(data)} != expected {len(expected)}")
        return
    for row, want in zip(data, expected, strict=True):
        output_tokens = tokens_of(row[0])
        source_tokens = tokens_of(row[1])
        imports = parse_imports_cell(row[2], errors, "Wiring imports")
        if output_tokens is None or len(output_tokens) != 1:
            errors.append(f"Wiring output cell is not one token: {row[0]}")
            continue
        if source_tokens is None or len(source_tokens) != 1:
            errors.append(f"Wiring source cell is not one token: {row[1]}")
            continue
        if output_tokens[0] != want[0]:
            errors.append(f"Wiring output {output_tokens[0]} != {want[0]}")
        if source_tokens[0] != want[1]:
            errors.append(f"Wiring source for {want[0]} is {source_tokens[0]}")
        if imports is not None and imports != want[2]:
            errors.append(f"Wiring imports for {want[0]} are {imports}")
        if want[1] is None:
            errors.append(f"Could not resolve source for {want[0]}")
    bullets = [line for line in lines if line.startswith("- ")]
    if bullets != sorted(bullets):
        errors.append("Wiring bullets are not sorted")
    expected_bullets = []
    for path in src_python_files():
        rel = path.relative_to(ROOT).as_posix()
        imported = local_imports(path)
        if not imported:
            continue
        rendered = " ".join(f"`{item}`" for item in imported)
        expected_bullets.append(f"- `{rel}` imports {rendered}")
    expected_bullets.sort()
    if bullets != expected_bullets:
        errors.append(f"Wiring bullets {bullets} != {expected_bullets}")


def check_feature(lines, errors):
    bad = unexpected_lines(lines, lambda line: line.startswith("|"))
    for line in bad:
        errors.append(f"Feature index has unexpected line: {line}")
    header, separators, data = table_parts(lines)
    if header != FEATURE_HEADER:
        errors.append(f"Feature index header is {header}")
        return
    if separators != 1:
        errors.append(f"Feature index separator count is {separators}")
    if any(len(row) != 3 for row in data):
        errors.append("Feature index rows must have 3 columns")
        return
    check_sorted(data, "Feature index", errors)
    for row in data:
        files = tokens_of(row[1])
        anchor = tokens_of(row[2])
        if not files:
            errors.append(f"Feature index files cell is empty: {row[0]}")
            continue
        if anchor is None or len(anchor) != 1 or anchor[0] == "":
            errors.append(f"Feature index anchor cell is invalid: {row[0]}")
            continue
        symbol = anchor[0]
        for rel in files:
            file_path = ROOT / rel
            if not file_path.is_file():
                errors.append(f"Feature index file missing: {rel}")
                continue
            text = file_path.read_text(encoding="utf-8")
            if symbol not in text:
                errors.append(f"Anchor {symbol} missing from {rel}")


def check_where(lines, errors):
    bad = unexpected_lines(lines, lambda line: line.startswith("|"))
    for line in bad:
        errors.append(f"Where to change X has unexpected line: {line}")
    header, separators, data = table_parts(lines)
    if header != WHERE_HEADER:
        errors.append(f"Where to change X header is {header}")
        return
    if separators != 1:
        errors.append(f"Where to change X separator count is {separators}")
    if any(len(row) != 3 for row in data):
        errors.append("Where to change X rows must have 3 columns")
        return
    check_sorted(data, "Where to change X", errors)
    for row in data:
        for cell in row[1:]:
            found = tokens_of(cell)
            if not found:
                errors.append(f"Where to change X cell is empty: {row[0]}")


def check_paths(text, errors):
    for match in re.finditer(r"`([^`]*)`", text):
        token = match.group(1)
        if token == "":
            errors.append("empty backtick")
            continue
        if any(char in token for char in "{}*?"):
            errors.append(f"brace or glob backtick: {token}")
            continue
        if looks_like_path(token) and not path_exists(token):
            errors.append(f"missing path: {token}")


def check_coverage(text, errors):
    missing = []
    for rel in tracked_files():
        if f"`{rel}`" not in text:
            missing.append(rel)
    if missing:
        errors.append(f"unmapped files: {missing}")
    return len(tracked_files()) - len(missing)


def check_forbidden(text, errors):
    if "<!--" in text:
        errors.append("HTML comment found")
    if "http://" in text or "https://" in text:
        errors.append("URL found")
    if re.search(r"\d+\.\d+", text):
        errors.append("version or dotted number found")
    if re.search(r"\b[0-9a-f]{32,}\b", text):
        errors.append("hash found")


def main():
    if not MAP_PATH.is_file():
        print("FEATURE_MAP.md is missing")
        return 1
    data = MAP_PATH.read_bytes()
    text = data.decode("utf-8")
    lines = text.splitlines()
    errors = []
    if len(lines) > 120:
        errors.append(f"line count {len(lines)} exceeds 120")
    if len(data) > 8000:
        errors.append(f"byte count {len(data)} exceeds 8000")
    if len(data) / 4 > 2200:
        errors.append(f"estimated tokens {len(data) / 4} exceed 2200")
    for number, line in enumerate(lines, 1):
        if len(line) > 200:
            errors.append(f"line {number} length {len(line)} exceeds 200")
    check_forbidden(text, errors)
    if not lines or lines[0] != "# Feature map":
        errors.append("title must be '# Feature map'")
    names, chunks = split_sections(lines)
    if names != SECTIONS:
        errors.append(f"sections are {names}")
        chunks = [[] for _ in SECTIONS]
    else:
        check_invariants(chunks[0], errors)
        check_wiring(chunks[1], errors)
        check_feature(chunks[2], errors)
        check_where(chunks[3], errors)
        check_paths(text, errors)
    mapped = check_coverage(text, errors)
    if errors:
        print("\n".join(errors))
        return 1
    max_line = max(len(line) for line in lines)
    print(
        "feature map ok "
        f"lines={len(lines)} bytes={len(data)} tokens={len(data) / 4} "
        f"max_line={max_line} mapped={mapped}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
