# Code Quality Review

Use this pack for changed type, styling, or copy contracts. Scope and reporting thresholds come
from the skill entrypoint; do not turn general style preferences into findings.

## Types And Boundaries

Use [Ownership] to trace module boundaries, props and domain types. Check [Data] for API contracts.
Compare public exports to the target package's declared surface and actual consumers.

- Identify the actual type information lost by a widened field, DTO mirror, or assertion. Trace
  consumers before proposing a new abstraction or adapter.
- Check that moved imports still use the intended public boundary. Distinguish an application
  bypassing that boundary from the implementation that owns a library integration.
- Require a real migration or compatibility need for new aliases and forwarding layers. Check
  whether an existing owner can express the behavior with less state or indirection.

## Styling And Copy

- Check the target's tokens, class composition, state callbacks and focus ownership. For Web
  portals and layering see [Interactions]. Report violated contracts or rendered failures.
- Check localized strings against the target's supported locales and resource conventions.
  Verify changed keys, interpolation, units and truncation against their consumers.
- Check whether action and recovery copy explains the real next step. A generic label or wording
  preference alone is not a defect; establish ambiguity or an applicable naming contract.

[Data]: data-query-contracts.md
[Interactions]: accessibility-ui.md
[Ownership]: component-architecture.md
