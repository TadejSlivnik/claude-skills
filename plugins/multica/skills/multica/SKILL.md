---
name: multica
description: Read and drive a Multica workspace, cloud or self-hosted — get issues and comments, create tasks with the right project/labels, make one task wait for another, dispatch work to agents, push agent instructions and project/workspace context, cancel duplicate runs, and diagnose a stalled pipeline. Use when the user invokes /multica, pastes a multica.ai issue URL, names an issue key like WEBS-41, or says "create a task/issue in multica", "add a label to that task", "make this wait for that one", "check that task", "why did this stall", "hand it to the Reviewer", "update the agent instructions", "is the runtime up".
---

# Multica

A Multica workspace runs **agents** against **issues**. Work moves by *dispatching* an
issue to an agent, which starts a run on a **runtime** (a machine running the Multica
daemon). Everything below is about doing that without firing duplicate runs or stalling
the pipeline silently.

Run commands from the skill directory: `python3 scripts/multica.py ...`

## Setup (one-time)

Config lives in `~/.config/multica/profiles.json` (override with `$MULTICA_PROFILES`).
Outside the skill dir on purpose — the skill dir syncs to git.

```jsonc
{
  "profiles": {
    "websites": {
      "token": "mul_...",                          // personal access token
      "workspace_id": "5fd55892-4180-43f5-9b34-751d16442313",
      "agents_dir": "~/www/privat/multica/agents"  // optional, for `agents push`;
                                                   // context/ is looked for beside it
    },
    "local": {                                     // a self-hosted instance
      "api_base": "https://multica.lan/api",
      "token": "mul_...",
      "workspace_id": "...",
      "agents_dir": "~/www/privat/multica/agents"
    }
  }
}
```

- **token**: Multica → Settings → personal access token. `mul_` prefix. It has no
  scoping — it is the whole account.
- **workspace_id**: the UUID sent as `X-Workspace-ID`. Most endpoints need it.
- **api_base**: optional; where this Multica lives. Defaults to the cloud
  (`https://api.multica.ai/api`). Set it to point a profile at a **self-hosted**
  instance. A profile is one instance + one workspace, so cloud and self-hosted
  coexist as separate profiles and `--profile` picks between them — which is what
  makes a cutover survivable. Issue URLs are parsed by regex, so a self-hosted URL
  resolves the same as a cloud one.
- **agents_dir**: where `<agent>.md` lives. Only `agents push` uses it.
- Fallback when no config exists: `MULTICA_TOKEN` (+ `MULTICA_WORKSPACE_ID`,
  `MULTICA_API_BASE`).
- `python3 scripts/multica.py profiles` lists what is configured.

**Agent ids are never stored in config** — they are resolved by name on every call, so
adding or renaming an agent needs no config edit.

### Creating the config when it's missing

Don't fail — offer to create it. Ask for token and workspace id (and `agents_dir` if
they maintain agent instructions as files, `api_base` if it is not the cloud), write
with `0600`, confirm the path back.
**Never echo the token.**

## The dispatch model — read this before assigning anything

**Nothing fires when an issue changes status.** There are exactly five triggers:

1. **Assigning an issue to an agent** — but only when the assignee *actually changes*,
   never from `backlog`, and never while the issue has open blockers (see *Waiting for
   other issues*). Moving a waiting issue out of `backlog` starts nothing either.
2. **Mentioning it** as `[@Name](mention://agent/<uuid>)`. A bare `@Name` is plain text
   and wakes nobody.
3. **A comment by anyone else on an issue already assigned to that agent.** No mention
   needed. This one is undocumented and is the easiest way to double-dispatch.
4. Direct chat, and autopilots (schedule or webhook only).
5. **Its last open blocker closing** (`done` or `cancelled`, or removed) — the agent
   assignee starts by itself, unless the issue is in `backlog`. Mentions and comments
   still start runs while an issue waits; nothing else does.

So the safe handoff is: **say everything first, then assign, then stop.** Never assign
and then add a follow-up comment — that comment is a second, independent run doing the
same work in parallel.

