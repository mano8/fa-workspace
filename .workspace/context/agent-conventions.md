# Agent Conventions

Canonical owner of the commit, branch and pull-request conventions every
agent follows in every repository of this workspace, and of the agent-facing
pointers to the context owners the root bootstrap does not list. The root
`CLAUDE.md` imports this file, so Claude loads it natively with the
bootstrap in a session started at the workspace root. A session started
inside a child repository loads it only after the human approves that
project's external `CLAUDE.md` imports in the client.

Workspace invariant: [`CFG-SINGLE-WORKSPACE-OWNER`](../architecture.md#cfg-single-workspace-owner)
— no child repository or agent-specific directory may keep a competing copy.

## Commit conventions

- Never add a `Co-Authored-By` trailer to a commit. Commits are authored
  under the human's identity alone.
- Never put a Claude, Claude Code, Anthropic or model reference (no
  "Generated with Claude Code" footer, no model name) in a pull request's
  title or body.
- Never commit on, push to, or open a pull request from `main`. If the
  current branch has commits ahead of `main`, keep using it; otherwise
  create a new branch from `main`.

## GitHub access

Agents hold no GitHub token. Every authorized push, pull request, issue or
GitHub read that needs authentication goes through the `m8-gh-broker`
(`~/m8-gh-broker/README.md`):

- push a branch with `m8-push [branch] [--force-with-lease]` — never
  `git push`;
- run pull-request, issue, run, release-read and repository commands with
  `m8-gh pr|issue|run|release|repo ... --repo OWNER/REPO`, passing every
  body on stdin (`--body-file -`) — never plain `gh`;
- read the API with `m8-gh api <path>` (GET only).

Never run `gh auth`, read or export a token, look for one in files,
transcripts or process environments, or work around a broker refusal.
Releasing, and merging anything but a Dependabot pull request under
[Dependabot merges](#dependabot-merges), stay human. Public repositories
fetch anonymously with plain `git fetch`.

## Dependabot merges

The human owner grants agents a standing authorization (2026-12-13) to
merge a pull request opened by `dependabot[bot]`, with
`m8-gh pr merge N --repo OWNER/REPO`, only when every condition below holds
and is shown by evidence. Any doubt means do not merge: post the findings
as a pull-request comment and leave the merge to the human.

1. **An update type the agent may merge.** Judge each dependency of the
   update on its own; a grouped update merges only when all of them pass.

   | Update | Agent may merge |
   | --- | --- |
   | GitHub Actions | any bump, majors and SHA-only bumps included |
   | Dev dependency (`direct:development`) | any bump, majors included |
   | Base image (`docker`, `docker_compose`) | never: the [debian patch layer](debian-patch-layer.md) rule keeps these human |
   | Production or transitive dependency | patch or minor only |

   For an update with no Dependabot `update-type`, such as a requirement
   floor, a range or a lockfile-only transitive update, the broker works out
   the bump from two sources: the old and new versions in the diff, and the
   "from A to B" statements in the GitHub-signed commit message. The worse
   of the two wins. A minor bump in `0.x` counts as major, and so does a
   patch bump in `0.0.x`. If neither source pairs the versions, the bump is
   unknown and stays human, as do production majors. Do not ask Dependabot to split, regroup or
   retarget an update to get around this. Comment the findings and leave
   it open.
2. **The broker's gates pass.** Run `m8-gh pr merge N --repo OWNER/REPO
   --dry-run` first. The broker refuses the merge unless:
   - the author and every commit are GitHub-signed Dependabot commits;
   - every dependency passes the rule in step 1;
   - every check on the head passed;
   - the pull request is cleanly mergeable.

   Never retry around a refusal, push to a `dependabot/*` branch, approve
   on the human's behalf or touch branch protection. To refresh a stale
   branch, comment `@dependabot rebase`.

   A major bump to CI or dev tooling is allowed because it cannot change
   shipped code. It is still checked, against these two gaps:
   - **An action that pull-request CI never runs.** For example, it is used
     only in release, tag, schedule or publish workflows. Pull-request CI
     passing proves nothing about it. Confirm from its release notes that
     every input, output and default the workflow uses is unchanged.
     Otherwise leave it.
   - **A build-toolchain dev dependency.** For example a framework, bundler
     or compiler that produces the shipped output, such as `astro` or
     `vite`. Confirm that the build ran in CI and that the built output's
     public surface is unchanged.
3. **Compatible with the current codebase.**
   - Read the release notes and changelog for every version skipped,
     including each package of a grouped update. Look for breaking changes,
     removals, deprecations and changed defaults.
   - Search the repository for every use of what changed.
   - Check out the pull-request head and run the repository's own test,
     lint and type-check commands on it, not only CI.
4. **Compatible with the compose stacks.** The bumped dependency, image or
   action may also be pinned in compose stacks, env templates, Dockerfiles,
   lockfiles, compatibility matrices or the workspace version matrix. Check
   it against the [dependency cascade](dependency-cascade.md), the
   [version sources](version-sources.md) and the
   [debian patch layer](debian-patch-layer.md) base-digest rule. Every
   touchpoint must already agree with the new version.
5. **No gaps.** If the bump needs any change outside its own diff, it is a
   gap: a matching pin, a constraint range, a `COMPAT_MATRIX` row, a
   cascade step, a code or config migration. Do not merge. Open an issue
   or a follow-up pull request and leave the Dependabot pull request open.
6. **No security issue.**
   - The new version has no known advisory and is not yanked.
   - It comes from the same upstream owner, so no renamed or transferred
     package or action.
   - It adds no new install or post-install scripts, network access or
     workflow permissions.
   - A GitHub Actions bump keeps the repository's pinning convention (full
     commit SHA where the repository pins by SHA).
   - Any change under `.github/workflows/` is read line by line.
7. **Evidence before the merge.** Post one pull-request comment through
   `m8-gh pr comment N --repo OWNER/REPO --body-file -` that lists:
   - the versions;
   - each dependency's type and bump, and where the bump came from:
     Dependabot's `update-type` or the diff;
   - the release notes reviewed;
   - the commands run and their results;
   - the touchpoints checked;
   - the security checks.

   Then merge.

This authorization covers Dependabot merges only. It never covers a
release, another author's pull request or a merge the broker refuses.

## Other context owners

- Per-repository version-source mechanism and one read command per
  mechanism: [version sources](version-sources.md).
- Release-cascade order and touchpoints from `auth-sdk-m8` / `fastapi-m8`:
  [dependency cascade](dependency-cascade.md).
- Object-storage backend contract, default and validated fallback:
  [object storage](object-storage.md).
- Debian patch-layer form of the six service images and the base-digest
  rule: [debian patch layer](debian-patch-layer.md).
- The full ownership index: [workspace README](../README.md).

## Does not own

Authorization for a commit, push or pull request belongs to the
[agent-context contract](../contracts/agent-context-w2a.contract.md) (W2a).
These conventions shape an authorized git operation; they never authorize
one. The single exception is the standing
[Dependabot merges](#dependabot-merges) authorization above. It is a merge,
which the contract does not govern, and it never authorizes a commit, push
or pull request.
