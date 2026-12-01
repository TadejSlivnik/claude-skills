---
name: claude-md
description: Decides what belongs in a repo's CLAUDE.md and what belongs in the code instead, then applies it when adding, reviewing, or trimming one. Use when adding a line to a CLAUDE.md, reviewing a diff that touches one, or cutting down a CLAUDE.md that has grown too long.
---

# What belongs in a CLAUDE.md

A `CLAUDE.md` loads into every session, so each line costs context on tasks that never need it.
A line stays only if **it cannot be learned by reading one file**, or if **getting it wrong is
expensive and the code looks like it needs fixing**.

## The rule

- **Keep there:** stack and environment constraints, commands (including how to run one test),
  architecture that spans files, a table of which feature starts in which class, deployment and
  test-harness basics, and `## Deliberate — do not flag in review`, one line per entry naming
  where the reasoning lives.
- **Put in the code it describes**, as a docblock or config comment: one feature's behaviour,
  response shapes and status codes, an endpoint's providers and processors, one command's or
  service's rules, and limit tables that mirror a config file.
- **Leave out:** how a past bug was found, and anything readable from the code.

**Never delete a detail that exists only in `CLAUDE.md`.** Move it into the code first, and
repoint any comment that cites the removed section.

**Describe only what is true now**, in `CLAUDE.md` and in code comments alike. Never record what
a feature used to do, what it replaced, or what was renamed: no "no longer", "now … instead of",
"previously", "was", "old", "new", "replaced", "renamed from". When behaviour changes, rewrite the
line to state the current behaviour as if it had always been so. History belongs in the commit
message.

## Adding a line

1. Run it through the rule. If it fails, write it where the rule says instead, and stop.
   Phrase it in the present tense, with no reference to what came before.
2. If it passes, add it to the section it belongs to, in the file's existing style. Name files
   and classes rather than restating what they contain.
3. A decision that looks like a bug but is intended goes under
   `## Deliberate — do not flag in review`, as one line: what it is, and where the reasoning
   lives (a docblock, an ADR, an issue). Create the section if it is missing.

## Reviewing a diff that touches a CLAUDE.md

1. Check each **added** line against the rule. One that fails is a finding: name where it
   should live instead.
2. Check each **removed** line for a detail that now exists nowhere else: search the code for
   it. One that is gone is a finding: name where it must be restored.
3. Check every added line, and every added or changed code comment, for history: wording
   that describes a previous state or a replacement. Each is a finding: give the present-tense
   line that should replace it.
4. Check that no comment in the code still cites a section the diff removed or renamed.

## Trimming an existing CLAUDE.md

1. Record the word count before you start (`wc -w CLAUDE.md`).
2. Sort every line into keep, move to code, or leave out, using the rule. Rewrite any line
   you keep or move that records history so it states only the current behaviour.
3. For each line to move: find the code it describes, write the detail there as a docblock or
   config comment, then remove it from `CLAUDE.md`. For each line to leave out: confirm the code
   or another file already says it before removing it.
4. Search the repo for references to any section you removed or renamed (`grep -rn` the
   heading text) and repoint them.
5. Commit the moves to code and the `CLAUDE.md` cut together, so no commit loses a detail.
6. Report the word count before and after, and list what moved where.
