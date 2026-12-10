# Review instructions: `ReleasePreparation/`

The patches here are unapplied review artifacts for the coordinated 0.3.0 publication. They are
applied only after the owner publishes the dependencies they name. These checks add to the root
`REVIEW.md`.

## Always check

- **They stay unapplied.**
  - No pull request should apply `dependency-requirements.patch` until core 0.3.0 is
    published.
  - No pull request should apply `portable-consumers.patch` until toolbox 0.3.0 is published.
  - The live manifests keep the exact integrated revision and `path: "../.."` until then.
- **They apply cleanly.** Context and removed lines must match the current manifests exactly,
  including the pinned `hdxl-macro-transflection` revision and the fixture dependency lines. When
  a manifest those lines cover changes, the patch must be regenerated in the same pull request.
- **Ranges.** The root requires core as `0.3.0..<0.4.0`. All three fixtures require toolbox as
  `0.3.0..<0.4.0`. Only TargetBoundaries and PublicMacroConsumer depend on core directly, and
  they require it as `0.3.0..<0.4.0`. TypedConstructionConsumer has no direct core edge. The
  swift-syntax requirements stay within 604.x and otherwise unchanged.
- **Publication order** follows `RELEASE_READINESS.md`: core, then toolbox, then derivation,
  then accumulators. Flag patches whose ranges differ from the proposed versions there. Flag
  documentation that claims a version is published, or that assumes another order.

## Do not report

Do not report that the patches exist, that they are unapplied, or that live manifests use exact
revisions instead of version ranges.
