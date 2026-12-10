# Review instructions: `IntegrationFixtures/`

Each directory here is an independent downstream SwiftPM package. Each one proves a public
toolbox product the way an outside author would use it. They are built only by their own
`validate.py` and by `Validation/validate_public_consumers.py`. These checks add to the root
`REVIEW.md`; each fixture package also has its own `REVIEW.md`.

## Always check

- **Never part of the root graph.** The root `Package.swift` and every root target, tests
  included, must not reference a fixture. A fixture that becomes a root target or dependency is
  Important.
- **Public consumption only.** Fixtures use ordinary `import` of public products. They must not
  use `@testable` or `@_spi`, rely on `package` access, or pass `-enable-testing`. Only the
  PublicMacroConsumer validator scans for `@testable` and `@_spi`, so check the other fixtures
  by hand.
- **No derivation or accumulator dependency.** No fixture depends on
  `hdxl-macro-transflection-macros` or `hdxl-swift-accumulators`, and option witnesses are
  handwritten.
- **Pins.**
  - Toolbox is consumed as `.package(path: "../..")` until publication.
  - The `hdxl-macro-transflection` revision is identical to the root manifest's.
  - swift-syntax stays within 604.x.
  - Each `Package.resolved` matches its manifest.
  - Portable URL and version requirements arrive only through
    `ReleasePreparation/portable-consumers.patch`, after the owner publishes.
- **Baseline.** Each fixture uses `swift-tools-version: 6.4`, `swiftLanguageModes: [.v6]`, and
  `.v27` on all six Apple platforms, the same as the root.

## `validate.py` contract (all fixtures)

- `--output` must name a new directory, created with `mkdir(exist_ok=False)`.
- Evidence is retained:
  - toolchain, Xcode, SDK, and source revision;
  - every command with its exit code and logs;
  - `validation.json`, with `completedAt` written last, only after every step passed.
- Every exit status is checked.
  - A missing toolchain, SDK, plugin, or module is a failure, never an accepted expected failure.
  - A non-macOS host fails; it is never skipped as a success.
- An expected-failure probe asserts the specific diagnostic text, so an unrelated failure cannot
  satisfy it. PublicMacroConsumer also pins each probe's line and its count of primary errors.
  Keep whatever a probe already pins.
- Closure and link claims come from real build artifacts: the SwiftPM PIF graph,
  `*.LinkFileList`, `otool -L`, and `-scan-dependencies`. Host-tool edges are kept separate from
  ordinary closures. SwiftSyntax being resolved or built for a plugin is not runtime leakage.
- Flag any change that weakens a check, for example:
  - removing an assertion, or shrinking a forbidden-name list;
  - flipping an expected-failure flag;
  - `|| true`, or a broad `try`/`except` around a check;
  - writing `completedAt` early;
  - adjusting an expectation just to make a run pass.

## Not findings

A fixture's own narrow policy, such as PublicMacroConsumer's single `seed` field, belongs to that
fixture. It is not a limitation of toolbox. Do not ask to generalize it, and do not move it into
toolbox APIs.
