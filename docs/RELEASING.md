# Releasing Showflow

Keep releases on 0.1.x until the owner changes the version policy. Increment the patch in `pyproject.toml` for each published release. Never reuse a version already on PyPI.

## 0.1.16 release checks

Verify narration start and end against the selected text. Check live pauses, cold and cached exports, a complete terminal launch and the Mission Control transition between real windows. Confirm the terminal frame reader ships in both archives.

## 0.1.15 release checks

Verify all 35 keyboard samples, eight generic Dock icons and the Tabler MIT notice in both distributions. Test modern and minimal exports without local assets. Confirm the custom sheet stays outside the package. Review standalone and integrated terminal launches.

## 0.1.14 release checks

Review the [changelog](changelog.md). Verify skill resources in both archives, offline installation, project symlink upgrades, global loader refresh and preservation of user edits. Check a ZIP and a Git plan, a browser-only warning and an evidence review. Review the example recording before authorizing publication.

## 0.1.13 release checks

Verify the compact default, structured lower thirds, theme previews, project re-export and reading-time warnings. Check the exported subtitles against the final scene clock. Run both `examples/lesson.py` and `examples/caption_themes.py` in a fresh output directory. Keep test videos and voice assets out of the distributions.

## 0.1.12 release plan

Target one release for the recording improvements below. The [desktop platform roadmap](https://github.com/dataprofessor/showflow/issues/5) tracks separate work.

Implemented in the development checkout

- [x] Fit browser content automatically with `zoom="auto"`.
- [x] Reject unchanged click outcomes in strict mode.
- [x] Rehearse read-only steps before recording and flag missing or obstructed controls.
- [x] Coordinate page zoom and camera framing around the main content.
- [x] Position the cursor over the intended scrollable panel and verify that panel moved.
- [x] Check exports for blank frames, clipped targets, abrupt zooms and cursor jumps.
- [x] Re-record a selected scene without repeating completed actions.
- [x] Adjust reading time for text, code and charts.
- [x] Combine interaction verification, privacy findings and visual checks in one report.

Before publishing, test the combined workflow on real sites, review a 4K recording at 60 fps and complete the release checks below.

## One-time setup

1. Create the GitHub environment `pypi` under repository settings. Restrict deployments to the default branch and configure a required reviewer.
2. On [PyPI](https://pypi.org/manage/account/publishing/), add a pending GitHub publisher for `showflow`. For an existing project use its Publishing settings.
3. Set owner to `dataprofessor`, repository to `showflow`, workflow to `publish.yml` and environment to `pypi`. GitHub Actions uses short-lived credentials through Trusted Publishing.

## Verify and publish

Review [the PyPI description](https://github.com/dataprofessor/showflow/blob/master/docs/PYPI.md), the license notices and the version before dispatching **Publish Showflow** on the default branch.

- Leave **production** unchecked for a dry run. The reusable Checks workflow runs the tests, builds both distributions, validates their contents, and installs the wheel on Linux, Windows and macOS. Download the `distributions` artifact for local review.
- For an authorized release, select **production**. The workflow repeats those checks and sends that run’s tested artifacts directly to PyPI after the environment approval. Pushes, tags and pull requests never publish.
- Verify the version and description on PyPI. Install the exact version in a fresh virtual environment, install Chromium, then run `showflow doctor` and the [quickstart](https://github.com/dataprofessor/showflow/blob/master/README.md#quickstart).
