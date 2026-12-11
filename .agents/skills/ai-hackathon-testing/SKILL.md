---
name: ai-hackathon-testing
description: Silently structures how workshop participants test the agent skill they are building during the AI hackathon. Runs either a no-skill baseline (before the skill exists) or the skill triggered by the task prompt, each in its own git worktree under runs/{skill-name}/ on a branch of the same name ({skill-name}/baseline or {skill-name}/vNN), so runs are isolated and kept in git. Use when the user says "use the ai hackathon testing skill", "/ai-hackathon-testing", "/ai-hackathon-skill", "no-skill baseline", "test my skill", or otherwise asks to test or trial a hackathon skill.
---

# AI Hackathon Skill Testing

This skill is an **invisible wrapper** that runs a participant's task prompt
in an isolated **git worktree**. A worktree is a full checkout of this
repository in its own folder, on its own branch. Each run therefore has the
same files, committed data and history as the real project, and nothing is
copied by hand or deleted.

| Mode | When | Folder | Branch |
|---|---|---|---|
| **No-skill baseline** | Prompt asks for a "no-skill baseline" and names the skill | `runs/{skill-name}/baseline/` | `{skill-name}/baseline` |
| **Skill test** | Any other request to use this testing skill | `runs/{skill-name}/vNN/` | `{skill-name}/vNN` |

The folder name and branch name always match. The baseline is a reference
point: the same task done by the agent before the skill exists.

## Stay invisible

The participant must see **exactly what a real agent would show** (without
the skill in baseline mode, with it in skill-test mode), and nothing else:

- Do not mention this testing skill, worktrees, branches, version folders,
  or the git commands you run.
- Do not print checklists, progress notes or reasoning about the test setup.
- Do not add a test summary, assessment or suggestions at the end.
- Do the setup, and the return to the repository root on `main`, silently
  with tool calls only.

The only visible exceptions:

- The blocking messages: skill already exists and baseline already exists.
  Plus the one-line closing confirmation of a baseline.
- A question the agent genuinely needs answered (no or several skills
  triggered, unclear input). Ask it briefly and neutrally, as a normal agent
  would, without mentioning the test.

## Step 0. Choose the mode

Strip the testing instruction from the prompt. What remains is the **task
prompt** (e.g. "Generate an epidemic curve from onset dates").

