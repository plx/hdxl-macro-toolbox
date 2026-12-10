# Review instructions: `IntegrationFixtures/TargetBoundaries/`

This fixture proves each public product's ordinary and host closures from the outside. These
checks add to `IntegrationFixtures/REVIEW.md`.

## Always check

- **Order matters.** `validate.py` builds and runs `ModelsOnly` first, in a clean scratch
  directory, before any host product. Its object-file scan assumes only model objects exist at
  that point. Flag any step moved before it.
- **Isolated model import.** The isolated compile copies only the `MacroToolboxModels` and
  `ValueTransflection` swiftmodules into a separate include directory, and compiles with a fresh
  module cache. The dependency scan must not mention SwiftSyntax, SwiftDiagnostics,
  `MacroToolboxSyntax`, `ExpansionTimeTransflection`, or `MacroToolboxTransflection`, and it must
  include `ValueTransflection`.
- **Expected closures.** The expected closures encode `Validation/TargetInventory.md`:
  - The Models ordinary closure is exactly Models plus `ValueTransflection`.
  - The `MacroToolboxMacros` ordinary closure is exactly the wrapper. Its host tools are recorded
    but not asserted; the guard's `ALLOWED` check covers the plugin edge.
  - The Syntax closure includes SwiftDiagnostics, the documented transitive edge. It excludes
    `MacroToolbox`, SwiftSyntaxMacros, SwiftCompilerPlugin, and the bridge.
  - The bridge closure includes the host products, but never derivation targets or
    `BridgeTestModels`.

  When a product's allowed edges change, update these sets in the same change as `ALLOWED` and
  the inventory. Never loosen them alone.
- **Runtime link checks.** The link checks for `ModelsOnly` and `GatheringClient` (link file
  lists and `otool -L`) keep their forbidden lists. A product gaining a dependency must not
  quietly drop an entry from those lists.
- **One product per executable.** Each executable exercises only its own product's public API:
  `ModelsOnly`, `SyntaxOnly`, `BridgeOnly`, and `GatheringClient`. An extra import in
  `Sources/ModelsOnly/main.swift` beyond Models and `ValueTransflection` defeats the isolation
  check. `GatheringClient` must keep using all four gathering macros.
