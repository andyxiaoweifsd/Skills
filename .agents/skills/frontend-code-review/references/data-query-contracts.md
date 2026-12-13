# Data, Query, And Contract Review

Trace the actual request, message or storage contract through its consumer. For state lifetime and reset behavior see [State ownership]. Apply generated-client, Query, SSR and tenant checks only where the target uses them.

## Generated Contracts And Query Conventions

Check the project's documented conventions for generated options, missing inputs and cache policy. At a bridge boundary verify both sides agree on message type, units, ranges, readiness, invalid input and lifecycle resets.

- Establish whether the changed call belongs to a new or migrated surface and whether the generated operation is ready. Check deprecated markers, schema shape, and the real UI consumer before prescribing a migration.
- Distinguish a pass-through wrapper from a feature hook with actual orchestration. Check whether an independent execution condition or Promise composition justifies the documented query/mutation exception.
- Trace generated input and output types through their boundaries. Identify the exact DTO mirror, field widening, placeholder input, or lost intentional empty value when reporting a violation.
- Check whether a local mutation callback owns feature feedback or replaces shared invalidation, retry, or cache defaults. Match optimistic changes to the current list/detail owner.
- Trace feature feedback and shared error handling. Check whether failure is visible, whether retry is possible, and whether competing handlers duplicate feedback.

## Imperative Access And SSR

- Check freshness, projection, retries, and the caller's execution condition against the actual client configuration. Trace Promise ownership to distinguish an awaited hard gate from soft prefetching with an explicit failure owner.
- For Server Components, identify who renders the data and who may revalidate it. Check dehydration, the same-key client consumer, error handling, and the intended Suspense/server-rendered-content contract when the diff changes streaming.
- For auth, setup, roles, branding, or availability, trace authoritative data and the loading/fallback path. A static redirect or placeholder value cannot stand in for a request-dependent decision.
- Check server-side authorization and request/tenant isolation independently of rendering performance, including server actions and shared caches.

## Tenant, URL, And Persistence Boundaries

- Trace the current workspace-switch flow and cache lifetime before reporting missing identity in a query key. Verify backend meaning before treating `workspace_id` and `tenant_id` as interchangeable.
- For URL and storage changes, identify whether the value is shareable navigation state, live app state, a one-shot signal, or a low-frequency preference. Apply [State ownership] to that category and verify its write/reset owner.

Report the violated rule and applicable scope or the concrete failing path. Do not invent runtime impact when the finding is a team-convention violation.

[State ownership]: component-architecture.md
