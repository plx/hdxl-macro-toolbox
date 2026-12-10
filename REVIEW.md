# Review instructions

`hdxl-macro-toolbox` is a layered Swift macro-author library. Its value depends on a strict
boundary: syntax-free models that ordinary (runtime) code can import, host-only syntax and
expansion utilities that compiler plugins use, and validation gates that prove the boundary.
Most serious defects here are boundary leaks, silently incomplete analysis, generated Swift
that changes meaning, and diagnostics emitted zero or two times. Weight findings accordingly.

Subdirectories carry additional `REVIEW.md` files for their components:

- `Sources/`
- `Validation/`
- `ReleasePreparation/`
- `IntegrationFixtures/`, plus one in each fixture package

Code Review does not read a `REVIEW.md` placed under a directory named `Tests`, so the test rules
are in this file.

## What Important means here

Reserve Important for findings that would break a consumer, the dependency contract, or a
validation gate:

- A dependency edge, import, or public signature that violates the allowed direction below,
  including test-only targets.
- Generated Swift that fails to compile, changes meaning after printing and reparsing, widens
  or drops requested access, or drops, duplicates, or reorders members.
- Analysis or validation that silently omits members or bindings, returns a partial result,
  or lets a caller waive a finding that the API documents as non-waivable.
- A failure that is diagnosed twice, never diagnosed, anchored to synthesized rather than
  original syntax, or that exposes implementation file, line, or function to users.
- Decoding that evaluates caller code, infers an initializer, or silently falls back to
  another decoder.
- A validation gate that is weakened: a check removed or loosened, an expected-failure probe
  that no longer pins its specific diagnostic, or a missing toolchain treated as success.
- A source-breaking public API change with no `MIGRATION.md` and `CHANGELOG.md` entry.
- Documentation that claims evidence that was not produced (see "Evidence boundaries").
- Swift compile errors, Swift 6 strict-concurrency errors, and failing tests. No CI runs
  automatically on pull requests (the only workflow is a manual `workflow_dispatch` on a
  self-hosted macOS runner), so nothing catches these before review. Report them when you
  can show them from the code.

Naming, doc-comment wording, refactoring suggestions, and local style are Nit at most.

## Cap the nits

Report at most five Nits per review. Report Pre-existing issues only in code the pull request
modifies or newly depends on.

## Evidence required for findings

- A claim about how SwiftSyntax parses or prints something, or how the Swift compiler treats
  generated code, must show the concrete input and the resulting tree, source, or compiler
  behavior. Do not infer it from API names.
- A dependency or closure claim must cite the specific `Package.swift` edge or import line.
- A claim that an invariant is broken must cite the `file:line` that breaks it.

## Do not report

- Pure formatting or whitespace. There is no linter; two-space indentation is the convention.
- SwiftSyntax being resolved, downloaded, or built for a compiler-host plugin. That is not
  runtime leakage. Leakage means presence in an ordinary target, link, or module closure.
- `MacroToolboxSyntax` having SwiftDiagnostics and SwiftParserDiagnostics transitively through
  SwiftSyntaxBuilder. This is the documented boundary. A *direct* import of them is a finding.
- `@testable` imports in `Tests/MacroToolboxTests`. That target intentionally tests internals.
- Requests for Linux, older compilers, older SwiftSyntax majors, or platform minimums below 27.
- The exact-revision pin of `hdxl-macro-transflection`, or the unapplied patches in
  `ReleasePreparation/`. Ranged requirements wait for publication by the owner.
- The workflow having no push or pull-request trigger. Manual dispatch is intentional.
- Unregistered automatic-inlining implementation sources in the plugin. They are
  intentionally unpublished.
- The documented loose behavior of legacy conveniences (`isStoredProperty`,
  `storedPropertyDescriptors`, `DataTypeFieldStructureDescriptor`,
  `isPlausibleMemberwiseInitializer`, string-based `forTypeNames`, and
  `GenericWhereClauseSyntax(requirements:)` building an empty clause). Do flag new code in this
  repository that relies on them to certify a complete transformation.
- `package` access with `@usableFromInline` on model storage, and the deprecated
  `withAutomaticRecordingForRequiredOperation` being `throws` rather than `rethrows`. Both are
  deliberate.

## Always check

### Dependency direction

The source of truth is `Validation/TargetInventory.md` ("Allowed dependency direction") and the
`ALLOWED` map in `Validation/check_target_graph.py`. In summary:

- `MacroToolboxModels` depends only on `ValueTransflection` and the standard library: no
  SwiftSyntax, no Foundation, and no host types in any public or package signature.
- `MacroToolboxSyntax` adds only SwiftSyntax, SwiftParser, SwiftSyntaxBuilder, and
  SwiftBasicFormat on top of Models. It has no edge to `MacroToolbox` or the macro frameworks.
