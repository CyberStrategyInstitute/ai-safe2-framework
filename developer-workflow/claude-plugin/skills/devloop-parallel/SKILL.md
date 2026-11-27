---
name: devloop-parallel
description: Use when there are two or more independent tasks or plan slices (separate failing tests, separate subsystems, a backlog of fixes) that can run concurrently. Routes each to an isolated git worktree and a right-sized subagent; the main session stays the router.
version: 1.0.0
sources: obra/superpowers using-git-worktrees, dispatching-parallel-agents, subagent-driven-development (MIT), see library/sources.lock.json
---

# Router plus isolated workers

The main session holds the goal and the plan. Workers do the research and the
code in their own context and their own checkout. Shared-directory parallel
editing is not isolation.

## Decide if work is parallel

Parallel only when tasks touch disjoint files, share no unmerged state, and can
be verified alone. Otherwise run them sequentially. When unsure, run them
sequentially.

## Set up isolation

```bash
git fetch origin
git worktree add ../wt-<slug> -b <branch-slug> origin/<default-branch>
cd ../wt-<slug> && <install deps> && <run baseline tests>
```

Record the baseline test result before changes. A worktree that starts red is
reported, not "fixed" in passing.

## Dispatch

Give each worker a self-contained brief:

- goal and done-when line, files in scope, and files that are off limits
- the first test to write and the verify command
- a model sized to the task: small or fast models for mechanical edits,
  docs, and searches; the strongest model for security, payments, and design
- a return format: summary, `git diff --stat`, commands run with exit codes

Keep each worker's output out of the router context. Ask for summaries,
not logs.

## Integrate

For each returned worker: read the diff, run its verify command yourself
(`devloop-verify`), then review (`devloop-review`). Merge slices in plan
order. Rerun the full suite after each merge.

## Stop conditions

- At most ~5 concurrent workers. Beyond that, review becomes the bottleneck.
- A worker that fails twice on the same slice comes back to the router for
  re-planning. Do not retry blindly.
- Done when all slices are merged on the integration branch, the full suite is
  green, and the worktrees are removed (`git worktree remove ../wt-<slug>`).

## Red flags

- Two workers editing the same file.
- Accepting "done" from a worker without running its tests.
- The router reading full worker logs and filling its own context.

## Limits

Workers never push to shared branches, never merge, and never change CI or
policy files unless that is their assigned slice. Ask the user before
creating more than one PR per slice stack.