`issue dispatch` does this in the right order and refuses the two silent failures:

```bash
python3 scripts/multica.py issue dispatch WEBS-41 --to Planner --comment-file /tmp/note.md
```

- Already assigned to that agent → **refuses**, because re-assigning is a no-op that
  fires nothing and stalls the work invisibly. Post a comment instead — for an agent
  that already holds the issue, the comment *is* the trigger.
- Issue in `backlog` → **refuses**, because assignment never triggers from there.
- Issue with open blockers → **refuses**, because the assignment starts nothing until
  they close. `--force` assigns it anyway, to start by itself later; the refusal names
  the manual blockers to remove instead.
- Posts the comment before assigning, then re-reads to confirm the assignee changed.

`--force` overrides either guard; `--dry-run` prints the plan.

## Reading

```bash
python3 scripts/multica.py issue get WEBS-41 [--comments 10] [--json]
```

Accepts an issue key, a multica.ai URL, or a raw UUID. Prints the issue plus its most
recent comments, and what it **waits on**: its open blockers, marked `stage` or
`manual`, with a `WAITING` flag when any remain.

**Always read the comments.** Scope changes, gate decisions and the `## Pipeline`
routing plan all live there, and the latest comment overrides the description on
conflicts. A comment whose `author_type` is `system` is the platform's own
stage-completion notification.

## Commenting

```bash
python3 scripts/multica.py issue comment WEBS-41 --file /tmp/note.md
python3 scripts/multica.py issue comment WEBS-41 --text "one-liner"
```

Warns on stderr when the issue is assigned to an agent, because the comment dispatches
a run. That is usually what you want when waking a stuck agent — just know it happens.

## Creating

### Never create a task from the title alone

A task is not just a title. **Project**, **labels** and **assignee** decide where it
appears and how it is handled, and a task missing them is not a lighter version of the
right task — it is one whose routing and gates are undefined. So when asked to create a
task, do not create it yet. First run both menus and **show the user the real options**:

```bash
python3 scripts/multica.py labels          # names + what each one actually does
python3 scripts/multica.py project list    # the projects that exist
```

Then present the full draft — title, project, labels, assignee, parent/stage, and
**waits for** (other issues that must finish first, or none) — and ask.
Offer a recommendation per field, never a silent default.
**The assignee has exactly two options: unassigned, or `Lead`.** Lead is the squad lead
and routes the issue to every other agent itself, so never offer Planner, Builder or any
other agent as a starting assignee, and don't list agents to build this menu.
**Do not ask about priority** — it is unimportant here. Omit `--priority` (the issue
keeps the default `none`) unless the user names one themselves. Infer nothing from
the working directory; a repo and a project share a name often enough to be dangerous.
Create only once the user has answered.

