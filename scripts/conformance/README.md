# Cross-repository authorization conformance harness

Workspace-owned (`fa-workspace`) realisation of the Phase 5 controller bullet
**“Run local-package matrix in dependency order and prove issuer/consumer parity
for all valid and invalid claim combinations, including the
concurrent-login-during-downgrade generation race and the durable-outbox
propagation.”**

Canonical verification owner:
[`50-verification-conformance.md`](../../.workspace/plans/stack/todo/auth-role-superuser-consistency/50-verification-conformance.md)
§6 *Cross-repository integration* (`TEST-CROSS-01`), driven by the SDK-owned
checksum-verified fixture matrix (`FIXTURE-01`).

## What it proves

1. **Local-package matrix (dependency order).** `auth_sdk_m8` → `fastapi_m8` →
   `fa-auth-m8`/examples resolve at the intended versions (SDK `3.3.0`, fastapi
   `4.7.0`, issuer `2.4.0`), each import is *version-identical* to the
   in-workspace source of truth, and each declared dependency floor admits the
   installed platform version. A shadowing copy at a different version, a
   drifted version, or an excluding floor fails closed.

   The identity check originally demanded the import resolve to the workspace
   checkout. That premise held only while the platform packages were
   unpublished; both are released now, so a published, version-identical copy
   from the index — what a clean runner installs — is an equally valid
   resolution. The declared matrix is kept honest by
   `tests/test_local_package_matrix.py`, which reads each expected version from
   the repository that declares it rather than from a repeated literal.
2. **Issuer/consumer parity.** For every role/flag row, every current/required
   role pair, and every canonical signed JWT (valid **and** invalid), the
   issuer decision (the SDK predicate the issuer applies before signing) and the
   consumer decision (a real `fastapi_m8` guard over a token the consumer
   validated through the SDK `TokenValidator`) agree, and agree with the
   fixture’s canonical expectation. Inconsistent claim pairs are rejected
   identically on both sides.
3. **Concurrent-login-during-downgrade generation race.** At the consumer seam,
   a session minted against a superseded `auth_generation` is never served, in
   either interleaving; a fresh session at the new generation is.
4. **Durable-outbox propagation.** The `<` / `==` / `>` generation watermark
   rule with durable `event_id` dedup (v2) and conservative eviction (v1) is
   applied as the outbox delivers events to the consumer.
5. **API-key principal conformance (§3.12).** For every fixture
   role/flag/access-mode pair the issuer-local principal (the SDK principal
   fa-auth builds from its DB read) and the remote principal (an introspection
   reply parsed by the **real** `fastapi_m8` introspection client) reach
   **identical** post-admission decisions, delegating to the single canonical
   `has_api_key_capability`; the intentional admission asymmetry (no audience ⇒
   remote inactive) holds. It also proves, against the shipped client:
   `429` quota relay preserving `Retry-After`; a `writer→reader` downgrade
   denies the next remote request (no positive caching — two requests, two
   introspections); introspection outage / malformed / unknown-schema /
   audience-mismatch all fail closed (`503`) with no fallback to bare key
   validity; every inactive cause is externally indistinguishable (one generic
   denial); the capability ceiling (`require_api_key_role` above `WRITER`
   raises — no admin/superuser API-key dependency exists, a dual-evidence
   superuser owner is still capped at writer); and the static route audit flags
   a capability route wired to the bare key dependency.

6. **Reparto declared contract vs served surface (§13.2a).** Every method+path
   pair `astro-reparto-m8`'s `src/runtime/compatibility.ts` declares is served
   by `reparto-docente-m8`, and the two agree on the contract version. The
   plugin's `REPARTO_CONTRACT_VERSION` is read as a plain string or as a
   template literal whose every `${NAME}` is a string constant of the same file
   (the form since 2026-08-16); anything else fails closed. The
   withdrawn item `DELETE` on teaching activities and group-subject cells is
   absent from **both** sides and the §20.12 `retire` action present on both —
   a named regression, because the plugin declared and called those two
   `DELETE`s for two releases while a version-only comparison reported the seam
   as aligned (`S2-08`/`S2-09` in
   [`2026-08-10-stage2-fa-ui-gap-audit.md`](../../.workspace/plans/docentes/analysis/2026-08-10-stage2-fa-ui-gap-audit.md)).

   The served side is `reparto-docente-m8/docs/served-api-surface.json`, the
   service's own tracked artifact generated from `app.openapi()` and gated
   against drift inside that repository by `tests/test_served_api_surface.py`.
   A snapshot is what makes the comparison possible at all: a document that
   exists only on a running instance cannot gate a consumer's pull request. The
   assertion runs one way — everything **declared** must be served; a service
   may serve more than any one consumer uses.

## Ownership boundary

The harness imports **platform** packages only (`auth_sdk_m8`, `fastapi_m8`). It
never imports a **service** source module (`fa-auth-m8`, `reparto-docente-m8`),
so it honours
`ARCH-LAYER-DIRECTION` and the no-cross-service-source-import rule in
[`policies/tasks/cross-repository.md`](../../.workspace/policies/tasks/cross-repository.md).
The issuer and consumer *halves* are each independently proven inside their own
repositories’ `test_*fixture_matrix_contract.py` suites; this harness proves the
two halves resolve **identically**. Issuer/example metadata (version, floors) is
read from source-of-truth files, not imported.

It is intentionally **not** part of `workspace-policy-lint` (which stays
child-agnostic and installs no platform packages). It runs in its own
[`cross-repo-conformance`](../../.github/workflows/cross-repo-conformance.yml)
workflow and locally.

## In CI

`fa-workspace` is not a monorepo — a workspace checkout carries none of the
children — so
[`cross-repo-conformance.yml`](../../.github/workflows/cross-repo-conformance.yml)
checks each child out beside the root at the exact ref of the version matrix
above (`SDK_REF` / `FASTAPI_REF` / `ISSUER_REF`) before installing the platform
packages. Those refs and the `EXPECTED_*_VERSION` constants must move together;
the unit tests fail if either side drifts. All three are published tags; each
release cascade moves them in its Phase 7.

The reparto seam adds two more checkouts, `REPARTO_SERVICE_REF` and
`REPARTO_PLUGIN_REF`. They tracked the three-stage line's branches until it was
released; both now pin published tags (`v2.2.5` and `v2.3.5`), moved when
either side releases. Both repositories live in the `DocentesTools` organisation,
so those two steps read a `REPARTO_READ_TOKEN` secret; the job's own
`GITHUB_TOKEN` has no access there. Without the secret the checkouts fail and
the harness reports its fail-closed missing-checkout error, which is the
intended outcome — a silently skipped leg is the shape of gap this check exists
to remove. Neither carries a version constant here: the contract version
is read from the two repositories themselves and compared with each other, so
there is no third literal to keep in step.

## Running it

Install the local packages in dependency order, then run:

```bash
pip install ./auth-sdk-m8[security,fastapi,events,config,observability]
pip install ./fastapi-m8
python -m scripts.conformance.run_conformance          # report + fail-closed exit
python -m unittest discover -s scripts/conformance/tests -v
```

Against the repository’s shared virtualenv (packages already installed):

```bash
.shared-venv/bin/python -m scripts.conformance.run_conformance
```
