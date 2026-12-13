# Component Architecture Review

Use the target module's public entrypoints, state owners, tests and documented exceptions. For shared data see [data contracts](data-query-contracts.md). For Web keyboard and focus interactions see [accessibility](accessibility-ui.md).

## Apply Rules In Their Actual Scope

Explicit team conventions are reviewable contracts, including module organization and public API boundaries. Check the documented exception before reporting a violation. Do not infer an exception solely because the code appears to work, or invent a user-facing failure for a convention finding.

- For owner placement, trace the consumers and required lifetime. Establish whether the parent coordinates a snapshot, submission, navigation, shared UI, or persistence before asking to move state or handlers.
- For component boundaries, identify the ownership or encapsulation the proposed extraction would improve; file length alone establishes neither.
- For props and types, check the domain contract and public API. Do not report private props typing style alone; declaration/export syntax matters only for a documented package rule or concrete type, export, or framework defect.
- For state and Effects, trace the source of truth, external synchronization target, and mount/reset boundary. Check what survives dismissal, route changes, retries and device or account switches. Check cleanup and reject stale callbacks against the active owner.
- For navigation, distinguish ordinary links from mutation success, guarded redirects, command flows, and submission side effects.

## Preserve Existing Product Contracts

During refactors, trace interactions through their real consumers. Check navigation, selection, dismissal, focus and open-state ownership where present.

Check that the changed owner still handles reachable empty, loading, and missing optional-data states, and that primitive wrappers preserve accessible semantics and the public controlled-state contract. Report the actual lost behavior or explicit rule violation; use the package testing policy when assessing regression coverage.