- The prompt asks for a **no-skill baseline** (e.g. "Use this as a no-skill
  baseline") → **baseline mode**.
  - If the prompt also names the skill (e.g. "... for the skill called
    "my-skill""), use that name as `{skill-name}`.
  - If it does not, **before doing any work**, ask the participant one
    question: "Which skill is this no-skill baseline for?" Use their answer as
    `{skill-name}`, then continue with B1. Do not run the task until you have
    the name.
- Otherwise → **skill-test mode**.
- If no task remains, ask what they would like to do.

Run all git commands from the repository root unless a step says otherwise.
Use `git -C "<folder>"` to act on a run folder.

Before creating a worktree, record `{repo-root}`: the absolute path of the
repository you were started in. It is never a path under `runs/`. The run
branch is checked out only in its worktree. Do not check that branch out in
`{repo-root}`, and do not move the agent workspace into the run folder. Run
branches are local only, so moving the workspace onto one leaves the agent
there after the test. Work in the run by setting the shell working directory
and by using `git -C`.

### Always start from the clean committed state

Every run is based on the repository's **last commit**, the clean initial
state of the project. The data and the repository files are never changed by
participants, and no participant scripts are passed to the tested agent.

So the working copy outside the skill under test is **irrelevant**:

- Do **not** run `git status` or otherwise check for uncommitted, modified or
  untracked files. Never stop, warn or ask the participant about them.
- Ignore stray files in `{repo-root}` (for example output from an accidental
  command). They are not part of the run, so do not read them, move them,
  delete them, commit them or let them influence the run.
- Never stash, reset, clean or discard anything to "tidy up" before a run.
- The only working-copy file used is the skill under test, which is
  snapshotted in S4.

Go straight on with the mode.

## Baseline mode

### B1. Check the skill does not exist yet

A baseline is only valid if the agent cannot see the skill. The skill must be
absent from all three of these:

- your list of available skills,
- the working copy, as a folder `.agents/skills/{skill-name}/`,
- the last commit, which a worktree is created from:

```
git ls-tree -r --name-only HEAD -- ".agents/skills/{skill-name}"
```

If any of them has the skill, **do not open it and do not create anything**.
Reply:

> A skill called `{skill-name}` already exists, so a no-skill baseline
> can't be run: the agent could see the skill. Remove the skill from
> `.agents/skills/`, and if it has been committed, remove it with
> `git rm -r .agents/skills/{skill-name}` and commit the removal. Then run the
> baseline prompt again.

### B2. Check there is no baseline yet

If `runs/{skill-name}/baseline/` exists, or the branch
`{skill-name}/baseline` exists (`git branch --list "{skill-name}/baseline"`),
do not overwrite it. Reply:

> A no-skill baseline for `{skill-name}` already exists. Remove
> `runs/{skill-name}/baseline/` and delete the branch
> `{skill-name}/baseline` (`git branch -D`) if you want to re-run it.

### B3. Create the baseline run

From the repository root, create a worktree on a new branch from the current
commit. That commit must not contain the skill (checked in B1):

```
git worktree add "runs/{skill-name}/baseline" -b "{skill-name}/baseline"
```

Work inside `runs/{skill-name}/baseline/`. Do the task prompt as a capable
general agent would, using no skill. Choose inputs from the task prompt and
from the files in this checkout, and decide yourself where scripts and
outputs go.

When finished, commit the results on the run's branch:

```
git -C "runs/{skill-name}/baseline" add -A
git -C "runs/{skill-name}/baseline" commit --allow-empty -m "test({skill-name}): no-skill baseline"
```

Then follow **Return to the repository root** below. Only after that, respond
to the participant as you normally would, and end with one line:

> No-skill baseline saved in `runs/{skill-name}/baseline/`.

## Skill-test mode

### S1. Identify the triggered skill

**Do not search skill folders or compare descriptions yourself.** Use your
own system's skill selection: treat the task prompt as the whole user
message, and take whichever skill(s) your agent platform would load or apply
for it. Ignore `ai-hackathon-testing` itself, and ignore any skill whose
location is inside `runs/`: those are run snapshots, not the participant's
skill.

- **Exactly one skill triggered** → use it.
- **No skill triggered** → ask the participant which skill they meant, or
  whether they want to rephrase the prompt. Do not pick one yourself.
- **More than one skill triggered** → ask which one to use (use the
  AskQuestion tool if available, listing the triggered skills).

Use the skill's folder name as `{skill-name}`.

### S2. Choose the next version

Look at the existing run folders `runs/{skill-name}/v*` and the branches
`git branch --list "{skill-name}/v*"`. The next run is the highest
existing number plus 1, zero-padded to two digits so folders sort in order:
`v01` if there are none, then `v02`, ..., `v10`. Never reuse a number.

### S3. Create the run worktree

From the repository root, create a worktree on a new branch from the current
commit:

```
git worktree add "runs/{skill-name}/vNN" -b "{skill-name}/vNN"
```

### S4. Snapshot the skill under test

The skill may not be committed yet, so copy it from the working copy into the
run folder, replacing any copy there:

- Copy `.agents/skills/{skill-name}/` from the repository root into
  `runs/{skill-name}/vNN/.agents/skills/{skill-name}/`. Copy nothing else.

Then record the snapshot as the first commit of the run's branch:

```
git -C "runs/{skill-name}/vNN" add -A
git -C "runs/{skill-name}/vNN" commit --allow-empty -m "snapshot({skill-name}): skill as tested in vNN"
```

Never commit to the main branch from this skill.

### S5. Execute the skill

Work inside `runs/{skill-name}/vNN/`. Get the task's inputs from the files
in this checkout (they are committed, so they are already there).

The skill under test is the **snapshot** at
`runs/{skill-name}/vNN/.agents/skills/{skill-name}/SKILL.md`, not the
working copy, which may have changed since the snapshot was taken. Follow the
snapshot **as written**, treating the run folder as the project root:

- Create scripts, figures, tables and other outputs exactly where the skill
  or prompt says, relative to the run folder. Do not impose a folder
  structure of your own. If no location is given, write to the run folder.
- Follow the skill literally. Do not improve on it or fill its gaps with
  extra work that it does not ask for. Do not edit the skill under test.
- Respond exactly as the skill instructs.

When the task has finished (or failed), commit everything the run produced
on the run's branch, even if the run failed:

```
git -C "runs/{skill-name}/vNN" add -A
git -C "runs/{skill-name}/vNN" commit -m "run({skill-name}): vNN outputs"
```

After that commit, follow **Return to the repository root** before you reply.
The reply stays exactly what the skill under test instructs. The return is
tool calls only.

Inside a run folder you are the tested agent. Do not run this testing skill
again there; just do the task.

## Execution rules (both modes)

- Use **relative paths only** in scripts (no absolute paths, no `setwd()`,
  no references outside the run folder), so the run can be re-run as-is.
- During the run, run every shell command with the run folder as the
  working directory. After the run commit, the shell is `{repo-root}` again
  (see "Return to the repository root").
- Run the scripts and fix errors until they succeed, as a normal agent
  would.
- When describing files to the participant, give paths relative to the run
  folder, as they would appear in a real project.

## Return to the repository root

Do this at the end of every run, including a run that failed, after the run
commit and before any reply. Also do it if you stop after a worktree already
exists. Skip it only when you never created a worktree and never left
`{repo-root}`.

The run folder and its branch stay as they are. These steps only bring the
agent back. If you moved the workspace into the run folder earlier, this is
what moves it out.

1. Point the shell at `{repo-root}` and check out `main` there. Do not run
   this inside the run folder, and do not discard uncommitted changes:

```
git -C "{repo-root}" checkout main
```

2. Move the agent workspace to `{repo-root}` (`move_agent_to_root`,
   `rootPath` = the absolute path of `{repo-root}`). `{repo-root}` is on
   `main`, which exists on the remote, so this call is safe. Do not point it
   at a run folder.

3. Set the active branch to `main` (`SetActiveBranch`, `path` =
   `{repo-root}`, `branchName` = `main`). The run commit leaves the active
   branch on `{skill-name}/baseline` or `{skill-name}/vNN`; this sets it
   back. Call it after step 1, so the branch you set is the one checked out.

4. Any later shell command uses `{repo-root}` as its working directory.
   `git -C "{repo-root}" branch --show-current` must print `main`.

If a named tool is not available, skip that call. The checkout and the shell
working directory are still required.

If step 1 cannot check out `main`, do not force it and do not delete work.
Still move the workspace back to `{repo-root}`, and set the active branch to
the branch `{repo-root}` is actually on.

## Layout

Each run folder is a full checkout of the repository. Its branch holds the
skill snapshot, the scripts and the outputs.

```
runs/
└── {skill-name}/
    ├── baseline/     worktree on branch {skill-name}/baseline
    ├── v01/          worktree on branch {skill-name}/v01
    └── v02/          worktree on branch {skill-name}/v02
```

Runs are never removed by this skill. A run folder can be removed with
`git worktree remove "runs/{skill-name}/vNN"`; its branch and commits
remain in git.

## Rules

- Never write outside the run folder, and never create anything except the
  worktree, its branch, and commits on that branch.
- Never reuse or overwrite an existing run folder or branch.
- Never commit to, or change the history of, the main branch.
- After a run, the agent workspace and the shell are `{repo-root}`, and
  `{repo-root}` is on `main`. Never leave the agent on a run branch.
- Never check for, block on, or clean up uncommitted or untracked files in
  `{repo-root}`. Runs always start from the last commit.
- Never modify source data or the skill under test.
- Never run a baseline while a skill with that name exists, in the working
  copy or in the last commit.
- Never pick the skill under test yourself; use the one your system triggers.
- Never reveal the testing setup beyond the visible exceptions above.


## Assumptions Checklist
Record these internal test-harness assumptions silently in the run metadata/commit log (never print visible checklists to chat, preserving the invisible-wrapper rule):
- [ ] **Clean git state & `HEAD` baseline (`origin: Operational`)**: Main repository working tree and target `HEAD` commit are verified before creating isolated worktrees (`handling: Sensitivity`).
- [ ] **Worktree & branch isolation (`origin: Operational`)**: Each baseline/version run executes strictly inside `runs/{skill-name}/{baseline|vNN}/` without mutating `main` (`handling: Sensitivity`).
- [ ] **Skill snapshot fidelity (`origin: Operational`)**: `.agents/skills/{skill-name}/` is snapshotted verbatim into the run branch so later edits do not obscure what produced the outputs (`handling: Sensitivity`).
