# Changelog

## 0.1.20

- [Guarded browsing](agents/browser.md) adds incremental snapshots, warm workers, verified replay, bounded recovery, local OCR and supervised single sign-on.
- Pace recorded actions around caption and narration text. Connect external planners through a guarded adapter and measure repeatable public reads.
- Expand local tests for stale controls, identity scope, profile isolation and denied actions.

### Also included from the 0.1.18 and 0.1.19 development builds

- [Capture selected macOS windows](NATIVE_CAPTURE.md), repair supported pointer overlays and export editable assets for HyperFrames.

- Add [guarded browser sessions](agents/browser.md), local encrypted profiles, login checks, read-only rehearsals and a JSON-lines driver.
- Verify intercepted HTTP responses and discard failed takes.

## 0.1.17

- Start [captions](visual/captions.md) at the bottom left with 42% background transparency. The bundled recording skill follows the same defaults.
- Open the Linux VS Code integrated terminal through Toggle Panel, select Terminal when needed and click the prompt before typing.

- [Review and repair](features/review.md#review-and-repair-a-recording) saved projects with bounded offline retries. Inspect standalone MP4s with `showflow review`.
- Preserve text or local WAV narration on browser retakes, align narration with `sync="auto"` and report per-pass rendering and QA costs.
- Choose from [100 Spectrum gradients](visual/spectrum.md). Window and background themes can differ.
- Apply macOS-style controls to managed VS Code windows. [Visual QA](features/review.md#window-consistency) checks editor layout and samples title bars for missing controls.
- Inspect host requirements with `showflow capabilities` or Python's `capabilities()`. Select a host automatically with `Recorder(backend="auto")`.
- Preview [managed VS Code and browser layouts](desktop-setup.md#managed-windows) on macOS and Windows. On macOS 15+, capture a named Apple Terminal alongside the editor or explicitly record the main display.

## 0.1.16

- Record a [five-window dashboard lesson](features/desktop.md#record-a-five-window-dashboard-tutorial) using native VS Code, standalone Bash and managed browser windows on Linux. Reuse prior previews, encode switches in parallel and optionally check sampled frames for credentials.
- Keep an app and a notebook open in separate [named browser windows](features/desktop.md#switch-between-a-web-app-and-a-notebook). Return without reloading and show Mission Control on each switch.
- Build a Streamlit chart in VS Code with a verified preview, linked spoken selections, prediction pause and recap. Choose an objective, audience, duration and source requirements.
- Plan 14 kinds of [lessons](features/teaching.md) and review stage order, reading time, explanations and visible results.
- Use the optional `words` extra for local Kokoro word timing, spoken cues within a single utterance and active-word captions.
- [Teach with instructor pacing](features/narration.md#give-viewers-time-to-follow-along), verified text selections, live browser pauses and narration synchronized to visible results.
- Reuse local Kokoro clips by opt-in, cache Mission Control renders and capture standalone Linux lesson terminals with one persistent frame reader.
- Show the window overview for switches between recorded windows, including return visits, while keeping actions in the same window continuous.

## 0.1.15

- Choose a modern, minimal or local custom Dock for Mission Control transitions. The two built-in styles use generic Tabler Icons under the MIT license.
- Mix 35 recorded keyboard samples by default with optional local overrides.
- Launch verified Streamlit lessons in standalone Bash when no editor scene is present. Keep the integrated terminal for VS Code walkthroughs and check the local URL before switching to the browser.

## 0.1.14

- Discover and install the offline `showflow-record` skill for Codex, Claude Code and compatible agents. Project links follow upgrades. Global discovery loads the current environment's instructions. Existing user edits are preserved.
- Plan a Git or ZIP route from repository discovery to a verified local application. Choose beginner, standard or advanced instructional detail.
- Check missing transitions, declared prerequisites, shortcuts and unsupported surfaces before recording. Review ordered evidence separately after capture.

Planning uses keyword and stage rules. No model, shell execution or remote installation is triggered by planning. Review still requires a person or agent to check the actual recording.
