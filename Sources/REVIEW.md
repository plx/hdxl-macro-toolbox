# Review instructions: `Sources/`

These checks add to the root `REVIEW.md` for changes to the library, plugin, and client
targets. The rules are grouped by target directory. Apply the section whose path matches each
changed file, plus "All targets".

This is one file, not one per target, because a `REVIEW.md` inside a SwiftPM target directory
lands in SwiftPM's unhandled-files bucket. Avoiding that needs `exclude:` entries in
`Package.swift`.

## All targets

- The guard holds the imports in Models, Syntax, and the declaration wrapper to an exact list.
  In the other targets, transitive and toolchain imports are normal. Flag a new import there only
  when it crosses a layer: a lower target importing a higher toolbox module or the bridge, ordinary
  code importing a host-only module, or anything importing the derivation package. The root
  `REVIEW.md` has examples.
- Code reachable from user source in a compiler plugin must not crash. That means no new force
  unwraps, `fatalError`, `precondition`, or out-of-bounds indexing on paths that macro input
  controls. A plugin crash replaces a precise diagnostic with a plugin failure.
- Under Swift 6 language mode, flag new global or static mutable state and `nonisolated(unsafe)`.
  Also flag `@unchecked Sendable` without a stated invariant. Macro roles run as independent
  invocations.
- `@inlinable` bodies may reference only public or `@usableFromInline` declarations. Nothing
  compiles this before review, so a violation is an Important compile error.

## `MacroToolboxModels/`: syntax-free shared values

Ordinary application and configuration targets import this module, and so do plugins.

- Its only import besides the module itself is `ValueTransflection`, not even Foundation. A
  SwiftSyntax or other host type in any stored property, signature, or conformance is Important.
- Pure textual representations live here. `+Syntax` conversions belong in
  `MacroToolboxSyntax/Model/`, so a `+Syntax` file or syntax-bearing type added here is Important.
- `VisibilityLevel+Transflection.swift` is a handwritten bootstrap witness. It must stay
  handwritten, with no derivation-macro attribute or generated conformance, because that would
  create a dependency cycle. It accepts exactly the base spellings `VisibilityLevel` and
  `MacroToolboxModels.VisibilityLevel` and payload-free cases. Unknown cases throw the core's
  typed errors and never fall back to a default case.
- When a case is added to or renamed in a model enum such as `VisibilityLevel`,
  `InlinabilityDisposition`, `DeclarationArchetype`, or `MacroAttachmentRequirement`, check:
  - the handwritten witness;
  - the matching `+Syntax` conversion and token representation;
  - textual representations, Codable compatibility, and archetype and requirement mappings;
  - the tests.

  Flag a `default:` that would silently absorb the new case.
- Removing or changing `Sendable`, `Hashable`, or `Codable` conformances, or the shape of a
  Codable representation, breaks consumers. It needs a `MIGRATION.md` entry.
- `ArgumentLocationDescriptorStorage` is intentionally `@usableFromInline package`. Flag making
  it `public`.

## `MacroToolboxSyntax/`: host analysis, typed construction, formatting

Plugins and host tools use this module without adopting contextualized macros.

### Imports

The module imports only Models, SwiftSyntax, SwiftParser, SwiftSyntaxBuilder, and
SwiftBasicFormat. A direct import of SwiftDiagnostics, SwiftParserDiagnostics,
SwiftSyntaxMacros, SwiftCompilerPlugin, `MacroToolbox`, or the bridge is Important, even when
the module is transitively available.

### Complete analysis

This covers `StructMemberAnalysis`, `StructBindingDescriptor`, and `WrittenDeclarationAccess`.

- Every direct member appears in `members` in source order, including nested types, `#if`
  blocks, macro expansions, and unknown declarations. Each binding of a multi-binding
  declaration is separate, and indices are source ordinals. Flag any filter, deduplication,
  flattening of nested types or `#if` branches, or early `continue` that drops a member or
  binding.
- The analyzer never infers anything:
  - `explicitType == nil` means no annotation was written. It is never inferred from an
    initializer or a neighbouring binding.
  - Names keep their source spelling, including backticks.
  - A written `TypeSyntax` is not resolved type identity.
- Read access and setter access stay independent. `private(set)` never affects read access, and
  duplicate or conflicting modifiers produce findings instead of picking a winner.
