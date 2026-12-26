# Choose a recording method

**Start with [Recorder](GETTING_STARTED.md#quickstart)** for an editable browser walkthrough. Choose a different row when you already have a script or need to show a native application.

| What you want to show | Python entry point | Where it runs |
| --- | --- | --- |
| Page content with editable timing, captions and voiceover | [`Recorder()`](features/browser.md) | macOS, Windows, Linux |
| A browser tutorial that exports automatically on success | [`record()`](features/verification.md#record-and-verify-a-tutorial) | macOS, Windows, Linux |
| Your existing synchronous Playwright page with editable scenes | [`Recorder(page=page)`](features/browser.md#bring-a-playwright-page) | macOS, Windows, Linux |
| One real-time, silent MP4 from an existing page | [`record_page()` or `async_record_page()`](features/browser.md#record-an-existing-playwright-page) | macOS, Windows, Linux |
| A public Colab notebook | [`Recorder.open()`](tutorials/notebook.md) | macOS, Windows, Linux |
| VS Code and a live app with a movable divider | [`Recorder.layout()`](visual/layouts.md#record-a-complete-example) | Linux X11, macOS and Windows (0.1.17 preview) |
| An entire display, including real window controls | [`record_desktop()`](desktop-setup.md#desktop-capture) | Linux X11, macOS 15+ (0.1.17 preview) |
| A standalone shell | [`Recorder.open_terminal()`](desktop-setup.md#terminal-recording) | macOS 15+ or Linux X11 |

## Local or cloud?

Use your own computer for a browser recording. A Mac or Windows user can ask a coding agent to run a Linux desktop tutorial on a Linux cloud computer. Install Showflow and the target applications on the machine doing the recording. A cloud job can continue after you turn off your laptop if the machine and job stay active.

**Appearance and platform are separate.** Choosing a macOS-style frame on Linux changes the look of the recording. To show native Apple Terminal, [record it on a Mac](tutorials/mac-terminal.md).

## What should I keep?

Share the MP4 after checking for private information. Keep the [project folder](projects.md) to revise a Recorder export. Direct page and desktop captures produce a video without an editable timeline.

[Use a coding agent](agents/index.md) · [Compare settings](visual/index.md) · [Troubleshoot](troubleshooting.md)
