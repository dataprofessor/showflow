# Use Showflow with a coding agent

Codex or Claude Code can plan and run a Python script on the computer where it has access. Showflow handles capture and export. For a manual workflow, use the [Python Quickstart](../GETTING_STARTED.md#quickstart).

For read-only automation and saved sign-ins, see [Guarded browser sessions](browser.md).

## Read these docs as Markdown

Start with [llms.txt](https://dataprofessor.github.io/showflow/llms.txt) for an index of every page grouped by task. Every page also has a **Markdown** link. Read the [installation guide](../GETTING_STARTED.md), then choose the [Recorder API](../api/recorder.md), [desktop workflow](../features/desktop.md) or [verification checks](../features/verification.md) for your task.

For tools with a larger context window, [llms-full.txt](https://dataprofessor.github.io/showflow/llms-full.txt) contains every guide in one file. [examples.json](https://dataprofessor.github.io/showflow/examples.json) lists platforms, prerequisites, expected outputs and the Showflow version targeted by each walkthrough. Check the installed version before copying a newer API. Use the targeted page from the index when you only need one task. For named windows, check for Showflow 0.1.16 or later before you begin.

Copy this prompt and replace the bracketed goal.

```text
Use https://dataprofessor.github.io/showflow/llms.txt to find the relevant
Showflow Markdown guides for [my recording goal]. Check showflow --version,
the host OS and showflow doctor before choosing a capture method. Tell me
if a documented feature needs a different version or a Linux desktop.
Record the real workflow, verify the visible outcome and inspect the export
for exposed secrets. Return the video, the script and any checks you skipped.
```

## Choose an integration

[Check a recording plan and connect a local MCP client →](local.md)

[Install the bundled skill and check for skipped steps →](skills.md)

## Recording instructions

```text
Inspect the live target and check the relevant official documentation first.
Record only the actual browser, application or shell. Keep strict checks on.
Verify the destination, visible result or shell output of each important action.
Never replace a missing target with mock HTML, intercepted responses, generated
screenshots or invented output. Stop and report any blocker. Do not repeat
actions with external effects. Inspect exported frames and QA warnings before
sharing. Report which outcomes you verified and what remains uncertain.
```

See [verified recordings](../features/verification.md) for the capture checks and their limits.

## Installation prompt

Paste this prompt into Codex or Claude Code on the computer that will run the recording.

```text
Set up Showflow for browser recording on this computer. Detect my OS
and use Python 3.11–3.13 in a project virtual environment. Create one
if needed. Install any missing prerequisites, including FFprobe and
FFmpeg with libx264 and drawtext. On Linux, check Chromium dependencies.

In the activated environment, run:
python -m pip install showflow
python -m playwright install chromium
python -m pip check
showflow doctor

Fix any failures and rerun the checks. Skip optional voice downloads.
Tell me what passed, what’s still blocked and how to reactivate the environment.
```

## Recording prompt

```text
Use Showflow to record the official Python docs at https://docs.python.org/3/.
Open Tutorial and show the chapter list. Choose the timing automatically.
Save a silent 1080p MP4 and keep the editable project. Verify the final
frame, then return the file paths and the Python script.
```

For a different demo, specify the real URL or application, the result viewers should see and the output format. Keep credentials and private windows out of the capture.

## Choose the computer

- **Browser** — Use macOS, Windows or Linux with Chromium.
- **Editor and browser together** — In 0.1.17, check `showflow capabilities` for `side_by_side` and follow [managed windows setup](../desktop-setup.md#managed-windows). In 0.1.16 use a private Linux X11 display. From a Mac or Windows PC you can ask an agent to run the [VS Code tutorial](../tutorials/streamlit.md) on a Linux cloud machine. A job can continue with your laptop off if that machine and job remain active.
- **Apple Terminal** — Use a compatible Mac and [Showflow 0.1.10 or later](../GETTING_STARTED.md#install-showflow).

[More prompts](../tutorials/index.md) · [Python Agent tools](tools.md)
