# Project and doc structure: the folder law in detail
# STATUS: ACTIVE
# Pulled on demand. The short version is rules.md section 8. The law itself is data in brain/tree.json.

Purpose: stop sprawl. A fresh chat must be able to tell, in seconds, what a project is and which
document is the live one, without guessing from filenames and dates.

## The tree (enforced by brain/tools/tree-check.py on every commit)

A layout that lives only in a document is true the week you write it and false three months later,
so this one is a check. `python3 brain/tools/tree-check.py --all` checks everything on disk;
`python3 brain/tools/tree-check.py show` prints the current law.

```
CLAUDE.md AGENTS.md README.md LICENSE serve.py .gitignore    the only loose files at the top
brain/        the OS. Its root is a closed list:
                brain-state.md goals.md rules.md rules.local.md facts-core.md queue.json
                your-move.md connectors.md tree.json doc-structure.md README.md
                (+ credentials.md, gitignored)
  docs/         standing docs not read every chat
  history/      dated and finished: decisions-YYYY-MM.md, queue-closed-YYYY-MM.json
  routines/     recurring jobs, plus config.json (watermarks, drift mode, installed packs)
  tools/        every script and hook
  workflows/    your own methods, one file each (saved the second time you explain one)
  knowledge/    appears only when the footprint pack is installed
projects/<name>/   one folder per project, flat. context.md is mandatory at its top.
school/            appears only when the student pack is installed (it has its own context.md)
packs/<name>/      the opt-in packs that ship with the repo: student, connect, footprint
dashboard/         the local dashboard page and its data
docs/ example/ .claude/ .github/   shipped with the repo
_trash/            gitignored. Retired things move here; nothing is ever deleted.
```

**Creating anything, the checklist:** (1) which of those is it? (2) a new project: write
`projects/<name>/context.md` first, then the files; (3) part of an existing project: inside it;
(4) a brain file: which named subfolder? The root list is closed; (5) a new top folder: only through
`python3 brain/tools/tree-check.py add-root <name>`, which is what pack installers use.

That last friction is deliberate. A new top folder is a structural decision, and it should cost
one deliberate command rather than happen by accident at 2am.

## Inside a project: the `## Folders` list

Once a project has subfolders, its `context.md` lists every folder that may exist, one line each:

```
## Folders
- `drafts/` writing in progress
- `assets/` images and exports used by the docs
- `app/**` the code; anything below is free
```

`*` matches one folder name, fnmatch classes work (`[fs][ap][0-9][0-9]` = fa26, sp27), and a
trailing `/**` means anything below is free (an app, a generated tree; never a folder you file
things into by hand). A line marked `LEGACY` is allowed but reported until it is migrated. A folder
not on the list is a stray, and adding its line is how a new folder tells everyone after you what it
is for. The commit check only judges folders that are new in that commit, so old drift never blocks.

## Per project

- Each project has ONE `context.md`: the central map. What it is, what is next, the `## Folders`
  list, and a Docs Index table listing every doc with a STATUS and a one-liner, active on top.
- A project that spans folders keeps its `context.md` in the primary one; the others get a one-line
  pointer at the top: `> Canonical map: <path>/context.md`.

## Every doc header carries

```
# STATUS: ACTIVE | CANONICAL | SOURCE OF TRUTH | SHIPPED | REFERENCE | ARCHIVED | SUPERSEDED-BY <path>
# Created: YYYY-MM-DD · Updated: YYYY-MM-DD
```

## Creating a doc

1. Check the project's Docs Index first.
2. If an existing doc covers it, extend that doc.
3. Only if it is genuinely new: create it, register it in the Docs Index with a status, and mark
   what it supersedes. A superseded file moves to `_trash/<project>/<date>-<name>/` unless two
   versions are being compared right now.

Update the doc as decisions land, not later. And a small checklist does not need a doc: a queue
row is enough.

## Ask first

When a chat's focus is ambiguous or starts a new topic without saying which project it belongs to,
ask one sentence before digging or editing: "Quick check, what are we working on?" A wrong-doc edit
costs far more than a one-line question.
