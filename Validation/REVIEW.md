# Review instructions: `Validation/`

These files make the layering contract executable, and they are the single release gate. These
checks add to the root `REVIEW.md`. Any change that makes a gate easier to pass without changing
the contract it checks is Important.

## `check_target_graph.py`

- **`ALLOWED` is the inventory in executable form.** It must stay consistent with "Allowed
  dependency direction" in `TargetInventory.md`.
  - That section summarizes the product targets. Test and support targets appear only in
    `ALLOWED`, and the client's optional Models edge mirrors the wrapper's. Neither is a finding.
  - Adding an edge needs the matching inventory update, plus a reason in the pull request.
  - Removing an edge needs the same inventory update.
  - Loosening `ALLOWED` just to make the guard pass is Important.
- **Every target stays inventoried.** Do not add wildcards, prefix matches, or a default allowance
  for unknown targets.
- **Mutation self-tests.** Every prohibited boundary category keeps at least one mutation case.
  A new sensitive target, or a new forbidden destination, needs new cases. Deleting a case is
  Important unless the boundary itself was intentionally removed and documented.
- **Derivation detection.** Both manifests are checked for the package URL
  `hdxl-macro-transflection-macros`. In the toolbox manifest, a target edge to a derivation
  target fails `ALLOWED`. In the core manifest, any edge to a target prefixed
  `MacroTransflection`, or to toolbox, is rejected. Renames and refactors must keep all of these
  checks.
- **Source import scan.**
  - Imports are matched in two passes, and the results are combined.
    - `CODE_IMPORT_STATEMENT` runs on `code_only(text)`, where comments and string-literal
      contents are blanked out. It finds imports split across lines or around comments, and
      statements that follow `;`.
    - `RAW_IMPORT_LINE` runs on the raw text, at line starts only. It is the floor that a lexing
      mistake cannot lower.

    Both accept attributes and access levels in any order and with or without spaces, import
    kinds, and dotted or backticked module paths. Keep both passes. A change to the lexer must
    keep line breaks, so line-start matching still works.
  - `SOURCE_IMPORT_RULES` lists the scanned folders. Each folder's allowed set must stay within
    `ALLOWED` for its target.
  - `source_self_test` plants every form in `FORBIDDEN_IMPORT_FORMS` in every scanned folder, and
    checks that `HARMLESS_IMPORT_TEXT` is ignored. Removing a form is Important. A new spelling
    needs a new form.
  - Widening the scan to another folder is welcome. If it covers `Sources/MacroToolbox`, it must
    still allow the intended `@_exported` re-exports of Models and Syntax in `Exports.swift`.
- **Synthetic core manifest.** Without `--core-manifest`, the core checks use a synthetic graph.
  Output and docs must not claim an external checkout was inspected.

## `validate_public_consumers.py`

This is the one gate that CI and release preparation invoke.

- **Fail hard.** The gate must fail with a clear, non-zero exit when the host is not macOS, Swift
  is not 6.4, or the macOS SDK is not 27. Flag a fallback mode, skip flag, or warn-and-continue.
- **Steps stay in order.**
  1. Resolve, dump-package, show-dependencies, build, test, and the `MacroToolboxMacrosClient`
     smoke run.
  2. Assert the swift-syntax 604 pin.
  3. Locate the core from the actual dependency resolution, not a hard-coded checkout path.
  4. Dump the core manifest and run the guard with `--self-test` and `--core-manifest`.
  5. Run every fixture's `validate.py` and require its `completedAt`.

  Flag removed or reordered steps. A new fixture must be added to this loop.
- **Evidence.** `--output` must name a new directory, and `validation.json` records every
  command. `completedAt` is written only after every step passed.

## `TargetInventory.md` and `target-source-moves.json`

- Moving a file between targets updates both. The JSON records every whole-file move with its
  original imports, and must stay valid JSON.
- Inventory text, `ALLOWED`, the README product table, and the TargetBoundaries closure
  expectations describe one contract. Flag a change to any of them that leaves the others stale.