- `MacroToolbox` adds the SwiftSyntax macro and diagnostic products on top of Models and Syntax.
- `MacroToolboxTransflection` sits above `MacroToolbox`; no lower target depends on it.
- `MacroToolboxMacros` (the declaration wrapper) has only its compiler-host plugin edge, plus
  Models at most. `MacroToolboxMacrosPlugin` stays a `.macro` target.
- Nothing in this package, tests included, depends on the downstream derivation package
  (`hdxl-macro-transflection-macros`, targets named `MacroTransflection*`) or the accumulator
  packages. Lower-layer option witnesses are handwritten to avoid that cycle.

### Manifest and guard move together

A change to targets or edges in `Package.swift` must, in the same pull request:

- update `ALLOWED` in `Validation/check_target_graph.py`;
- add mutation self-test cases for any new sensitive target;
- update `Validation/TargetInventory.md` and the README product table;
- update `Validation/target-source-moves.json` for whole-file moves between targets.

An uninventoried target fails the guard.

### Imports the guard cannot see

The guard's source scan only recognizes plain `import` lines, optionally prefixed by `public`,
`internal`, `package`, or `private`. Check by hand, in `Sources/MacroToolboxModels`,
`Sources/MacroToolboxSyntax`, `Sources/MacroToolboxMacros`, and `Tests/BridgeTestModels`, for
imports written with `@_exported`, `@preconcurrency`, `fileprivate`, or (in
`Tests/BridgeTestModels`) any access-level prefix. A direct SwiftDiagnostics import in the
Syntax module is the likeliest leak, because the module is transitively available.

### Toolchain baseline

The baseline is `swift-tools-version: 6.4`, `swiftLanguageModes: [.v6]`, `.v27` on all six
Apple platforms, and swift-syntax 604.x (`from: "604.0.0"` or `"604.0.0"..<"605.0.0"`). Any
change must cover every manifest:

- the root package and the three fixture packages;
- the version checks in the validation scripts;
- `AGENTS.md`, `README.md`, and `RELEASE_READINESS.md`.

Flag partial changes.

### Core pin consistency

The `hdxl-macro-transflection` revision must be identical in:

- the root `Package.swift`;
- `IntegrationFixtures/TargetBoundaries/Package.swift` and
  `IntegrationFixtures/PublicMacroConsumer/Package.swift`;
- the corresponding `Package.resolved` files;
- the context lines of `ReleasePreparation/*.patch`.

A partial bump is Important.

### Public API changes are documented

A public API change needs matching updates to `README.md`, `MIGRATION.md`, the "Unreleased"
section of `CHANGELOG.md`, and `Sources/MacroToolbox/MacroToolbox.docc`. When public usage
changes, it also needs the external fixtures that exercise it. Changes visible in generated
output, such as formatting, need a migration note because downstream snapshots change.
Behavior that belongs to the transflection core (expression lowering, binding, defaults, the
failure-path model) must not be reimplemented here.

### Evidence boundaries in documentation

`RELEASE_READINESS.md`, `CHANGELOG.md`, `MIGRATION.md`, `README.md`, and fixture READMEs keep
executed gates separate from pending ones. Only macOS build and test execution is claimed. No
GitHub Actions run has been verified, and nothing is published. Flag edits that claim more,
such as "CI passes", "tested on iOS", or "0.3.0 released", or that drop a "pending" or
"unpublished" qualifier without new evidence.

### Tests (`Tests/`)

- Tests use Swift Testing (`import Testing`, `#expect`, `#require`), not XCTest. Shared tags
  live in `Sources/MacroToolboxTestSupport`.
- `Tests/FieldAnalysisPublicTests` is a public-API consumer. It must have no `@testable` import
  and no dependency on `MacroToolbox`, `MacroToolboxMacros`, or SwiftSyntaxMacros.
  `AcceptedShapes.swift` must remain compilable Swift, because it is both compiled into the
  target and analyzed. Malformed and recovery inputs stay as parser-only strings.
- `Tests/BridgeTestModels` imports only `MacroToolboxModels` and `ValueTransflection`, and its
  option witnesses are handwritten.
- A bug fix comes with a regression test that would fail without the fix. Tests of generated
  syntax should check structure after a reparse, not only `description` text. Where an API
  promises original-node identity, tests should assert it.
- Flag tests weakened to pass: removed assertions, loosened expectations, or changed counts
  without explanation, and disabled tests.

### Workflow (`.github/workflows/swift64.yml`)

- Actions stay pinned to full commit SHAs, with `persist-credentials: false` and
  `permissions: contents: read`.
- `HDXL_READ_TOKEN` reaches Git only through the process-local `GIT_CONFIG_*` credential
  helper. It must never be interpolated into a URL, echoed, written to persistent Git
  configuration, or passed as a command-line argument.
- The job runs exactly `python3 Validation/validate_public_consumers.py`. Evidence upload keeps
  excluding build directories, caches, and `.git`.

## Project rules

The agent guide below is binding for reviews. Treat a change that violates it as Important.

@AGENTS.md