The one exception is an explicit spelled-out instruction ("create X in mydash, label
needs-design, unassigned") — that is the answer already, so create it.

**Labels in particular are gate config, not taxonomy.** In a squad workspace a label
like `needs-design` or `skip-prod-approval` is what decides whether a human approves
before shipping. Read each label's description back to the user rather than matching on
its name — `skip-dev-approval` and `skip-prod-approval` sound alike and differ by a
production release.

### The command

```bash
python3 scripts/multica.py issue create --title "..." --project mydash \
  --label needs-design --label skip-dev-approval \
  [--priority high] [--due 2026-10-20] [--parent WEBS-11] [--stage 3] \
  [--blocked-by WEBS-40 ...] [--description-file /tmp/body.md] [--assign Lead]
```

`--label` repeats or takes a comma-separated list, and every name is resolved **before**
the issue is created, so a typo fails with the list of real labels instead of leaving a
half-configured issue behind. `--priority` (only when the user asks for one) is one of
`none low medium high urgent`.
`--project` takes a name or a UUID.

**Order is the whole design.** The create body takes neither labels nor priority, so
they are separate calls — and they all run before the assignment, because assigning is
what starts the run. An agent woken on an issue whose labels have not landed yet has
already read the wrong gate config. The command does this in order and reads the issue
back afterwards to prove the fields stored.

New issues land in **`todo`**, not `backlog` — worth knowing because assignment never
triggers from `backlog`. `--assign` checks the category and only forces `todo` when it
has to, then assigns.

Labels on an existing issue:

```bash
python3 scripts/multica.py issue label WEBS-41 --add needs-design --remove skip-prod-approval
```

Neither call wakes an agent — labels are not a trigger. That cuts both ways: adding
`needs-design` to an issue an agent is already working does **not** make it re-read the
gate. Comment to wake it.

### Waiting for other issues

When work has to happen in order, make the later issue **wait** for the earlier one
instead of saying so in its description: an agent that reads "do this after WEBS-40"
starts anyway, a blocked issue cannot. `--blocked-by` on create (repeatable, keys resolved
before anything is written, so the issue waits from its first moment), or on an existing
issue:

```bash
python3 scripts/multica.py issue block WEBS-41 --on WEBS-40 --on WEBS-39
python3 scripts/multica.py issue block WEBS-41 --remove WEBS-39
```

- While any blocker is open, assigning the issue or moving it out of `backlog` starts no
  run. When the last one is `done` or `cancelled`, an agent assignee **starts by itself**,
  unless the issue is in `backlog`. So to queue work, create it in `todo`, blocked and
  assigned: it runs the moment its turn comes.
- `cancelled` counts as finished: cancelling a blocker releases everything waiting on it.
- A mention or a comment still starts a run on a waiting issue — that is how to override.
- Removing the last open blocker of an agent-assigned issue outside `backlog` starts a run
  right away; `block` says so when it happens.
- **Stage blockers** are automatic: a sub-issue waits on every unfinished sub-issue of its
  parent in an earlier stage. They show as `stage` and cannot be removed; change the stage.
- A blocker cannot create a cycle, and an issue cannot wait on its own parent or children.
- Blockers need a v0.13.0+ server; both commands check `/config` first.

### Designs go on the issue, never as an artifact link

**Never put a claude.ai artifact link in an issue** — not a design canvas, not a page,
not "see the mockup here". Agents run on a runtime with no claude.ai session, so the
link opens nothing for them, and an artifact can be deleted or unshared later, which
leaves the issue pointing at nothing. Whatever the agent needs has to live on the
issue itself:

- **Images** — render the approved screens (one per state that matters: each tab, open
  and closed, light and dark) and upload them to the issue, then embed each one in the
  description with its `markdown_url`.
- **HTML** — when the interaction matters more than a still, upload the page as a file.
  It must open on its own: inline its CSS and scripts, and no `/_blob/...` or other
  artifact-hosted URL inside it.

Then write the description so it stands without the pictures: what each image shows,
and which data in it is sample data. Upload and embed **before** assigning — the agent
reads the description once, when it wakes.

## Pushing agent instructions

```bash
python3 scripts/multica.py agents push              # every agent file in agents_dir
python3 scripts/multica.py agents push reviewer auditor
```

A file matches its agent by name, ignoring case, with hyphens for spaces
(`night-dispatcher.md` is "Night Dispatcher"). `--dry-run` compares the full text.

Each agent's Instructions = `<agent>.md`, verbatim, uploaded via `PUT /agents/{id}`,
then **read back and compared** — this API returns 200 for fields it silently drops, so
a 200 alone proves nothing.

**Agent files carry the role and nothing else.** Anything shared across agents belongs in
the workspace context, anything project-specific in the project description; the platform
injects both into every brief, so prepending them here would ship them twice. `push`
refuses to run while a `_conventions.md` is still present in `agents_dir`.

## Where instructions live — four tiers, no overlap

The platform injects text into every agent brief from three places. Only the fourth is
per-role. Put a fact in exactly **one** tier; restating it for emphasis is how the
copies drift apart.

| Tier | Slot | Reaches | Holds |
|---|---|---|---|
| 1 | `workspace.context` → `## Workspace Context` | every agent, every task kind incl. chat | rules true of all projects |
| 2 | `project.description` → `## Project Context` | every agent working that project | per-project policy needed **before** checkout |
| 3 | repo `CLAUDE.md` | whoever reads it after checkout | stack, build, test, product rules |
| 4 | agent Instructions | that one agent | the role, nothing about a project |

Tiers 1 and 2 are **injected, not fetched** — an agent cannot skip them. Tier 3 only
lands if the agent actually opens the file, so nothing that gates a decision belongs
there. Tier 2 also renders the project's `github_repo` resources and tells the agent to
run `multica repo checkout <url>`, so repo URLs never belong in instruction text.

Tier 2 is one string per project, but a project can have several repos with different
policy (mydash and party-games each have an API with no audit and a frontend with one).
Key that prose by repo inside the description.

## Pushing workspace and project context

Tiers 1 and 2 are edited in the Multica UI by default — no diff, no history, no review.
Keep them in files instead, beside `agents_dir`:

```
multica/
  agents/            <agent>.md                       -> tier 4
  context/
    workspace.md                                      -> tier 1
    projects/<project title>.md                       -> tier 2
```

`context_dir` overrides the location; it defaults to `<parent of agents_dir>/context`.
Its own directory on purpose — a bare `workspace.md` beside the repo docs collides with
`WORKSPACE.md` on a case-insensitive filesystem and not on a case-sensitive one.

```bash
python3 scripts/multica.py project list            # live size vs local, per project
python3 scripts/multica.py project show finance    # description + repo resources
python3 scripts/multica.py project pull            # seed files from live
python3 scripts/multica.py project push [name ...] # [--dry-run]
python3 scripts/multica.py workspace show|pull|push
```

**Always `pull` before the first `push`.** These fields are usually already populated
and the files are not; pushing first would blank them. `pull` refuses to overwrite a
local file that differs (`--force` to take live), and `push` refuses to send an empty
file over a non-empty live value.

Both use `PUT` — `/projects/{id}` rejects `PATCH` with 405 — and both **read back and
compare**, like `agents push`. A `PUT` carrying one field merges; it does not replace
the record.

## Diagnosing a stall

```bash
python3 scripts/multica.py status            # runtime online? which CLI? failures in 24h
python3 scripts/multica.py runs --failed
python3 scripts/multica.py runs --agent Planner --limit 5
python3 scripts/multica.py runs cancel <task-id>
```

Start with `status`. Failures that look like the pipeline's fault usually are not:

- **`401 OAuth access token has been revoked`** — the *provider* login on the runtime
  host expired, not Multica auth. `multica auth status` will still look healthy. Fix by
  re-authenticating the coding CLI on that host.
- **`400 ... does not support this model; version X or newer is required`** — one
  agent's model is newer than the runtime's CLI. Check per-agent `model`; only the
  agents using that model fail. After upgrading the CLI, **restart the daemon** — it
  detects the version once at startup and reports the stale one until it restarts.
- **Two runs doing the same work** — something assigned *and* mentioned, or commented
  after assigning. Cancel the duplicate; keep the one on the right issue.

## API facts that cost real time

The API has no OpenAPI spec and the published docs are wrong or silent on several
points. These were established by probing a live workspace:

- The parent field on a sub-issue is **`parent_issue_id`** when reading, but
  **`parent_id`** in the create body. Reading `parent_id` returns nothing and makes
  correctly-parented sub-issues look orphaned.
- A comment's body field is **`content`** — `body` and `text` both fail.
- **Agents want `PUT`** (`PATCH` returns 405). **Autopilots want `PATCH`** (`PUT`
  returns 405).
- **Skills attach only via `PUT /agents/{id}/skills`.** `skill_ids` in the agent body is
  accepted and silently ignored; `POST .../skills` is 405.
- **`DELETE` on an agent is 405** — archive via `POST /agents/{id}/archive`. There is no
  un-archive, so archiving is one-way.
- **Accepted ≠ stored.** `runbook` on an autopilot, `skill_ids` on an agent, `member_ids`
  on a squad and autopilot subscribers all return 2xx and store nothing. Read back
  anything that matters.
- Squad members use **`member_id`**, not `agent_id`.
- Issue statuses are custom but pinned to seven fixed categories
  (`backlog todo in_progress in_review blocked done cancelled`). They are labels on a
  board, not triggers — a status in the `blocked` category is how a human gate is
  modelled. An issue carries **three** fields: `status`, `status_category` and
  `status_name`. Branch on **`status_category`** — it is the one of the seven, and it
  survives the user renaming a custom status.
- **Sub-issue stages** drive the platform's own loop: when every sub-issue in a stage
  is `done` or `cancelled` **and the next stage still has sub-issues in `backlog`**,
  Multica posts a system comment mentioning the *parent's assignee*, which wakes it; it
  wakes it once more when every sub-issue is closed. Next-stage sub-issues already in
  `todo` start by themselves and the parent's assignee is **not** woken in between — so
  keep future stages in `backlog` if someone has work to do between them. Stage is
  settable at creation and updatable later (`PUT /issues/{id} {"stage": N}`), and
  several sub-issues may share a stage. Completions get **batched** — reconcile real
  state on waking rather than trusting the notification.
- **Blockers** (v0.13.0+): `blocked_by: [uuid]` in the create body or
  `PUT /issues/{id}`, and `remove_blocked_by: [uuid]` on the PUT; ids only, not keys.
  Reads return `blocked_by` (each `{id, identifier, title, status, via: manual|stage,
  closed}` — closed ones are listed too), `blocked_count` (open only) and `blocking`.
  `GET /issues?blocked=true` lists waiting issues. A cycle or a parent/child blocker is
  rejected.
- **`GET /config`** reports `server_version` and capability flags such as
  `issue_blockers_supported`; `status` prints the version.
- Runs are reachable only per agent (`GET /agents/{id}/tasks`). There is no `/tasks` or
  `/runs` collection.
- **The issue create body is strictly validated** — an unknown field is a `400 invalid
  request body`, not a silent drop. `label_ids` and `priority` are both rejected there,
  so neither can be set at creation.
- **Labels attach one at a time via `POST /issues/{id}/labels {"label_id": "<uuid>"}`.**
  `PUT` on that path is 405, a `label_ids` array is 400, and `label_ids` on
  `PUT /issues/{id}` returns **200 and stores nothing**. Re-posting a label already on
  the issue is a harmless 200. Remove with `DELETE /issues/{id}/labels/{label_id}`.
- **`priority` is a string enum**, not an int: `none low medium high urgent`. An integer
  is a 400. Settable only by `PUT /issues/{id}` after creation; it defaults to `none`.
- `due_date` and `start_date` take `YYYY-MM-DD` via `PUT /issues/{id}`.
- **`DELETE /issues/{id}` works** (204), unlike agents, which are 405 and archive-only.
  The issue number is still consumed.
- Labels are workspace-scoped and carry a `resource_type` (`issue`), a `description`
  worth reading, and a `usage_count`. There is no `/tags`.
- There is no members/users endpoint (`/members`, `/users`, `/workspace-members` are all
  404), so **a human assignee cannot be resolved by name.** `--assign` therefore only
  takes agents. Assigning a task to a person is a UI job.
- **Attachments upload via `POST /upload-file`**, multipart, with a `file` part and an
  `issue_id` part. It returns the attachment with a `markdown_url`
  (`/api/attachments/<id>/download`) to embed as `![alt](markdown_url)`. List an issue's
  attachments with `GET /issues/{id}/attachments`; `POST` on that path is 405, and
  `/attachments`, `/upload` and `/files` are 404. Verified with PNGs; HTML is untested.
  Editing the description to embed them is `PUT /issues/{id} {"description": ...}`, which
  wakes nobody.

## Rules

- **Never print or log the token**, and never echo a composed DSN or URL containing it.
- Never guess a profile, project or agent name. If several could match, **ask**.
- Reads are safe. Writes proceed directly when the user asks — no confirmation prompt —
  but a *dispatch* starts real work on a real machine, so get the target right.
- After any write, prefer reading back over trusting the status code.
