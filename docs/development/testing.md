# Testing Showflow

## Development loop

Follow the [checkout setup](https://github.com/dataprofessor/showflow/blob/master/CONTRIBUTING.md#set-up-a-checkout). Run focused tests during development and the full suite before handing off a change.

```sh
python -m unittest discover -s tests -p "test_readme_demos.py"
python -m unittest discover -s tests
git diff --check
```

The README test compares code snippets with the example files. Run the relevant example separately to check its behavior. The [CI workflow](https://github.com/dataprofessor/showflow/blob/master/.github/workflows/ci.yml) defines the supported Python and installed-wheel matrix. Record skipped tests and which platforms you actually used.

## Evaluate a fresh install

1. Start outside the checkout with a new [virtual environment](../GETTING_STARTED.md#create-a-virtual-environment), no source directory on `PYTHONPATH` and a fresh output folder. Note existing system tools and caches. Start timing before installing the package.
2. For the public release run `python -m pip install showflow`. For a candidate install the exact wheel path instead. Check `python -m pip check`, `showflow --version` and `python -c "import showflow; print(showflow.__file__)"`. The import should resolve inside the new environment.
3. Run `python -m playwright install chromium` and `showflow doctor`. Record the browser selected. The blank page check can pass even when a proxy blocks the live site. Keep certificate verification enabled.
4. Follow the [Quickstart](../GETTING_STARTED.md#quickstart) from the matching release. Check that the silent video reaches the tutorial chapter list. Measure time to first playable MP4 separately from narration. For the current checkout, keep `tutorial.project` and follow [Add local narration](../GETTING_STARTED.md#add-local-narration) to export `spoken.mp4` without replay.
5. Run `python /path/to/showflow/examples/to_gif.py tutorial.mp4` with your checkout path. Check the loop and compare the final frame with the MP4. Use a fresh folder for another run.

Inspect streams and decode each output. Repeat with the silent file and GIF. Listen for missing lines and timing drift in the narrated file.

```sh
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,duration -of json spoken.mp4
ffmpeg -v error -xerror -i spoken.mp4 -f null -
```

## Platform checks

- Run the [live browser and terminal examples](https://github.com/dataprofessor/showflow/blob/master/README.md#use-cases) using the documented dependencies. For the terminal example, verify the expected Sunday failure, CSV inspection and Friday result of 210 visits.
- Use [a private X11 display](../GETTING_STARTED.md#desktop-capture) for desktop tests. Some tests require `SHOWFLOW_TERMINAL_TEST=1`, GTK/VTE, Xvfb or desktop VS Code. Enable them only on a prepared machine. Check the [visual review steps](recording.md#visual-review).
- Test [Apple Terminal](../GETTING_STARTED.md#macos) on a Mac with permission to record. A macOS-style browser frame on Linux cannot verify this path.

## Check a release candidate

From a clean checkout with no previous files in `dist/`, run the following on Linux or macOS. On Windows pass the two explicit distribution paths to Twine.

```sh
python -m pip install build twine
python -m build
python -m twine check --strict dist/*
python scripts/check_dist.py
```

For the [wheel smoke test](https://github.com/dataprofessor/showflow/blob/master/scripts/smoke.py), copy `scripts/smoke.py` and `docs/PYPI.md` into a new empty directory outside the checkout. Review the two Python examples before running them. Activate a fresh environment with the built wheel, install Chromium, run `showflow download` and then `python smoke.py` from that directory. This uses the live Python docs and local speech data. Test fixtures in this script are strictly for automated checks.

Report OS, Python, Showflow, Playwright, browser and FFmpeg versions, install source, elapsed times, failures and workarounds. Keep sensitive logs private. These checks do not publish a release.
