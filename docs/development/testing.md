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

For an automated check of the published version, use a clean virtual environment with the version from `pyproject.toml` installed from PyPI. Install Chromium, run `showflow download`, then run `python scripts/check_quickstart.py` from the checkout. The script uses an isolated Python interpreter and a temporary output folder. It checks for the project manifest, decodes both videos and verifies that only the second has audio. Inspect frames separately for content and timing.

Inspect streams and decode each output. Repeat with the silent file and GIF. Listen for missing lines and timing drift in the narrated file.

```sh
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,duration -of json spoken.mp4
ffmpeg -v error -xerror -i spoken.mp4 -f null -
```

## Platform checks

- Run the [live browser and terminal examples](https://github.com/dataprofessor/showflow/blob/master/README.md#use-cases) using the documented dependencies. For the terminal example, verify the expected Sunday failure, CSV inspection and Friday result of 210 visits.
- Use [a private X11 display](../desktop-setup.md#desktop-capture) for desktop tests. Some tests require `SHOWFLOW_TERMINAL_TEST=1`, GTK/VTE, Xvfb or desktop VS Code. Enable them only on a prepared machine. Check the [visual review steps](recording.md#visual-review).
- Test [Apple Terminal](../desktop-setup.md#macos) on a Mac with permission to record. A macOS-style browser frame on Linux cannot verify this path.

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

## Browser performance regression check

Run `python scripts/benchmark_browser.py --runs 3` on an idle machine with Chromium, FFmpeg and access to the Python documentation. The benchmark alternates capture order, selects a real function name and exports at 60 fps in both 1080p and 4K. It reports screenshot count, capture time excluding page startup, export time, playback frames and QA flags. It fails on a wrong selection, a QA warning, more than one frame of playback drift or a median fast-to-natural capture ratio above 1.10. Use `--max-ratio` to set the limit on a calibrated host. Compare results on the same host and page revision.

For the mixed desktop test, prepare the Linux desktop and VTE dependencies, then run `SHOWFLOW_TEST_MIXED=1 python -m unittest discover -s tests -p test_multi_window.py`. For an end-to-end benchmark follow the [dashboard setup](../features/desktop.md#record-a-five-window-dashboard-tutorial) and run `python scripts/benchmark_windows.py renders/benchmark --env .lesson-env`. It records once, exports draft, final and cached versions, and saves elapsed times, QA counts and Linux peak RSS in KiB. Process and largest child peaks are cumulative high-water marks, not simultaneous total memory. The final run includes an additional OCR check. Compare worker counts using separate output directories.

For the live paired-editor regression, set `SHOWFLOW_PAIR_ENV` to a Python environment containing Streamlit. With the Linux desktop tools available and local port 8592 free, run `python -m unittest discover -s tests -p test_paired.py`. This edits a real disposable app, rejects a stale result, verifies the rerun and checks browser identity and dimensions after expansion.
