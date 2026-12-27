from contextlib import chdir, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from showflow import Agent, preflight, skill
from showflow.cli import main
from showflow.preferences import load_profile


class Skills(unittest.TestCase):
    def cli(self, *args):
        with redirect_stdout(StringIO()) as out:
            main(["skill", *args])
        return out.getvalue()

    def test_discovery(self):
        self.assertIn("showflow-record", skill.list_skills())
        self.assertIn("bottom-left placement and 42% background transparency", skill.read("showflow-record"))
        self.assertEqual(self.cli(), self.cli("--list"))
        self.assertEqual(skill.read("showflow-record"), self.cli("--show", "showflow-record"))
        self.assertIn("references/workflows.md#platform-consistency", skill.read("showflow-record"))
        with self.assertRaises(ValueError):
            skill.read("../showflow-record")

    def test_install_and_preserve(self):
        with TemporaryDirectory() as tmp, chdir(Path(tmp).resolve()):
            self.cli()
            self.assertFalse(Path(".agents").exists())
            for agent, parent in (("codex", ".agents"), ("claude", ".claude")):
                root = Path(parent, "skills")
                self.cli("--install", "--agent", agent)
                file = root / "showflow-record/SKILL.md"
                self.assertEqual(file.read_text(), skill.read("showflow-record"))
                self.assertTrue((file.parent / "references/workflows.md").is_file())
                file.write_text("mine")
                self.assertIn("Skipped existing", self.cli("--install", str(root)))
                self.assertEqual(file.read_text(), "mine")
            self.assertTrue(skill.install("custom"))
            self.assertEqual(skill.install("custom"), [])

    def test_link(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp).resolve()
            try:
                (target / "link").symlink_to(target, target_is_directory=True)
            except OSError:
                self.skipTest("Cannot create symlinks")
            with self.assertRaises(ValueError):
                skill.install(target / "link")
            self.assertFalse((target / "showflow-record").exists())


