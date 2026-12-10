# Review instructions: `Validation/`

These files make the layering contract executable, and they are the single release gate. These
checks add to the root `REVIEW.md`. Any change that makes a gate easier to pass without changing
the contract it checks is Important.

## `check_target_graph.py`

- **`ALLOWED` is the inventory in executable form.** It must match "Allowed dependency
  direction" in `TargetInventory.md`.
  - Adding an edge needs the matching inventory update, plus a reason in the pull request.
  - Removing an edge needs the same inventory update.
  - Loosening `ALLOWED` just to make the guard pass is Important.
- **Every target stays inventoried.** Do not add wildcards, prefix matches, or a default allowance
  for unknown targets.
- **Mutation self-tests.** Every prohibited boundary category keeps at least one mutation case.
  A new sensitive target, or a new forbidden destination, needs new cases. Deleting a case is
  Important unless the boundary itself was intentionally removed and documented.
- **Derivation detection** matches the package URL `hdxl-macro-transflection-macros` and target
  names prefixed `MacroTransflection`. Renames and refactors must keep both detections, for the
  toolbox manifest and the core manifest alike.
- **Source import scan.**
  - `IMPORT_STATEMENT` must keep recognizing every import spelling:
    - attributes and access levels in any order;
    - import kinds such as `struct`;
    - dotted or backticked module paths;
    - statements that follow `;`.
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
