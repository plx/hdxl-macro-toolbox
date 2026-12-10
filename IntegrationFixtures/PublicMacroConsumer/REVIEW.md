# Review instructions: `IntegrationFixtures/PublicMacroConsumer/`

This fixture is the complete public author recipe. It runs from pure shared options through a
real `MemberMacro`, analysis, an immutable plan, and typed rendering, with a single diagnostic
owner. These checks add to `IntegrationFixtures/REVIEW.md`. Code Review does not read a
`REVIEW.md` under this package's `Tests/` directory, so the host-test rules are here too.

## Always check

- **Target graph.**
  - `FixtureOptionsModels` depends only on `MacroToolboxModels` and `ValueTransflection`. Its
    witnesses are handwritten, using core enum extraction and ordered all-required binding.
  - `FixtureMacros` depends only on the options and `FixturePlugin`.
  - `FixtureExamples` and `FixtureClient` stay ordinary.
  - `validate.py` asserts that no ordinary closure contains a forbidden prefix, and that host
    tools are exactly `FixturePlugin`. Keep both assertions intact.
- **Plugin flow** (`Sources/FixturePlugin/FixtureMembersMacro.swift`):
  - There is exactly one `TransflectionMacroBridge.withDiagnostics` boundary, returning `[]` on
    failure. Inner stages throw and never emit.
  - Validation uses `analyzeDirectMembers()` and `validated(using:)` and inspects every binding
    and existing name before anything is rendered.
  - Options decode through `decodeArgument(at:in:as:)` into an immutable, syntax-free plan.
  - Rendering reads only that plan, through `SyntaxConstruction`. Flag a renderer that re-reads
    the declaration or invocation, or any rendering before validation finishes.
- **The policy is deliberately narrow.** The fixture accepts a top-level non-generic struct with
  exactly one plain, uninitialized `let seed: Int` (or `Swift.Int`), with internal, package, or
  public access. Generated access never exceeds the type's access. Collisions with
  `_fixtureItems` or `fixtureItems` are rejected before rendering. Do not flag the narrowness.
  Do flag accepting more without host tests and a new `CompilerChecks` probe.
- **Compiler checks are pinned by line.** `validate.py` maps each `CompilerChecks/*.swift` file
  to an expected line and message, and requires exactly one primary error. Any edit to a check
  file that shifts lines, or any change to a diagnostic message, must update that table in the
  same change. The `UnsupportedExpression` check must also keep its path note
  (`macro argument 0`, `items`, `array element 1`).
- **Host tests** (`Tests/FixtureHostTests`) assert:
  - one diagnostic, on the original offending node, with its path note;
  - no generated members after a failure;
  - successful expansion of the accepted shape.

  Do not weaken them to "some diagnostic was produced".
- **Runtime proof.** The client sentinel `Public macro consumer passed.` comes from real runtime
  checks of the generated public API across a module boundary. Keep the sentinel and those
  checks meaningful.
- **README.** `README.md` describes the recipe step by step. Keep it aligned with the code.