class Continuity(unittest.TestCase):
    goal = "Run a Streamlit app from GitHub locally"

    def test_routes(self):
        for method, required, excluded in (("Git", ["clone"], "extract"), ("ZIP", ["download", "extract"], "clone")):
            plan = Agent().plan(self.goal + " via " + method)
            self.assertEqual(plan["workflow"], ["repository", *required, "navigate", "inspect",
                             "environment", "activate", "dependencies", "launch", "confirm", "localhost", "verify"])
            self.assertNotIn(excluded, plan["workflow"])
            self.assertTrue(preflight(plan)["ready"])
            self.assertEqual(plan, Agent().plan(self.goal + " via " + method))
            self.assertNotIn("scenes", plan)

    def test_gap(self):
        plan = {"scenes": ["Browse GitHub repository", "Open localhost:8501"]}
        report = preflight(plan)
        self.assertFalse(report["ready"])
        self.assertIn("Navigate to the application directory", report["continuity"]["missing"])
        self.assertEqual(report["actions_executed"], 0)
        for role in ("preview", "recap"):
            plan["scenes"][1] = dict(role=role, url="http://localhost:8501")
            self.assertTrue(preflight(plan)["ready"])

    def test_browser(self):
        plan = Agent().plan(self.goal, browser_only=True)
        self.assertIn("dependencies", plan["continuity"]["unsupported"])
        self.assertFalse(preflight(plan)["ready"])
        self.assertNotIn("localhost", plan["continuity"]["unsupported"])
        self.assertFalse(Agent().plan("Tour the Python documentation")["requires_execution"])

    def test_review(self):
        agent = Agent()
        plan = agent.plan(self.goal)
        self.assertTrue(agent.review(plan, plan["outline"])["unverified"])
        self.assertTrue(agent.review(plan, [])["missing"])
        observed = [{**step, "evidence": "00:01 checked output"} for step in plan["outline"][1:]]
        self.assertFalse(agent.review(plan, observed)["missing"])
        self.assertTrue(agent.review(plan, observed[::-1])["missing"])
        plan.update(completed_before=["repository"], abbreviated=["clone"])
        check = agent.review(plan, observed[2:])
        self.assertEqual(check["completed_before"], ["repository"])
        self.assertEqual(check["abbreviated"], ["clone"])
        self.assertFalse(check["missing"])
        observed[-1]["surface"] = "terminal"
        self.assertIn("verify", agent.review(plan, observed)["unverified"])

    def test_agent_caption_defaults(self):
        recording = load_profile()["recording"]
        self.assertEqual(recording["caption_align"], "bottom-left")
        self.assertEqual(recording["caption_transparency"], .42)

    def test_detail(self):
        with self.assertRaises(ValueError):
            Agent(instructional_detail="invalid")
        with TemporaryDirectory() as tmp:
            path = Path(tmp, "plan.json")
            main(["tutorial", "plan", self.goal, "--output", str(path), "--instructional-detail", "beginner"])
            self.assertTrue(json.loads(path.read_text())["continuity"]["optional"])
            path.write_text('{"instructional_detail":"advanced"}')
            self.assertEqual(load_profile(path)["instructional_detail"], "advanced")

    def test_developer_goals(self):
        for intent, stage in [("Run Python script", "run"), ("Open Colab notebook", "kernel"),
                              ("Run FastAPI", "endpoint"), ("Train ML model", "evaluate"),
                              ("Use saved model", "schema"), ("Use an API", "credentials"),
                              ("Start Docker", "container"), ("Deploy app", "deploy")]:
            self.assertIn(stage, Agent().plan(intent)["workflow"])

    def test_realistic_paths(self):
        plan = Agent().plan("Run https://github.com/dataprofessor/streamlit/tree/main/deploy-ml-model/app locally")
        self.assertIn("localhost", plan["workflow"])
        self.assertNotIn("deploy", plan["workflow"])
        self.assertEqual(Agent().plan("Clone a GitHub repo")["workflow"][-1], "inspect")

    def test_review_cli(self):
        with TemporaryDirectory() as tmp, chdir(Path(tmp).resolve()), redirect_stdout(StringIO()) as out:
            main(["tutorial", "plan", self.goal, "--output", "plan.json"])
            Path("review.json").write_text("[]")
            self.assertEqual(main(["tutorial", "review", "plan.json", "review.json"]), 1)
            self.assertIn("dependencies", out.getvalue())

    def test_observation_requires_actual_result(self):
        from types import SimpleNamespace
        from showflow.continuity import capture_observation
        page = SimpleNamespace(url="https://example.org")
        workspace = SimpleNamespace(launched=False)
        step = dict(surface="terminal", launch=True, stage="launch")
        self.assertNotIn("stage", capture_observation(page, step, workspace))
        workspace.launched = True
        self.assertEqual(capture_observation(page, step, workspace)["stage"], "launch")
        page.url = "http://127.0.0.1:5000/private"
        row = capture_observation(page, {"stage": "verify"}, None)
        self.assertEqual(row["stage"], "localhost")
        self.assertNotIn("private", str(row))
        with self.assertRaises(ValueError):
            Agent().review(Agent().plan(self.goal), None)

    def test_starting_point_and_preview(self):
        plan = Agent().plan("Launch a Streamlit app from an already-cloned GitHub repository")
        self.assertEqual(plan["continuity"]["completed_before"], ["repository", "clone"])
        self.assertEqual(plan["outline"][1]["stage"], "navigate")
        plan["outline"].insert(0, {"url": "http://localhost:8501", "role": "preview"})
        self.assertTrue(preflight(plan)["ready"])
        self.assertEqual(Agent().plan("Run a Streamlit ML model from GitHub locally")["workflow"][-1], "verify")

    def test_supervisor_receives_browser_limit(self):
        from unittest.mock import patch
        with TemporaryDirectory() as folder, patch("showflow.agent.run") as run, patch("showflow.agent.emit") as emit:
            main(["agent", "Run this app locally", "--url", "https://github.com/dataprofessor/streamlit",
                  "--instructional-detail", "beginner", "--output", str(Path(folder, "demo.mp4"))])
            plan = json.loads(Path(folder, "demo.plan.json").read_text())
            self.assertEqual(run.call_args.args[0]["teaching_plan"], plan)
            self.assertEqual(plan["instructional_detail"], "beginner")
            self.assertIn("launch", emit.call_args_list[0].kwargs["unsupported"])


