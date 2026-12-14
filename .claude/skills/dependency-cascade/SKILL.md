---
name: dependency-cascade
description: Drive a release cascade that starts at auth-sdk-m8, fastapi-m8 or fa-auth-m8 through the consumer services, every compose stack, env templates and READMEs, the astro plugins in their layers (astro-ui-m8, astro-auth-m8, the sibling plugins, then fa-ui-m8), and the workspace version matrix. Use when the user bumps or releases auth-sdk-m8, fastapi-m8 or fa-auth-m8, asks to "cascade", "repin compose stacks", "repin the plugins", "propagate a version", or to update compat matrices after a platform release. Arguments are the root package and target version, e.g. `auth-sdk-m8 3.3.0` or `fa-auth-m8 2.4.0`.
---

# Dependency cascade

The graph, the touchpoints per repository, the phase order and the rules are
owned by `.workspace/context/dependency-cascade.md`. Read it in full first; this
skill is only the procedure for walking it. Do not restate or fork its tables.
If the fleet disagrees with that file, stop and propose a fix to the file
before continuing.

Also read `.workspace/context/version-sources.md` (published state and the read
command per mechanism) and `.workspace/context/env.md` (env-file rules).

## Authority

Nothing in this skill, the cascade doc or a plan authorizes a change. Every
child repository is separately owned. Before the first write in **each**
repository, obtain from the user, for that repository:

1. the branch to use (never `main`; do not create or switch branches unless
   told to);
2. the delivery choice: edit only, commit, commit + push, or also a PR
   description;
3. whether a release is authorized, or whether you stop at the merged PR.

Authorization for one repository does not carry to the next. Ask per
repository at the point its phase starts, not all up front, unless the user
volunteers a standing answer for a named set.

Commits: no `Co-Authored-By` trailer and no tool/model reference. PR
descriptions: a fenced `markdown` block with no tool/model reference.

## Procedure

### 0. Plan

1. Parse the root package and target version from the arguments; ask if
   either is missing. The root sets where the walk starts:
   - `auth-sdk-m8` or `fastapi-m8`: Phase 1 or 2, then every later phase.
   - `fa-auth-m8`: its release is Phase 3 itself, so the walk starts at
     Phase 5 (the stacks that pin it), then Phases 6 and 7.
   - `astro-ui-m8`: Phase 6 from its first layer, then Phase 7.
2. Load the workspace tool profile without printing values, then run the
   checker to get the work list:

   ```bash
   source scripts/import-workspace-env.sh <local|devcontainer>
   "$M8_PYTHON" scripts/cascade/check_cascade.py                        # current drift
   "$M8_PYTHON" scripts/cascade/check_cascade.py --set <package>=<version>  # planned bump
   ```

   Report pre-existing drift (the first run) separately from what the bump
   causes, and ask whether to fold it into the cascade.
