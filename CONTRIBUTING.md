# Contributing to Showflow

Start with the [user guide](docs/GUIDE.md) to see what works today. Check [open issues](https://github.com/dataprofessor/showflow/issues) for related work and the [roadmap](https://github.com/dataprofessor/showflow/issues/5) for proposed features. For a new API or platform, describe the workflow and expected output in an issue before committing to an implementation.

## Set up a checkout

Fork the repository for contributions, clone your fork and create a branch from `master`. Work from the repository root. Use [Python 3.11–3.13 in a virtual environment](docs/GETTING_STARTED.md#create-a-virtual-environment) and install [FFmpeg and FFprobe](docs/GETTING_STARTED.md#install-ffmpeg).

```sh
python -m pip install -r requirements.txt -e .
python -m playwright install chromium
python -m pip check
showflow doctor
python -m unittest discover -s tests
```

The editable install picks up changes in `src/showflow`. A missing voice model is fine for silent recordings. Run `showflow download` for local narration. See [testing](docs/development/testing.md) for platform requirements and a clean wheel check.

## Find the right entry point

- Follow a recording from capture to export in the [architecture guide](docs/development/architecture.md).
- Read the [design decisions](docs/development/design-decisions.md) before changing defaults or platform behavior.
- Use the [competitive landscape](docs/development/competitive-landscape.md) to prioritize improvements and review release benchmarks.
- Use the [recording checklist](docs/development/recording.md) for a demo or a visual change. Published examples must show real software and actual output.

## Contribute with a coding assistant

Use the [startup checklist in AGENTS.md](AGENTS.md#start-a-contribution) to give a new session context. Replace the bracketed text with your task.

> Use the existing Showflow checkout or clone https://github.com/dataprofessor/showflow. Read AGENTS.md and CONTRIBUTING.md, review the development guides and GitHub roadmap, then continue work on [issue number or task]. Check existing progress before editing and report what you tested.

Review the resulting diff and test evidence yourself.

## Submit a change

1. Reproduce the problem and add a focused regression test where practical. Keep fixtures in tests. Use the issue forms for a bug report or feature request.
2. Update the affected guide, runnable example and README snippet together. Keep implementation details in the development guides.
3. Open a pull request against `master`. Explain the user-visible change, link the issue, list the checks you ran and call out skipped platforms. For visual changes, include sanitized frames or a short recording.
4. Check the [CI results](https://github.com/dataprofessor/showflow/actions/workflows/ci.yml). Maintainers handle [releases](docs/RELEASING.md) separately.

Keep credentials, private recordings, browser profiles and voice samples out of commits, logs and issue attachments. If a report needs sensitive details, contact the maintainer privately.

## Preview the documentation

From the repository root with Python 3.12, run the following in a virtual environment.

```sh
python -m pip install -r requirements-docs.txt
python scripts/docs_reference.py
zensical build --strict
python scripts/docs_markdown.py
python -m http.server 8000 --directory site --bind 127.0.0.1
```

The last command previews the published files at http://127.0.0.1:8000/. For live editing use `zensical serve`. After a build, `scripts/docs_markdown.py` adds Markdown downloads, `site/llms.txt`, `site/llms-full.txt` and `site/examples.json` and checks navigation against every built page.

List new tutorials and their required software, platform and outputs in `scripts/docs_examples.json`.

Edit pages in `docs/` and navigation in `zensical.toml`. For API pages, edit the explanations and examples in `scripts/docs_reference.py`. Regenerate `docs/reference.md` and `docs/api/` after changing public signatures. The [Documentation workflow](.github/workflows/docs.yml) builds the site and publishes it to GitHub Pages on relevant pushes to `master`. To publish manually, select **Actions → Documentation → Run workflow** on `master`. The repository's Pages source must be **GitHub Actions**.