class Activation(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        self.patch = patch
        root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.home = root / "home"
        self.home.mkdir()
        self.project = root / "project"
        self.project.mkdir()
        self.enterContext(chdir(self.project))
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.enterContext(patch("showflow.skill.shutil.which", return_value=None))
        self.enterContext(patch.dict("os.environ", {"CI": "", "SHOWFLOW_HEADLESS": ""}))
        self.enterContext(redirect_stdout(StringIO()))
        self.file = Path(".agents/skills/showflow-record/SKILL.md")

    def test_prompt_and_noninteractive(self):
        with self.patch("sys.stdin.isatty", return_value=True), self.patch("builtins.input", return_value="n"):
            main(["skills"])
        self.assertFalse(self.file.exists())
        with self.patch("sys.stdin.isatty", return_value=False), self.patch("sys.stderr", StringIO()):
            with self.assertRaises(SystemExit):
                main(["skills"])
        self.assertFalse(self.file.exists())
        with self.patch("sys.stdin.isatty", return_value=True), self.patch("builtins.input", return_value="yes"):
            main(["skills"])
        self.assertTrue(self.file.exists())

    def test_link_follows_upgrade_and_detects_claude(self):
        source = self.home / "package"
        source.mkdir()
        (source / "SKILL.md").write_text("old")
        (self.home / ".claude").mkdir()
        with self.patch.object(skill, "_bundles", return_value={"showflow-record": source}):
            main(["skills", "--yes"])
            if not self.file.parent.is_symlink():
                self.skipTest("Links not supported")
            (source / "SKILL.md").write_text("updated")
            self.assertEqual(self.file.read_text(), "updated")
            self.assertEqual(Path(".claude/skills/showflow-record/SKILL.md").read_text(), "updated")
            self.assertFalse(Path(".gitignore").exists())

    def test_preserve_snapshot(self):
        skill.install(".agents/skills")
        self.file.write_text("custom")
        main(["skills", "-y"])
        self.assertEqual(self.file.read_text(), "custom")
        self.assertFalse((self.home / self.file).exists())

    def test_global_and_full_output(self):
        main(["skills", "-g", "-y"])
        loader = self.home / self.file
        self.assertFalse(self.file.exists())
        self.assertIn("showflow skills --show showflow-record --full", loader.read_text())
        with redirect_stdout(StringIO()) as out:
            main(["skills", "--show", "showflow-record", "--full"])
        self.assertIn("Repository to localhost", out.getvalue())
        self.assertIn("Capture and review", out.getvalue())
        self.assertIn("### Spectrum backgrounds", out.getvalue())
        self.assertIn("control_samples", out.getvalue())
        self.assertIn("### Platform consistency", out.getvalue())
        self.assertIn("red, yellow and green controls", out.getvalue())
        loader.write_text("keep mine")
        main(["skills", "--global", "--yes"])
        self.assertEqual(loader.read_text(), "keep mine")

    def test_no_symlink_privilege(self):
        with self.patch.object(Path, "symlink_to", side_effect=PermissionError(1, "denied")):
            main(["skills", "--yes"])
        self.assertIn("--full", self.file.read_text())
        self.assertFalse((self.home / self.file).exists())

    def test_maintenance(self):
        main(["skills", "-g", "-y"])
        loader = self.home / self.file
        original = loader.read_bytes()
        with self.patch.object(skill, "_DISCOVERY_REVISION", 2), self.patch("sys.stdin.isatty", return_value=True), self.patch("sys.stderr.isatty", return_value=True):
            with self.patch.dict("os.environ", {"CI":"true"}):
                skill.suggest()
            self.assertEqual(loader.read_bytes(), original)
            skill.suggest()
            self.assertNotEqual(loader.read_bytes(), original)
            edited = original.replace(b"trusted", b"custom")
            loader.write_bytes(edited)
            skill.suggest()
            self.assertEqual(loader.read_bytes(), edited)

    def test_suggest_only(self):
        (self.home / ".codex").mkdir()
        with self.patch("sys.stdin.isatty", return_value=True), self.patch("sys.stderr") as err:
            err.isatty.return_value = True
            skill.suggest()
            self.assertIn("showflow skills", str(err.write.call_args_list))
        self.assertFalse(self.file.exists())
        self.assertFalse((self.home / self.file).exists())