3. Run the env diff between the root's published tag and the target ref
   (`WORKTREE` for the checkout):

   ```bash
   "$M8_PYTHON" scripts/cascade/check_cascade.py --env-diff <package> v<published> <to-ref>
   ```

   For an `auth-sdk-m8` cascade, run it for `fastapi-m8` too once Phase 2 has
   a candidate ref.

   A non-empty diff activates Phase 4 inside every later phase. A
   `fa-auth-m8` root has no `--env-diff`: compare every stack's `auth.env*`
   template with the issuer's settings at the new tag by key name instead
   (the doc's rule 6), and carry the release's own env changes (for example
   a newly mandatory key) into Phase 5.
4. For each repository in the graph, read its version with the documented
   command and its published state from `version-sources.md`, then decide
   *ride* or *new version* and the bump level using the doc's rules.
5. Write the plan as a ledger at
   `.workspace/plans/stack/todo/<YYYY-MM-DD>-<package>-<version>-cascade.md`
   (gitignored), in the format every plan there uses: a `## Todolist` with
   one checkbox step per repository, in phase order. Each step has a
   condensed title, its phase and decision (*ride* or *new version*, bump
   level), branch, authorization received, PR, the published evidence to
   read back, and the model and effort to use:

   ```markdown
   * [ ] **`<repo>-release-<x-y-z>`** — `<repo>`, Phase <n>: new version <x.y.z> (<bump>).
     * _Branch:_ `<branch>` · _Authorization:_ <what the user granted> · _PR / issue:_ #<n>
     * _Output & acceptance:_ <tag, registry digest, in-image `__version__`>. _Status in the ledger:_ <status>.
     * _Model:_ Claude Sonnet 5.5 · _Effort:_ Low — **human-authorized publish**
   ```

   - States: `[ ]` open, `[~]` partly done, `[x]` done or superseded, `[!]`
     blocked.
   - A step no commit delivers (an operator-local repin such as
     `rpi_server/`) says `_Model:_ none — human operator action`.
   - The last step is the close-out (*Close* below).

   Show the ledger to the user and wait for approval. The ledger is how a
   cascade that waits days on CI and registries resumes in a later session.
   After every gate, update the step from evidence: tick its box and fill its
   PR and published evidence.

### 1–7. Phases

Walk the doc's phases in order. For each repository in a phase:

1. Ask for that repository's authorization (see *Authority*).
2. Read the repository's own `CLAUDE.md` / `REPOSITORY_CONTEXT.md`; its rules
   apply inside it (for example `fa-auth-m8`'s three-file version alignment).
3. Apply exactly the touchpoints the doc lists for that phase, plus Phase 4's
   env steps for the keys the env diff reported.
4. Run the repository's own quality gate (the `testing` and `commit` task
   policies name the order); do not commit on a failing required check.
5. Deliver only as far as authorized. Record the result in the ledger.

Within a phase, independent repositories may be done one after another in
this session. Do not delegate mutating edits to subagents: each repository
needs the user's answer at its own gate. A read-only search agent is fine for
locating touchpoints the checker cannot see.

Phase 6 is not one phase-wide step. Walk the doc's plugin layers in order
(`astro-ui-m8`, `astro-auth-m8`, the three sibling plugins, `fa-ui-m8/app`),
and treat each layer as its own gate:
- A layer's floors name only releases that the layer above has published and
  that you have read back.
- Prepare the next layer locally while you wait if you like, but do not push
  it before that read-back.
- `astro-auth-m8` releases in every cascade that publishes `fa-auth-m8`,
  because its tested version moves. That is a metadata-only patch if nothing
  else changes. A plan may schedule a second, behavioural `astro-auth-m8`
  release later; the cascade release does not wait for it.

### Gates

At each phase's gate, **stop**. Tell the user what must happen outside the
session (merge, tag, publish workflow) and what evidence you will read back.

The GitHub broker refuses `pr merge`, `pr review` and `release create`
(`~/m8-gh-broker/README.md`), so even with the user's authorization:
- a review is a PR comment (`m8-gh pr comment`, body on stdin);
- merge, tag and release are done by the human.
Never work around a refusal.
Resume only when the user says the release is out, then verify it yourself
(registry read-back, pulled image `__version__`, npm `dist-tags.latest`) before
pinning it anywhere. Never pin an unpublished version.

After each release is read back, update its row in
`.workspace/context/version-sources.md` from that evidence, in the same
session. Do not save the rows for Phase 7: the human asked on 2026-12-14
that the workspace version matrix follow every new release. The workspace
change still needs its own authorization. Phase 7 then only checks that
the matrix is complete.

### Env sync (Phase 4)

For every key in the env diff and every inheritor in the doc's inheritance
table: code, repository `.env.example`, every compose-stack env template,
compose `README.md`, repository `README.md`. Placeholders are `changethis`.
Never open a real env file (`.env`, `*.env`, `.env.local`); list the
operator-local files that need the key instead.

### Close

1. Phase 7: check that `version-sources.md` has a row for every release of
   the cascade, each written from read-back evidence only (see *Gates*).
2. Pull each touched repository's `main` (ask first if a checkout has local
   changes), then re-run the checker with no `--set`: every working tree now
   carries its new version. The cascade is closed when it reports nothing;
   otherwise list what remains and why. Then check by hand the free-text
   version statements the checker cannot see (the doc names them).
3. List operator-local follow-ups (e.g. `rpi_server/` repins, real env keys)
   that no commit delivers.
4. Tick the ledger's close-out step with the checker's clean run. The human
   moves the ledger to `.workspace/plans/stack/done/`.
