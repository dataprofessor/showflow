# Showflow competitive landscape

**North star — Turn real computer interactions into polished tutorials that viewers can reproduce.**

Showflow should help developers, educators and coding agents explain a workflow from the first prerequisite to the visible result. When choosing between improvements, favor the one that helps more users produce a trustworthy, understandable recording with fewer manual corrections.

This assessment uses the **Showflow 0.1.19 local build** and public project documentation. The comparisons are qualitative. No head-to-head performance measurements have been collected.

## Who to learn from

| Project and source | What it helps users do | What to learn for Showflow |
| --- | --- | --- |
| [Vercel Agent Browser](https://github.com/vercel-labs/agent-browser) | Drive a browser from a Rust CLI with compact accessibility snapshots and element references | Send only meaningful page changes to the agent. Measure tokens and latency per verified action. |
| [Browser Use](https://github.com/browser-use/browser-use) | Give an agent a goal and let it adapt its actions to the live browser | Recover from a changed page while preserving the lesson objective. |
| [Microsoft Playwright MCP](https://github.com/microsoft/playwright-mcp) | Give agents structured browser tools and persistent or isolated sessions | Make action outcomes and failure reasons easy for another agent to interpret. |
| [Stagehand](https://github.com/browserbase/stagehand) | Combine AI-assisted discovery with deterministic browser commands and caching | Reuse verified navigation sequences on retakes. Invalidate a cached step when its target changes. |
| [Skyvern](https://github.com/Skyvern-AI/skyvern) | Automate browser workflows with language models and computer vision | Help locate hard-to-inspect controls on charts and custom interfaces. Require evidence before acting. |
| [Showflow](https://github.com/dataprofessor/showflow) | Produce editable recordings of real browser, IDE and terminal workflows | Make the connection between an action, its explanation and the result clear to a viewer. |

Use public documentation and observable behavior for inspiration. Implement improvements independently. Recheck sources before treating any comparison as a product claim.

## Capability comparison

**Core** means a documented focus. **Partial** means constrained, configurable, hosted or dependent on another tool. **—** means the review did not establish a comparable built-in workflow. It does not establish that the capability is absent.

| Capability | Showflow | Agent Browser | Browser Use | Playwright MCP | Stagehand | Skyvern |
| --- | --- | --- | --- | --- | --- | --- |
| Browser automation and semantic controls | Core | Core | Core | Core | Core | Core |
| Reusable authentication | Partial | Core | Core | Core | Core | Core |
| Autonomous task planning | Partial | Partial | Core | Partial | Core | Core |
| Complex forms | Partial | Core | Core | Core | Core | Core |
| Visual reasoning | — | Partial | Core | Partial | Core | Core |
| Browser recording | Core | Core | Core | Partial | Partial | Partial |
| Human-like pointer movement | Core | Partial | Partial | — | Partial | Partial |
| Automatic zoom and framing | Core | — | — | — | — | — |
| Synchronized narration and instructional captions | Core | — | — | — | — | — |
| Teaching approaches | Core | — | — | — | — | — |
| Native IDE and terminal capture | Core | — | — | — | — | — |
| Editable recording projects and selective retakes | Core | — | — | — | — | — |
| Animated GIF export | Core | — | Partial | — | — | — |

The Showflow column covers the whole package. Its guarded AgentBrowser offers a narrower set of read-only actions. A Python script or supervising agent still coordinates a complete multi-application lesson. Desktop capture depends on the platform.

## What to protect

- **Authenticity.** Capture real applications, actual commands and verified results. Stop if evidence is missing. Never substitute fabricated interfaces, outputs or success states.
- **Teaching quality.** Start with the viewer's problem. Explain each step while it is visible. Allow enough time to understand the result. Keep readable code at a stable scale.
- **Production quality.** Preserve a single natural cursor, legible framing, deliberate window changes, synchronized captions and narration, editable projects and selective retakes.
- **Privacy.** Use temporary sessions by default. Keep authorized profiles encrypted on the recording host. Sign in off camera and keep credentials out of prompts, logs and recordings.
- **Financial safety.** Prohibit purchases, transfers, subscriptions, credit use and other billable actions. Stop on ambiguity. Never route a blocked action through another tool. Require the same protection before accepting an external driver into a guarded session.

In 0.1.19 the restrictions apply to AgentBrowser and its guarded driver. Other Python code, ordinary Recorder sessions and external agents do not automatically inherit them. Even a GET request can have server-side effects. Use read-only accounts with billing disabled. Compare competing tools' [action policies](https://agent-browser.dev/security) and origin controls separately from an explicit financial prohibition.

## Reference workflow

Use one recurring demonstration to judge whether an improvement helps viewers. Ask the agent to **show how changing the color of a Streamlit bar chart changes the running app**.

1. Find the relevant function and parameter in the official Streamlit documentation.
2. Open the actual project in VS Code. Show any required setup, then run the app in the integrated terminal with the code visible.
3. Switch to the live browser through the window overview. Arrange the editor and browser side by side.
4. Select the color parameter, edit it, save and wait for the real chart to update.
5. Explain the change as it appears. Export an editable project, narrated MP4 and short GIF.
6. Change one explanation or code step and measure the work needed to produce a corrected version.

A reviewer should be able to reproduce the result without guessing a missing command or inferring which window changed.

## Proposed priorities after 0.1.19

These are candidates for 0.1.20 and later. Safety checks apply to every change regardless of priority.

| Priority | Improvement | Evidence of progress |
| --- | --- | --- |
| 1 | Incremental snapshots | Fewer input tokens per verified action without missing changed controls |
| 2 | Persistent browser worker | Lower warm-start latency with no state crossing profile boundaries |
| 3 | Verified interaction caching | Faster retakes with stale targets rejected before dispatch |
| 4 | Bounded recovery | More successful runs after delayed loads or moved controls with no duplicate actions |
| 5 | Visual fallback | More verified custom controls with uncertain targets left untouched |
| 6 | Authentication compatibility | More supported sign-in flows with human-supervised SSO and no login frames saved |
| 7 | Recording-aware planning | Fewer narration mismatches, unnecessary zooms and manual timing edits |
| 8 | Repeatable benchmarks | Comparable reports for latency, token use, task success and editing time |
| 9 | Browser adapters | An external agent can drive a verified recording while retaining the required policy checks |
| 10 | Expanded safety coverage | Zero prohibited requests reaching a controlled test server, with false blocks tracked separately |

An adapter for Browser Use, Stagehand or another agent is a design proposal. Do not document an attach API as available until it passes integration and safety tests.

## How to use this document at each release

**Primary measure** — the share of attempted tutorials that a reviewer accepts without manual correction. Count failed runs in the denominator. Reject any take with fabricated evidence, leaked credentials or a prohibited action.

1. Record the package versions, date, operating system, browser, model, resolution and test conditions. Separate local and hosted results.
2. Run the same read-only browser task across tools. Measure completion rate, median and p95 latency, agent input tokens and retries. Separate cold starts from warm sessions.
3. Run the full reference workflow with Showflow. Record editing minutes, narration mismatches, capture failures and retake time. Mark unsupported tasks separately.
4. Exercise blocked actions only against controlled local test endpoints. Never test with real purchases or funds.
5. Revisit the comparison using current official documentation. Link evidence for changed assessments and identify the next improvement.

| Review date and version | Workflow and runs | Accepted without correction | Largest source of rework | Evidence | Next decision |
| --- | --- | --- | --- | --- | --- |
| 0.1.19 baseline | Pending measurement | — | — | — | Establish baseline before claiming gains |
