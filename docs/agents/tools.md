# Python Agent tools

The Python `Agent` class uses built-in routes or a planner you supply. It does not call a language model by default. For copyable prompts, see [Use a coding agent](index.md). Run `showflow download` before the narrated examples.

## Offline skills and continuity

```python
from showflow import Agent, skill, preflight

print(skill.list_skills())
print(skill.read("showflow-record"))
created = skill.install("offline-skills")  # Optional standalone copy
agent = Agent(instructional_detail="beginner")
plan = agent.plan("Run a GitHub app locally", browser_only=True)
print(preflight(plan)["continuity"]["unsupported"])
print(agent.review(plan, observed=[])["missing"])
```

See the [CLI and evidence guide](skills.md) for recording capabilities and the review format.

## Intent and agent tools

```python
from showflow import Agent, Narration

agent = Agent(narration=Narration(voice="am_michael"))
agent.record(intent="Tour the installation documentation",
             sources=["https://docs.streamlit.io/get-started/installation"],
             output="installation.mp4")
```

The built-in documentation route is read-only. It ranks visible headings by intent, checks passages separately and records up to three sections. Supply canonical public HTTPS links. A trusted Python planner can use the live page for more involved tasks. The recorder includes no hosted language model. The planner receives the following keyword arguments.

```python
def direct(*, intent, sources, recorder, tools, docs):
    recorder.open(sources[0], caption="Overview", narration="Let's take a look.")
    print(tools.scan("Install"))
    # Choose a live locator, then call recorder.click(locator, ...).
    # docs(url, query, component) looks up an official passage off camera.

agent = Agent(planner=direct)
```

For the included CSV chart lesson on Linux, prepare native VS Code and Xvfb in the [desktop guide](../features/desktop.md). Create a virtual environment with the example dependencies. Set RECORDER_LESSON_ENV or pass env explicitly. The workflow checks the sample app, shows the code and terminal command, then launches Streamlit. It does not install packages on camera. Use a reviewed lesson for different app code.

```python
from showflow import Agent, Narration

agent = Agent(env=".lesson-env", narration=Narration(voice="am_michael"))
agent.record(intent="Create a Streamlit CSV bar chart in VS Code",
             sources=["https://docs.streamlit.io"], output="lesson.mp4")
```

For a custom verified lesson, supply lesson={"root": folder, "plan": plan_json, "verification": report_json}. The desktop route uses the lesson references.json for citations, checks source hosts and only runs trusted, verified files. The archive includes the example and setup scripts. The wheel expects desktop binaries separately. Run the JSON-lines tools below for an external agent supervising each action.

## Intent-led recording

Give the supervising agent the outcome, for example “Show how to install Streamlit locally and check that it works.” The agent chooses the route, actions, captions and success checks. The recorder exposes live browser tools and automatic pacing. The Python package has no embedded language model. Running `showflow agent` alone waits for an agent or JSON commands on stdin.

```sh
showflow agent "Show how to install Streamlit locally and check that it works" \
  --url https://docs.streamlit.io/ --output renders/Setup
```

See AGENTS.md for the decision loop and examples. A URL in the intent is also accepted. The default is an editable 4K 60fps Data Professor project with review. Use `--draft` to capture at 1080p 30fps, `--no-captions` or `--no-qa` as needed. A draft cannot regain source resolution through export. Use a new capture for native 4K.

The session accepts one JSON command per line. Find, observe, read, screenshot and check do not add scenes. The time an agent spends thinking stays out of the MP4. A recorded action invalidates earlier reference IDs. A pre-dispatch retry leaves the scene list unchanged. Each success updates the accepted plan, which can be replayed using `showflow record` on a compatible page. Saved CSS selectors depend on the layout. Inspect a changed page before replaying. A replay executes actions again. Use `showflow export` to edit footage without browser interactions.

### Official documentation and scene sources

The supervising agent chooses the official guide and API reference for each task, checks the target version and follows the relevant procedure. The `docs` tool opens a separate browser context without the recording session's cookies. Use a public HTTPS URL with no credentials or query parameters. Omit the query field to list headings and links, or provide an exact passage to retrieve a source ID. The optional version field is supplied by the agent. See AGENTS.md for the full workflow.

In `showflow agent` sessions, commands and code marked with backticks must appear in a retrieved passage before dispatch. An adapted example needs explicit source IDs and a written adaptation note. Set `"technical": true` and include `"sources": [1,2]` for technical explanations without code. Literal matching cannot determine whether a source is authoritative, whether a claim follows from it or whether a command will run. The supervising agent checks those separately. Avoid quoting private pages or secrets.

Citations travel with the accepted plan and editable timeline. When sources are present, recording and export write a .sources.json file next to the video with URLs, excerpts, retrieval dates, matches and adaptation notes. A changed caption sets caption_changed to true for review. Replays and offline exports preserve the original evidence without fetching it again. Recheck the official pages when changing versions, examples or claims. Legacy plans without sources continue to work.

### Automatic pacing

Agent sessions and line-based instructions default to `--pace natural`. Choose `brisk` for short demos or `guided` for slower explanations. Existing JSON recordings keep their previous fixed timing unless you set `"pace": "natural"` or pass the flag. Explicit hold and lead values take priority, as does an optional Pause instruction. The recorder budgets time for reading captions, commands, code lines and new pages, crediting the time already spent on motion. Reading holds use the video timeline. The bounded page-settling check runs separately. The recording JSON reports the lead, hold and reason per step.
