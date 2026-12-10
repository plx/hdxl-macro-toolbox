# Changelog

## Unreleased

- Split pure models, host syntax, contextualized macros and optional transflection bridge into
  explicit public products; preserve the separate compiler-host plugin relationship.
- Add public field/access analysis, typed deterministic construction, source-aware diagnostics,
  and independent public consumer gates with no-reverse-edge mutation checks.
- Prepare the proposed 0.3.0 dependency patch, migration notes and manual Swift 6.4 workflow.
- Name the gathering macros' results array with `makeUniqueName` instead of a fixed `result`
  local; the smoke client now checks caller expressions that name `result` in all four macros.
- Make the target graph guard's import scan recognize attributed, access-level, kind-qualified and
  backticked imports, including imports split across lines or around comments, with a mutation
  case per spelling and scanned folder.
- Add `REVIEW.md` review instructions at the root and for `Sources/`, `Validation/`,
  `ReleasePreparation/` and the integration fixtures.

See [release readiness](RELEASE_READINESS.md) for executed versus pending gates.
