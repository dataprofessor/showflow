# Record a complete tutorial with an agent

Showflow 0.1.16 bundles an offline [Agent Skill](https://agentskills.io/specification). The skill teaches an agent how to plan, record and review a walkthrough. Python and CLI planning also work without an agent or model.

## Install in a project

Start in your project directory with [Python and FFmpeg](../GETTING_STARTED.md). Install Showflow in an activated virtual environment.

```sh
python -m pip install --upgrade showflow
python -m playwright install chromium
showflow doctor
showflow skills
```

With uv, use `uv pip install --upgrade showflow` in the same environment. Run the installation command from the intended project root. Review the destinations before confirming. Start a fresh agent session in that project and explicitly ask for `showflow-record`. Some agents support `/showflow-record`.

> Use showflow-record to teach a beginner how to run https://github.com/dataprofessor/streamlit locally. Inspect the README and locate the deploy-ml-model app. Check the OS, supported Python version and dependencies. Show one acquisition path, the project directory and assets, environment creation and activation, installation and launch. Keep the terminal URL visible, then open it and verify a prediction. Use real software and native instructional captions. If a required surface is unavailable, report the gap. Return the MP4 and your evidence for each transition.

Use a machine with [desktop capture](../features/desktop.md) for shell and IDE steps. A supervised browser session alone cannot record terminal commands. Review untrusted code before executing it.

## CLI reference

| Command | Effect |
| --- | --- |
| `showflow skills` | Confirm installation of project links |
| `showflow skills --yes` | Install without prompting after authorization |
| `showflow skills --global` | Install a discovery skill for all projects |
| `showflow skills -g -y` | Install globally without prompting |
| `showflow skills --agent claude` | Target only Claude Code. Use `--agent codex` for the shared agent directory |
| `showflow skills --list` | List bundled skills offline |
| `showflow skills --show showflow-record --full` | Print the instructions and references without installing |
| `showflow skill --install DIRECTORY` | Copy an independent snapshot with supporting files |

The singular command remains compatible. Bare `showflow skill` lists skills. Legacy `showflow skill --install --agent codex` and `--agent claude` copy standalone snapshots. The Python `skill.install(directory)` API also makes independent copies.

### How updates work

- **Project mode** links [the shared agent directory](https://developers.openai.com/codex/skills/) at `.agents/skills/` to Showflow's installed skill. [Claude Code](https://code.claude.com/docs/en/skills) also gets a link in `.claude/skills/` when detected via its executable or configuration directory. Add the printed entries to `.gitignore`. Links point to local paths. Upgrading in the same environment updates the skill. To change environments, inspect and remove only the old link, then rerun the command. Editing a link edits the package itself. Choose a standalone snapshot for customization.
- **Global mode** puts a small discovery skill in the same directories under your home folder. It tells the agent to read guidance from the active project's trusted Showflow CLI. Activate the intended environment first. No Python package paths are pinned. On machines without link permissions, project mode uses this loader inside the project, without expanding to global scope.
- **Existing files** are skipped. If you already installed a snapshot, compare and back up customizations before moving it aside and installing a link. Interactive `showflow doctor`, `record`, `demo`, `agent` and `tutorial` commands can refresh an older unmodified global loader and suggest setup for detected agents. This maintenance is disabled in non-interactive shells, in CI and with `SHOWFLOW_HEADLESS=1`.

Installing the Python package alone never modifies agent folders. An agent running without a terminal must use `--yes` for a linked or global installation.

## Check transitions

```sh
showflow tutorial plan "Run a GitHub Streamlit app locally via ZIP" --instructional-detail beginner --output plan.json
showflow preflight plan.json
```

Add `--browser-only` to the plan command to reveal unsupported steps. The live `showflow agent` command uses browser-only planning. Both accept `--instructional-detail beginner`, `standard` (default) or `advanced`. A preferences file can set the top-level key `instructional_detail`. Beginner adds navigation guidance. Advanced shortens setup explanations while retaining commands and verification.

An outline describes objectives. Inspect actual files and official docs to choose commands. Preflight checks the order of stages in `scenes` or `outline` against `workflow`. It reports structural readiness only. No application is launched. Keep [browser plans](local.md) separate for live target inspection.

For example, save this incomplete plan as `gap.json` and run `showflow preflight gap.json`. Expect a nonzero exit and missing setup steps.

```json
{"scenes":[{"url":"https://github.com/dataprofessor/streamlit"},{"url":"http://localhost:8501"}]}
```

Keep stable stage IDs when editing an outline. Use `"role": "preview"` or `"role": "recap"` on non-teaching scenes. List prerequisites already met in `"completed_before": ["repository", "clone"]` and intentional shortcuts in `"abbreviated": ["inspect"]` at the plan root. Disclose both to viewers. Neither counts as observed evidence.

## Review a recording

Check the exported frames and terminal transcript. Create `observed.json` as an array of objects in playback order. For each visible step supply its `stage`, `surface` and `evidence` describing what was visible and when. Omit anything you could not verify. Run the following command.

```sh
showflow tutorial review plan.json observed.json
```

A nonzero status flags missing, unsupported or unverified stages. The review checks the order and presence of your evidence. It cannot validate the truth of a description or infer success from pixels. Browser agent and verified lesson recording reports include a conservative continuity check. Review observations separately when the recorder cannot establish a result. The verified lesson terminal only supports the reviewed launch, so use separate terminal capture for setup.
