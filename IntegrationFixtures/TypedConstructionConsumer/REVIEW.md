# Review instructions: `IntegrationFixtures/TypedConstructionConsumer/`

This fixture proves that `SyntaxConstruction` output is real, compilable Swift when it is built
through public imports. These checks add to `IntegrationFixtures/REVIEW.md`.

## Always check

- **Public imports only.** `Sources/Generate/main.swift` imports only `MacroToolboxModels`,
  `MacroToolboxSyntax`, SwiftSyntax, and SwiftParser. Importing `MacroToolbox` or the bridge
  defeats the point of the fixture.
- **Compiled positive evidence.** Generated source is compiled and executed, and `validate.py`
  checks the success sentinel the program prints. Keep the sentinel string and the checked text
  in sync, and keep the runtime assertions in the generated program meaningful.
- **Negative probes stay specific.**
  - `--insufficient-witness` output must keep `internal var description`, which proves the
    renderer never widens access. The compiler must reject it with "must be declared public".
  - `RawStringMustFail.swift` must fail only with the `String`-to-`TypeSyntax` conversion
    error.
  - `TypedInputMustPass.swift` must keep compiling.

  Flag edits that let a probe fail for another reason, such as a syntax error or a missing
  module.
- **Grow the generator with the API.** When `SyntaxConstruction` gains a constructor, or changes
  grouping, quoting, clause omission, or access rendering, extend the generator so the real
  compiler exercises the new behavior. Parse-only or snapshot checks are not enough here.
- **README.** Keep `README.md` in sync with what the generator actually emits and what the probes
  check.
