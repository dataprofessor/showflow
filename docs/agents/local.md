# Local recording plans and MCP

**Since 0.1.12.** Use these tools on the computer that runs Chromium. The Python and CLI paths work without a model, account or MCP server.

## Check a walkthrough before recording

From a [Showflow checkout](https://github.com/dataprofessor/showflow), activate a Python 3.11–3.13 virtual environment and [install FFmpeg and FFprobe](../GETTING_STARTED.md#install-ffmpeg). Then run:

```sh
python -m pip install --upgrade showflow
python -m playwright install chromium
showflow preflight examples/plans/python-tutorial.json
showflow preflight examples/plans/python-tutorial.json --inspect
```

The first command that runs preflight checks the plan, Python, FFmpeg, FFprobe, caption fonts and a Chromium launch. The second also visits the starting page. It checks the Tutorial link without clicking it. The heading on the next page stays **deferred**. A blocked target fails the check. Readiness cannot establish that later actions will work.

You can also build a plan in Python. The dry run checks local tools without visiting the site or writing a project. Inspection is a separate opt-in network request.

```python
import showflow as sf

with sf.record("tutorial.mp4", dry_run=True) as draft:
    draft.open("https://docs.python.org/3/")
    draft.click("css=a[href='tutorial/index.html']:visible >> nth=0",
                path="/3/tutorial/index.html")
    draft.show("css=h1")

print(draft.report)
print(sf.preflight(draft.plan, inspect=True))
```

For a [full rehearsal](../features/verification.md#rehearse-and-check-a-walkthrough), use `sf.preflight(draft.plan, follow=True)`. This visits approved destinations directly, so use it only on public, read-only pages.

This restricted format supports one URL, optional `ready` selector, `fps`, `resolution`, and up to 50 steps. Use `show`, `scroll` or `click`, a Playwright selector in `target`, and optionally `caption` and `expect` (a visible selector). Each click requires the exact destination `path`. See the [working plan](https://github.com/dataprofessor/showflow/blob/master/examples/plans/python-tutorial.json). General CLI plans, custom Python and shell commands are outside this format.

## Connect a local coding agent

Install the optional MCP adapter on the same host as the browser.

```sh
python -m pip install --upgrade "showflow[mcp]"
```

Review the plan before adding it to your client's **stdio** configuration. Replace all three paths with absolute paths on the recording computer. Use the virtual environment's `Scripts/showflow.exe` on Windows.

```json
{
  "mcpServers": {
    "showflow": {
      "command": "/path/to/.venv/bin/showflow",
      "args": [
        "mcp",
        "--plan", "/path/to/showflow/examples/plans/python-tutorial.json",
        "--output", "/path/to/private/recordings"
      ]
    }
  }
}
```

The client launches the server locally with no listening port. Repeat `--plan` for additional reviewed plans with unique filenames. Showflow reads them once at startup. Keep the client running while a job is active. On managed networks the client may need the same proxy and trust settings as your working terminal.

```text
Use Showflow to check readiness and inspect the python-tutorial plan.
Wait for the inspection job to complete and check its result. If ready,
record it, poll status and review the completed job. Report the MP4
path, which outcomes were verified and any visual review issues.
Stop if blocked. Do not substitute content or repeat failed actions.
```

| Tool | Purpose |
| --- | --- |
| `showflow_preflight` | List approved plan names and local checks |
| `showflow_inspect` | Inspect the start page of a named plan |
| `showflow_record` | Run a named plan in a new browser and export a silent MP4 |
| `showflow_status` | Poll a job ID for progress, results and the output directory |
| `showflow_pause` | Pause before the next action or export. Set `paused=false` to resume |
| `showflow_stop` | Stop the worker. A partial recording may remain on disk |
| `showflow_review` | Read the completed capture's visual review without screenshots |
| `showflow_redact` | Run local Tesseract masking and create a separate MP4 |
| `showflow_replace_scene` | Export a corrected video using a scene from another completed recording |

Inspection, recording, redaction and replacement return job IDs. Run one worker at a time. Only completed recordings from this session can supply source files. Stopping cannot undo an action. If an instruction changes, stop and choose a revised approved plan or replace a scene with fresh footage.

### Safety boundaries

Use trusted public pages. The adapter restricts browser input to the approved plan, checks same-origin navigation links again after hover, blocks non-GET/HEAD requests and disables service workers, WebSockets and downloads. Websites can execute JavaScript and GET requests can have side effects. These checks cannot guarantee a read-only site. Do not approve a URL that performs a transaction.

The server captures only its own page. It cannot record other desktop windows, run arbitrary scripts or send commands to a shell. Keep output private. Agents receive local paths and reports. Client providers may receive those results. The [privacy guide](../features/privacy.md) covers detection limits.

## Measure a real run

```sh
showflow benchmark recordings/python-1080 --resolution 1080p --fps 30
showflow benchmark recordings/python-4k --resolution 4k --fps 60
```

Use fresh directories. Both commands open the official Python docs and follow the Tutorial link. Inspect `recording.mp4`, `review.json` and `benchmark.json`. The real-time factor divides wall time through export by movie duration. Lower is faster. Run several times with the same hardware, network, browser and settings. Keep the first run separate when comparing warm runs.