- Findings anchor to nodes of the analyzed tree, never to reparsed or synthesized nodes.

### Strict validation

This covers `StructTransformationPolicy` and `validated(using:)`.

- Validation is all-or-nothing. It throws `StructAnalysisRejection` with every finding sorted by
  source position, and never returns a partial list. `ValidatedStructMembers` must stay
  constructible only through validation, so keep its initializer non-public.
- The default policy stays strict: stored bindings with written types and no other declarations.
- Conditional members, macro-expanded members, unsupported patterns, unfamiliar accessors,
  malformed syntax, and conflicting access cannot be waived. A new option or path that lets
  a caller waive any of them is Important.
- Opting in to attributed or lazy bindings means the caller handles those semantics. Validation
  must not claim to establish them.

### Typed construction

This covers `SyntaxConstruction`, `SyntaxSourceFragment`, and `Generation/Builders`.

- Return the built typed tree, never the verification reparse. Typed inputs keep their identity
  and text.
- Verification must check structure, not just tokens. In pull request 13, a compound callee
  printed as `primary ?? fallback()` instead of `(primary ?? fallback)()` and passed a
  token-equality check. For any new constructor, or any new position where a caller expression
  is embedded, check that printing and reparsing preserves which expression is the callee or
  operand, and that non-postfix expressions are grouped.
- Names go through `identifier(_:)`, which quotes keywords with backticks and rejects invalid
  spellings. Flag raw string interpolation of caller-supplied names or types into source text.
- New APIs take typed nodes (`TypeSyntax`, `ExprSyntax`, `AttributeSyntax`). String input goes
  only through `SyntaxSourceFragment.parse(_:as:)`, which throws on malformed or extra syntax.
- Clause and list rendering:
  - An empty conformance or requirement input omits the whole clause, leaving no dangling `:`
    or `where`.
  - Lists put commas between elements, with no trailing comma.
  - Existing comma trivia is retained.
- Requested read and setter access are rendered exactly as supplied. They are never widened,
  defaulted, or dropped. The renderer makes no protocol-witness, inlinability, or type-correctness
  decisions.
- Throwing constructors reject recovered or missing syntax before normalizing, and validate the
  output.

### Formatting

This covers `autoFormattedForHDXLProject` and `formattedPreservingSyntaxKind`.

- Formatting uses two-space indentation and returns a copy without mutating the input. It
  preserves comments and the concrete node kind, throwing `changedNodeKind` otherwise, and it
  validates both input and output.
- Analysis and inspection never format.
- Any change to formatted output changes downstream snapshots and needs a README or MIGRATION
  note.

### Legacy and error types

- Legacy conveniences keep their documented loose behavior. Tightening or loosening one changes
  behavior for existing callers and needs a MIGRATION note.
- `StoredPropertyDescriptor` equality compares original syntax identity and the stored name.
  Caches must not affect `==` or `hash(into:)`.
- `MacroExpansionFailure.description` holds only the explanation. Implementation function, file,
  and line belong in `debugDescription` and `prettyPrinted` only.

## `MacroToolbox/`: contextualized protocols, diagnostics, staged expansion

- One owner emits each diagnostic.
  - `require*` helpers and `withDiagnosticContextForRequiredOperation` defer. They throw, and
    never call `diagnose` or `record*`.
  - Nested deferred diagnostics pass through unchanged and are never wrapped in a second generic
    error.
  - Flag any path that both emits and throws, or that swallows an error without emitting it.
- `record*` helpers emit and continue, so don't make them throw.
- A thrown `DiagnosticsError` must contain at least one error-severity diagnostic. Throwing only
  warnings or notes makes Swift add a synthetic "missing error".
  - Code that adopts the bridge routes these failures through
    `TransflectionMacroBridge.withDiagnostics` with a fallback.
  - Code in this module or the plugin cannot depend on the bridge. It emits with `record*` and
    returns a valid fallback instead.
- User-facing messages must not contain implementation function, file, or line. Those default
  arguments are for debug context. Check that interpolated errors use the explanation-only
  `description`.
- Diagnostics attach to original source nodes (the attribution and positioning nodes), not to
  synthesized nodes.
- Consumers match on message IDs and domains (`String+*MessageIdentifiers`,
  `MacroDiagnosticDomain`). A rename, reuse, or change of meaning needs a MIGRATION note.
