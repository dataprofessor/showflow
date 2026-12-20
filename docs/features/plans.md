# Recording plans

For CLI examples, run commands from the [repository root](../GETTING_STARTED.md#install-showflow) so the example plans are available.

## Plain-text walkthroughs

```sh
showflow instructions examples/plans/walkthrough.txt
showflow record examples/plans/walkthrough.txt --project
```

The first command prints the JSON plan without opening a browser. The second runs it. Start with Open and an HTTP(S) URL. Put one instruction on each subsequent line. Quoted names are exact visible text or accessible names. Supported instructions include the following.

```text
Open https://docs.streamlit.io/
Expect heading "Streamlit documentation"
Click "Setup and installation"
Expect heading "Install Streamlit"
Caption Open the installation guide.
Scroll to heading "Summary for experienced Python developers"
Caption Run `pip install streamlit`, then `streamlit hello` to test it.
```

Hover over and Fill are also supported. Use an optional role of link, button, heading, textbox or checkbox before the quoted name. Expect checks visibility after the preceding action or waits for initial readiness. Pause sets the preceding hold. Names must be unambiguous. Unsupported lines fail during parsing. This is a fixed command grammar. For complex selectors and checks use a JSON plan.

## Writing plans

Copy examples/plans/streamlit.json and change url, ready (initial locator), and steps. Optional timeout_ms defaults to 25000. The sample's hide rule visually suppresses a cookie banner without accepting it. Remove it for a different site.

Each step needs action and target. Supply a short one-line caption only if captions are enabled. Use a Playwright selector or an exact accessible role and name. A minimal example step is

```json
{"action":"fill","target":{"role":"textbox","name":"Name"},"value":"Ada","caption":"Enter a name."}
```

- click activates the target. Use path for a resulting URL pathname and expect for a visible result locator.
- fill checks the entered value. press takes a Playwright key such as Enter.
- scroll animates the nearest scrollable panel or the main window to the target and verifies viewport intersection.
- from_path optionally checks the current pathname before acting. If a fallback locator is provided, it is tried after 1.6 seconds without a visible primary match. Avoid ambiguous selectors. A failed check after dispatch stops execution to avoid submitting twice.
- lead and hold set reading time in seconds before and after the action. These are edit durations, so the browser need not idle. The output cuts directly from the hovered target to its verified outcome. Add explicit scroll steps for visible motion. Use positive durations.
