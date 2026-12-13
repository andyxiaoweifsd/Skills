---
name: frontend-code-review
description: "审查 Web、React Native、WebView 和桌面渲染层代码。用于前端代码评审、PR、指定文件或差异，以及用户要求 Git 提交且候选涉及前端时的自动审查。纯实现、无审查意图的排查和纯后端任务不触发。"
---

# Frontend Code Review

Review the requested scope for concrete defects and violations of explicit project contracts. Resolve project paths from the target checkout. Only this package's reference links resolve from the skill folder.

## Scope and platform

- For “提交一下”, “帮我 commit” or equivalent explicit commit intent, review the actual staged frontend candidate and use its version for the evidence. Report blocking findings and incomplete required checks before submission. This skill grants no write or commit permission. For a review, readiness question or rehearsal, stay read-only and label the actual scope.
- Follow the current requirement, applicable later decisions and target project's own conventions. Identify superseded prototype details and unresolved differences before classifying defects. Keep code review distinct from any required design and business assessments.
- Web and desktop renderers: trace browser interaction, navigation, keyboard and responsive behavior. For Electron include only relevant renderer, preload and host boundaries. For React Native inspect touch, accessibility, safe areas, navigation lifetimes and platform behavior. Apply DOM, browser and CSS rules only to web content.
- For a WebView inspect both message endpoints, initial readiness, data validation, timeout, reload and stale callbacks. Distinguish mock coverage from rendered or device evidence. Exclude unrelated backend and native release configuration. Use the Dify pack only when the target actually defines or consumes Dify UI.

## Evidence First

1. Resolve the requested target and scope. For a PR or branch, establish its actual base and head; do not assume the tracking branch is the review base. Include local edits only when they belong to the requested scope. Give delegated reviewers the same scope and revisions.
2. Read the changed code, its behavior owner, and the applicable scoped `AGENTS.md`. For a diff review, distinguish introduced or re-exposed defects from unrelated existing issues; a file audit may include existing defects.
3. Trace affected consumers and contracts. When logic is removed or moved, identify the behavior it preserved and where that responsibility now lives. Check affected public types, examples, and tests when they decide correctness.
4. Verify candidates against actual defaults, guards, reachable states, and documented exceptions. Report an observable failure, security boundary violation, or concrete maintenance cost. Explicit team conventions are also contracts: establish their scope without inventing user impact to justify them.

## Rule Routing

Read only the packs for contracts affected by the change, not every topic present in a file:

- Web semantics, naming, keyboard/focus, forms, pending states, or responsive interaction: [`references/accessibility-ui.md`][accessibility]
- Changes to Dify UI composition, public API, primitive behavior, or state styling: [`references/dify-ui.md`][dify-ui]
- Changes to component/module ownership, props, state, Effects, or navigation: [`references/component-architecture.md`][component-architecture]
- Generated clients, Query, mutations, auth, SSR, URL state, or persistence: [`references/data-query-contracts.md`][data-query]
- Test files or a concrete missing-regression-test finding: [`references/testing.md`][testing]
- Bundle, waterfall, rendering, or subscription cost supported by evidence: [`references/performance.md`][performance]
- Changes to type boundaries, styling composition, or localized copy not covered above: [`references/code-quality.md`][code-quality]

Follow a known contract directly; use an index only to discover its owner. Project documents define local requirements; installed dependencies and their public APIs establish version-specific behavior. Resolve disagreements with implementation and tests rather than treating existing code as the standard. For unresolved framework, browser, or accessibility behavior, consult current official documentation or standards; use a targeted guidance search when it helps locate them.

## Severity And Output

- **P0**: critical impact requiring immediate intervention, such as widespread unavailability, severe data loss, or a security/privacy breach.
- **P1**: major reachable failure of a primary workflow or public contract that should block delivery.
- **P2**: narrower correctness, accessibility, performance, or test defect; concrete maintenance cost; or a material violation of an explicit project contract.
- **P3**: minor actionable cleanup; omit unless the user requested a thorough audit.

Choose severity by impact, reachability, and recovery, not by topic; accessibility failures are correctness defects. Lead with verified findings ordered by severity. Include a tight file and line reference, the triggering scenario or applicable project rule, and a concrete fix direction. Deduplicate findings with the same cause. State material verification gaps separately; lack of verification is not itself a defect. When no findings remain, say so briefly. Do not add praise sections, speculative risks, or an unsolicited offer to implement fixes.

[accessibility]: references/accessibility-ui.md
[code-quality]: references/code-quality.md
[component-architecture]: references/component-architecture.md
[data-query]: references/data-query-contracts.md
[dify-ui]: references/dify-ui.md
[performance]: references/performance.md
[testing]: references/testing.md
