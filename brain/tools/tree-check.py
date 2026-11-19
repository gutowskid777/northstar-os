#!/usr/bin/env python3
"""tree-check.py: the folder law, in one place.

The law lives as data in brain/tree.json. This tool is the only thing that reads it, so the
pre-commit guard, the weekly review and every pack installer judge the tree the same way.

  python3 brain/tools/tree-check.py                 check what is staged for the next commit (the guard runs this)
  python3 brain/tools/tree-check.py --all           check every file in the working tree, tracked or not
  python3 brain/tools/tree-check.py --tsv           machine output: one `path<TAB>what is wrong` per line
  python3 brain/tools/tree-check.py show            print the law in plain words
  python3 brain/tools/tree-check.py add-root <name> [--context self|children|none]
  python3 brain/tools/tree-check.py remove-root <name>
  python3 brain/tools/tree-check.py allow-brain <name>      (a trailing / or no dot = a folder, else a file)
  python3 brain/tools/tree-check.py disallow-brain <name>

The law, two levels:
  1. The top of the repo holds only the folders in `roots` and the files in `root_files`
     (_trash/ is gitignored and never checked). brain/ holds only `brain_root` files and
     `brain_dirs` folders.
  2. A "context root" is where the user's own files live: projects/<name>/ by default, plus any
     root a pack registers (add-root school). Each has a context.md. Once it has subfolders, that
     context.md needs a `## Folders` list, one line per folder that may exist:
         - `drafts/` what goes here
     `*` matches one folder name, fnmatch classes work (`[fs][ap][0-9][0-9]` = fa26, sp27), and a
     trailing `/**` means anything below is free (an app, a generated tree). A line containing
     LEGACY is allowed but reported by --all, so it gets migrated. A folder not on the list is a
     stray, and adding its line is how a new folder tells everyone after you what it is for.

Staged mode only judges folders that are NEW in this commit, so old drift never blocks a commit;
--all reports old drift too, plus empty folders.

Exit 0 clean, 1 problems found, 2 bad usage. Python 3 standard library only.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LAW = {
    "roots": ["brain", "projects", "dashboard", "packs", "docs", "example", ".claude", ".github"],
    "root_files": [".gitignore", "CLAUDE.md", "AGENTS.md", "README.md", "LICENSE", "serve.py"],
    "brain_root": ["README.md", "brain-state.md", "goals.md", "rules.md", "rules.local.md", "facts-core.md",
                   "queue.json", "your-move.md", "connectors.md", "tree.json", "doc-structure.md"],
    "brain_dirs": ["docs", "history", "routines", "tools", "workflows"],
    "context_roots": ["projects/*"],
}
NEVER_CHECKED = {"_trash", ".git"}
JUNK = {".DS_Store", "Thumbs.db"}
NAME_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def repo_root():
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, cwd=HERE)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip(), True
    except OSError:
        pass
    return os.path.dirname(os.path.dirname(HERE)), False


ROOT, HAS_GIT = repo_root()
LAW_PATH = os.path.join(ROOT, "brain", "tree.json")


def load_law():
    try:
        with open(LAW_PATH, encoding="utf-8") as fh:
            law = json.load(fh)
    except FileNotFoundError:
        print("note: brain/tree.json is missing, so the built-in default law is used.", file=sys.stderr)
        law = {}
    except ValueError as e:
        print(f"brain/tree.json is not valid JSON ({e}). Fix the file, or move it to _trash/ to fall back "
              f"to the default law.", file=sys.stderr)
        sys.exit(2)
    for k, v in DEFAULT_LAW.items():
        law.setdefault(k, list(v))
    return law


def save_law(law):
    tmp = LAW_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(law, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, LAW_PATH)


def git(*args):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, text=True, cwd=ROOT)
    return r.stdout.splitlines() if r.returncode == 0 else []


def git_text(*args):
    r = subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT)
    return r.stdout if r.returncode == 0 else None


# --------------------------------------------------------------------------------------------
# where a path sits
# --------------------------------------------------------------------------------------------
def context_root(path, patterns):
    """('ok', root, rel_parts) inside a context root, ('loose', parent) for a file sitting where only
    folders belong (projects/notes.md), or None when no context root covers the path."""
    parts = path.split("/")
    best = None
    for pat in sorted(patterns, key=lambda p: -len(p.split("/"))):
        ps = pat.strip("/").split("/")
        if len(parts) > len(ps) and all(fnmatch.fnmatchcase(s, q) for s, q in zip(parts, ps)):
            best = ("ok", "/".join(parts[:len(ps)]), parts[len(ps):])
            break
        if len(parts) == len(ps) and len(ps) > 1 and \
                all(fnmatch.fnmatchcase(s, q) for s, q in zip(parts[:-1], ps[:-1])):
            best = ("loose", "/".join(parts[:-1]))
            break
    return best


def parse_folders(text):
    """(patterns, legacy) from a context.md, or None if it has no ## Folders section."""
    if not text:
        return None
    m = re.search(r"^## Folders[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not m:
        return None
    pats, legacy = [], set()
    for line in m.group(1).splitlines():
        lm = re.match(r"\s*-\s*`([^`]+)`", line)
        if not lm:
            continue
        p = lm.group(1).strip().strip("/")
        pats.append(p)
        if "LEGACY" in line:
            legacy.add(p)
    return pats, legacy


def match(rel_dir, pattern):
    segs, ps = rel_dir.split("/"), pattern.split("/")
    if ps[-1] == "**":
        base = ps[:-1]
        return len(segs) >= len(base) and all(fnmatch.fnmatchcase(s, q) for s, q in zip(segs, base))
    return len(segs) == len(ps) and all(fnmatch.fnmatchcase(s, q) for s, q in zip(segs, ps))


def check_level1(path, law, has_context):
    """(what is wrong, the fix) or None."""
    parts = path.split("/")
    top = parts[0]
    allowed_tops = " ".join(f"{r}/" for r in law["roots"])
    if len(parts) == 1:
        if top in law["root_files"]:
            return None
        return (f"a loose file at the top of the repo. Only these files may sit there: "
                f"{', '.join(law['root_files'])}.",
                f"move it into a project, for example:  mkdir -p projects/<name> && mv '{path}' projects/<name>/"
                f"   (scratch you do not need goes to _trash/ instead)")
    if top not in law["roots"]:
        return (f"'{top}/' is not an allowed top folder. Allowed: {allowed_tops} (plus _trash/, which git ignores).",
                f"move it into projects/<name>/ or _trash/. If it really is a new kind of thing, register it "
                f"first:  python3 brain/tools/tree-check.py add-root {top}")
    if top == "brain":
        if len(parts) == 2 and parts[1] not in law["brain_root"]:
            return ("not one of the core files allowed directly in brain/ "
                    f"({', '.join(law['brain_root'])}).",
                    f"standing docs go to brain/docs/, dated or finished things to brain/history/, your own "
                    f"methods to brain/workflows/, scripts to brain/tools/. For example:  mv '{path}' brain/docs/")
        if len(parts) > 2 and parts[1] not in law["brain_dirs"]:
            return (f"brain/{parts[1]}/ is not a named brain folder ({', '.join(d + '/' for d in law['brain_dirs'])}).",
                    f"move its files into one of those. If a pack needs this folder, register it:  "
                    f"python3 brain/tools/tree-check.py allow-brain {parts[1]}/")
        return None
    cr = context_root(path, law["context_roots"])
    if cr is None:
        return None
    if cr[0] == "loose":
        return (f"a file sitting directly in {cr[1]}/. Every file there belongs inside {cr[1]}/<name>/.",
                f"mkdir -p {cr[1]}/<name> && mv '{path}' {cr[1]}/<name>/   (and give the new folder a context.md)")
    root = cr[1]
    if not has_context(root):
        return (f"{root}/ has no context.md, the one-page map every project starts with.",
                f"create {root}/context.md: what it is, what is next, and a Docs Index "
                f"(template: brain/doc-structure.md, section Per project). Add it in this same commit.")
    return None


def all_context_roots(law):
    roots = []
    for pat in law["context_roots"]:
        ps = pat.strip("/").split("/")
        base = os.path.join(ROOT, *[s for s in ps if not any(c in s for c in "*?[")])
        if len(ps) == 1 and os.path.isdir(base):
            roots.append(ps[0])
        elif ps[-1] == "*" and os.path.isdir(base):
            prefix = "/".join(ps[:-1])
            roots += [f"{prefix}/{n}" for n in sorted(os.listdir(base))
                      if os.path.isdir(os.path.join(base, n)) and not n.startswith(".")]
    return roots


def walk_files():
    """Every file on disk when git is not available. Skips _trash/, .git/ and caches."""
    out = []
    for cur, ds, fs in os.walk(ROOT):
        rel = os.path.relpath(cur, ROOT)
        ds[:] = [d for d in ds if d not in NEVER_CHECKED | {"node_modules", "__pycache__"}
                 and not (rel == "." and d in NEVER_CHECKED)]
        for f in fs:
            if f in JUNK or f.endswith((".pyc", ".bak", ".tmp")):
                continue
            out.append(os.path.normpath(os.path.join(rel, f)).replace(os.sep, "/"))
    return out


def run_check(staged, tsv):
    law = load_law()
    os.chdir(ROOT)
    if staged:
        if not HAS_GIT:
            print("Folder check skipped: this folder is not a git repository, so nothing is staged. "
                  "Use --all to check the files on disk.")
            return 0
        paths = git("diff", "--cached", "--name-only", "--diff-filter=ACMR")
        index = set(git("ls-files"))
        has_context = lambda r: f"{r}/context.md" in index
        read_context = lambda r: git_text("show", f":{r}/context.md")
        head_dirs = set()
        for f in git("ls-tree", "-r", "--name-only", "HEAD"):
            d = os.path.dirname(f)
            while d:
                head_dirs.add(d)
                d = os.path.dirname(d)
        is_new = lambda d: d not in head_dirs
    else:
        if HAS_GIT:
            paths = [p for p in git("ls-files", "--cached", "--others", "--exclude-standard") if os.path.exists(p)]
        else:
            paths = walk_files()
        has_context = lambda r: os.path.isfile(f"{r}/context.md")
        read_context = lambda r: open(f"{r}/context.md", encoding="utf-8", errors="replace").read() \
            if os.path.isfile(f"{r}/context.md") else None
        is_new = lambda d: True
    paths = [p for p in paths if os.path.basename(p) not in JUNK and p.split("/")[0] not in NEVER_CHECKED]

    bad = {}
    for p in paths:
        r = check_level1(p, law, has_context)
        if r:
            bad[p] = r

    # level 2: the declared folders inside each context root
    seen, dirs = set(), []
    for p in paths:
        if p in bad:
            continue
        cr = context_root(p, law["context_roots"])
        if not cr or cr[0] != "ok":
            continue
        root, rel_parts = cr[1], cr[2]
        for i in range(1, len(rel_parts)):
            rel = "/".join(rel_parts[:i])
            if (root, rel) not in seen:
                seen.add((root, rel))
                dirs.append((root, rel))

    if not staged:
        for root in all_context_roots(law):
            for cur, ds, fs in os.walk(root):
                ds[:] = [d for d in ds if d not in (".git", "node_modules", ".next", "__pycache__")]
                if not ds and not [f for f in fs if f not in JUNK]:
                    rel = os.path.relpath(cur, root)
                    ignored = HAS_GIT and subprocess.run(["git", "check-ignore", "-q", cur], cwd=ROOT).returncode == 0
                    if rel != "." and not ignored:
                        bad[cur + "/"] = ("an empty folder.", f"move it to _trash/ (it holds nothing):  mv '{cur}' _trash/")

    rules, undeclared = {}, set()
    for root, rel in dirs:  # a parent is always listed before its children
        if root not in rules:
            rules[root] = parse_folders(read_context(root))
        r = rules[root]
        path = f"{root}/{rel}/"
        if any((root, rel[:i]) in undeclared for i, c in enumerate(rel) if c == "/"):
            continue
        if r is None:
            if is_new(f"{root}/{rel}"):
                bad.setdefault(f"{root}/context.md", (
                    f"{root}/ has subfolders but its context.md has no `## Folders` list.",
                    f"add this to {root}/context.md, one line per folder:  ## Folders  then  - `{rel.split('/')[0]}/` "
                    f"what goes here"))
            continue
        pats, legacy = r
        hits = [q for q in pats if match(rel, q)]
        if not hits:
            undeclared.add((root, rel))
            if is_new(f"{root}/{rel}"):
                bad[path] = (f"the folder {rel}/ is not listed in {root}/context.md under ## Folders.",
                             f"put the files in a folder that is listed there, or add this line under ## Folders "
                             f"in {root}/context.md:  - `{rel}/` <what goes here>")
        elif not staged and all(q in legacy for q in hits):
            bad[path] = ("a folder marked LEGACY in its context.md.",
                         "move its files to the folder that replaced it, fix any links to them, then drop the LEGACY line.")

    # one entry per stray top folder, not one per file inside it
    by_top = {}
    for p, (what, _) in bad.items():
        if "is not an allowed top folder" in what and "/" in p:
            by_top.setdefault(p.split("/")[0], []).append(p)
    for top, ps in by_top.items():
        if len(ps) < 2:
            continue
        first = bad[ps[0]]
        for p in ps:
            del bad[p]
        bad[f"{top}/"] = (first[0] + f" It holds {len(ps)} files.", first[1])

    if tsv:
        for p, (what, fix) in sorted(bad.items()):
            print(f"{p}\t{what} Fix: {fix}")
        return 1 if bad else 0
    where = "staged files" if staged else "files"
    if not bad:
        print(f"Folder check: clean ({len(paths)} {where} checked).")
        return 0
    print(f"Folder check: {len(bad)} problem{'s' if len(bad) != 1 else ''} in {len(paths)} {where}.")
    for i, (p, (what, fix)) in enumerate(sorted(bad.items()), 1):
        print(f"\n  {i}. {p}\n     What is wrong: {what}\n     Fix: {fix}")
    print("\n  The full folder law: brain/doc-structure.md, section The tree.")
    return 1


# --------------------------------------------------------------------------------------------
# registering roots and brain entries (pack installers call these)
# --------------------------------------------------------------------------------------------
def need_name(args, verb):
    if not args:
        print(f"usage: tree-check.py {verb} <name>", file=sys.stderr)
        sys.exit(2)
    name = args[0].strip()
    if not NAME_RX.match(name.rstrip("/")) or "/" in name.rstrip("/"):
        print(f"'{name}' is not a usable name: one folder or file name, letters, digits, dot, dash, underscore.",
              file=sys.stderr)
        sys.exit(2)
    return name


def cmd_add_root(args):
    name = need_name(args, "add-root").rstrip("/")
    if name in NEVER_CHECKED:
        print(f"{name}/ is never checked and cannot be a root.", file=sys.stderr)
        return 2
    ctx = "self"
    if "--context" in args:
        i = args.index("--context")
        ctx = args[i + 1] if i + 1 < len(args) else ""
    if ctx not in ("self", "children", "none"):
        print("--context takes self (the folder has one context.md), children (each folder inside is its own "
              "project with a context.md) or none (no context.md needed).", file=sys.stderr)
        return 2
    law = load_law()
    changed = False
    if name not in law["roots"]:
        law["roots"].append(name)
        changed = True
    pat = {"self": name, "children": f"{name}/*", "none": None}[ctx]
    stale = [p for p in law["context_roots"] if p.split("/")[0] == name and p != pat]
    for p in stale:
        law["context_roots"].remove(p)
        changed = True
    if pat and pat not in law["context_roots"]:
        law["context_roots"].append(pat)
        changed = True
    if changed:
        save_law(law)
    print(f"{'registered' if changed else 'already registered'}: {name}/ is an allowed top folder"
          + {"self": f" and needs {name}/context.md", "children": f" and every {name}/<name>/ needs a context.md",
             "none": ""}[ctx] + ".")
    return 0


def cmd_remove_root(args):
    name = need_name(args, "remove-root").rstrip("/")
    if name in ("brain", "projects"):
        print(f"{name}/ is part of the core and cannot be removed.", file=sys.stderr)
        return 2
    law = load_law()
    before = (list(law["roots"]), list(law["context_roots"]))
    law["roots"] = [r for r in law["roots"] if r != name]
    law["context_roots"] = [p for p in law["context_roots"] if p.split("/")[0] != name]
    if (law["roots"], law["context_roots"]) != before:
        save_law(law)
        print(f"unregistered: {name}/ is no longer an allowed top folder. Nothing on disk was moved.")
    else:
        print(f"not registered: {name}/ was not an allowed top folder.")
    return 0


def brain_kind(name):
    return "brain_dirs" if name.endswith("/") or "." not in name else "brain_root"


def cmd_allow_brain(args):
    name = need_name(args, "allow-brain")
    key, clean = brain_kind(name), name.rstrip("/")
    law = load_law()
    if clean in law[key]:
        print(f"already allowed: brain/{clean}{'/' if key == 'brain_dirs' else ''}")
        return 0
    law[key].append(clean)
    save_law(law)
    print(f"allowed: brain/{clean}{'/' if key == 'brain_dirs' else ''}")
    return 0


def cmd_disallow_brain(args):
    name = need_name(args, "disallow-brain")
    key, clean = brain_kind(name), name.rstrip("/")
    core = set(DEFAULT_LAW[key])
    if clean in core:
        print(f"brain/{clean} is part of the core and cannot be disallowed.", file=sys.stderr)
        return 2
    law = load_law()
    if clean not in law[key]:
        print(f"not allowed anyway: brain/{clean}")
        return 0
    law[key].remove(clean)
    save_law(law)
    print(f"disallowed: brain/{clean}. Nothing on disk was moved.")
    return 0


def cmd_show(_):
    law = load_law()
    print("The folder law (brain/tree.json):")
    print("  Top folders:      " + " ".join(r + "/" for r in law["roots"]) + "  (_trash/ is gitignored)")
    print("  Top files:        " + " ".join(law["root_files"]))
    print("  brain/ files:     " + " ".join(law["brain_root"]))
    print("  brain/ folders:   " + " ".join(d + "/" for d in law["brain_dirs"]))
    print("  Need context.md:  " + " ".join(p.replace("*", "<name>") + "/" for p in law["context_roots"]))
    return 0


def main(argv):
    cmds = {"add-root": cmd_add_root, "remove-root": cmd_remove_root, "allow-brain": cmd_allow_brain,
            "disallow-brain": cmd_disallow_brain, "show": cmd_show}
    if argv and argv[0] in cmds:
        return cmds[argv[0]](argv[1:])
    if argv and argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    unknown = [a for a in argv if a not in ("--all", "--staged", "--tsv")]
    if unknown:
        print(f"unknown argument: {unknown[0]}. Run with --help to see the commands.", file=sys.stderr)
        return 2
    return run_check(staged="--all" not in argv, tsv="--tsv" in argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
