# How Showflow records a demo

Start with [the public exports](../../src/showflow/__init__.py). The choice of capture path determines whether a recording can be edited later.

| User goal | Entry point | What it saves |
| --- | --- | --- |
| Re-export a narrated or captioned browser lesson | `Recorder` with a URL or an existing Playwright page | Editable `.project` directory, then MP4 |
| Wrap an existing sync or async Playwright script | [record_page or async_record_page](../../src/showflow/playwright_record.py) | MP4 of the supplied page |
| Capture several windows on Linux | [record_desktop](../../src/showflow/desktop.py) | Silent MP4 of an X11 display |
| Drive a code lesson or a terminal | [Recorder.open_editor or open_terminal](../../src/showflow/session.py) | Desktop or terminal video through [Studio](../../src/showflow/studio.py) |

## Trace the browser Quickstart

1. [quickstart.py](../../examples/quickstart.py) names the project `tutorial`. [session.py](../../src/showflow/session.py) starts the browser or uses the caller's page. [browser_runtime.py](../../src/showflow/browser_runtime.py) probes Chromium with a blank screenshot. A successful probe says nothing about a particular site's availability.
2. [record.py](../../src/showflow/record.py) drives actions. [capture.py](../../src/showflow/capture.py) collects frames. [project.py](../../src/showflow/project.py) stores scene data and writes `project.json` and `timeline.json`. The session saves speech lines in `narration.json`. Keep the entire folder together.
3. [Project.load and export](../../src/showflow/api.py) read the saved project. [export.py](../../src/showflow/export.py) coordinates rendering with [pipeline.py](../../src/showflow/pipeline.py). For framing bugs check [camera.py](../../src/showflow/camera.py). For text contrast check [captions.py](../../src/showflow/captions.py).
4. [narration.py](../../src/showflow/narration.py) handles optional speech. [stock_voice.py](../../src/showflow/stock_voice.py) manages local Kokoro assets. [hosted_voice.py](../../src/showflow/hosted_voice.py) handles remote providers. Review [credentials.py](../../src/showflow/credentials.py) before changing provider or child process configuration.

To isolate a renderer bug, export the same project twice with one option changed. A problem already present in the captured frames usually needs a capture fix.

## Native applications

The [chart example](../../examples/live/capture_desktop.py) uses [a layout-specific helper](../../examples/live/chart_demo.py) on a prepared display. The separate Studio path can manage an isolated Linux display and launch applications. The [Apple Terminal backend](../../src/showflow/_apple_terminal.py) uses [Swift](../../src/showflow/terminal.swift) on macOS. It captures a dedicated terminal window. Choosing a browser frame or cursor style does not change which host APIs are available.

## Automation

[cli.py](../../src/showflow/cli.py) dispatches commands. [workflow.py](../../src/showflow/workflow.py) implements the Python `Agent` interface. [agent.py](../../src/showflow/agent.py) accepts JSON lines from a controller that observes the current page and chooses actions. See [recording guidance](recording.md) for source checks and review. Core recording works from Python alone.