- `StagedMacroExpansion` keeps validate, plan, and render separate. The renderer receives only
  the plan. Flag stored mutable state, caches shared across invocations or roles, or implicit
  decoding or policy.
- `Exports.swift` re-exports exactly Models and Syntax. Flag re-exporting macro frameworks or the
  bridge, and adding per-symbol forwarding typealiases for moved symbols.
- A contextualized-protocol change affects every role: accessor, body, extension, member,
  member-attribute, peer, declaration, and expression. Check that sibling roles stay consistent.

## `MacroToolboxTransflection/`: optional host bridge

- No library, wrapper, or plugin target in this package imports it. Only
  `Tests/TransflectionBridgeTests` does.
- `decode`, `decodeArgument`, and `decodeValueArgument` never emit, cache, evaluate caller
  code, infer initializers, or retry. `decodeAsymmetrically` is an explicit caller choice and
  never a fallback.
- Lowering, binding, defaults, failure reasons, and the path model belong to the
  `hdxl-macro-transflection` core. Flag reimplementing any of them here.
  - `pathDescription` only presents paths. It must switch exhaustively over every
    `TransflectionPathComponent` case, with no `default:`.
- Contextualizing an error leaves deferred errors and `DiagnosticsError` intact. Any other error
  is wrapped in `TransflectionDecodingFailure`, together with the original source sidecar.
- `diagnostic(for:details:)` anchors on the original offending node. When no exact source child
  exists, it uses the enclosing node plus an explanatory note. It never reparses normalized
  source to invent a location. Fix-its come only from caller-supplied details.
- `withDiagnostics` emits each failure exactly once, returns the caller's fallback, and never
  rethrows after emitting.
  - Unknown errors get the generic message and the distinct ID
    `MacroToolboxTransflection/unexpected-implementation-error`.
  - The original error goes only to `debugUnexpectedError`.
- `decodingFailure(in:)` unwraps nested `MacroExpansionFailure` suberrors. A new wrapper error
  type must stay unwrappable, or real input failures degrade to the generic
  unexpected-error path.

## `MacroToolboxMacros/`: public declaration wrapper

- Ordinary clients link this target. Its only edges are the plugin (a host-tool edge) and at most
  Models. It has no syntax or toolbox imports, and macro signatures use standard-library or pure
  model types.
- Every `#externalMacro(module: "MacroToolboxMacrosPlugin", type: ...)` must name a type
  registered in `MacroToolboxMacrosPlugin/Plugin.swift`. A mismatch surfaces only in client
  builds.
- Only the four gathering macros are published. Publishing an automatic-inlining declaration
  needs an explicit decision, tests, and a TargetBoundaries update.
- Changing a label, generic parameter, or return type breaks source compatibility. It needs
  MIGRATION and CHANGELOG entries and updates to `MacroToolboxMacrosClient` and the
  `GatheringClient` fixture.

## `MacroToolboxMacrosPlugin/`: compiler-host implementations

- `providingMacros` registers exactly the published macros. Inlining implementations stay
  unregistered.
- Hygiene:
  - Every local name an expansion introduces comes from `makeUniqueName`, including the
    gathering expansion's results array.
  - Each caller expression is evaluated exactly once, in source order, and bound before use.
  - Flag fixed generated identifiers that a caller expression could reference or shadow.
- Gathering semantics:
  - The element type comes from `yielding:`, and each function is applied to the captured
    arguments.
  - Results keep the order of the function array.
  - Throwing variants mark the calls and the overall expression with `try`. Non-throwing
    variants never introduce `try`.
  - Flattening variants use `append(contentsOf:)`.
- Malformed invocations are reported through the toolbox requirement helpers. They defer, and
  attach to the macro invocation (`syntaxNodeForAttribution`). Flag a new check that emits
  directly or crashes instead.

## `MacroToolboxMacrosClient/` and `MacroToolboxTestSupport/`

- The client is the gate's smoke run (`swift run MacroToolboxMacrosClient`). It stays an
  ordinary client of `MacroToolboxMacros` (plus Models at most) and keeps exercising the
  published macros. It never imports syntax or toolbox host modules. Keep its hygiene
  regression, in which caller expressions name `result` in all four gathering variants.
- Test support holds only shared Swift Testing tags and helpers, with no dependencies. It must
  never gain product code.
