"""Optional stdio adapter. All browser operations run in isolated child processes."""

import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from .credentials import child_env
from .planning import validate_plan


def worker():
    from .api import Project
    from .planning import capture, preflight
    from .privacy import redact_video

    request = json.load(sys.stdin)
    task = request["task"]

    def progress(n):
        Path("next.tmp").write_text(str(n))
        Path("next.tmp").replace("step")

    def checkpoint():
        if Path("pause").exists():
            Path("paused").touch()
            try:
                while Path("pause").exists():
                    time.sleep(0.15)
            finally:
                Path("paused").unlink(missing_ok=True)

    if task == "record":
        result = capture(request["plan"], Path.cwd(), progress, checkpoint)
    elif task == "inspect":
        result = preflight(request["plan"], inspect=True)
    elif task == "redact":
        result = redact_video(request["source"], "masked.mp4")
    elif task == "replace":
        project = Project.load(request["source"]).replace_scene(
            request["scene"],
            request["donor"],
            output="updated",
            source_scene=request["source_scene"],
        )
        project.export("updated.mp4", provenance=True)
        result = {"video": "updated.mp4"}
    else:
        raise ValueError("Unknown task")
    Path("result.json").write_text(json.dumps(result), encoding="utf-8")


class Jobs:
    """One worker at a time. Only this session's opaque IDs resolve to paths."""

    def __init__(self, plans, root):
        self.plans = plans
        self.root = Path(root)
        self.jobs = {}
        self.active = None

    def start(self, task, **options):
        if self.active and self.jobs[self.active][0].poll() is None:
            raise ValueError("Wait for the current job or stop it")
        job = uuid.uuid4().hex
        directory = self.root / job
        directory.mkdir(mode=0o700)
        payload = json.dumps(dict(task=task, **options)).encode()
        with tempfile.TemporaryFile() as message:
            message.write(payload)
            message.seek(0)
            proc = subprocess.Popen(
                [sys.executable, "-m", "showflow.local_mcp"],
                stdin=message,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                cwd=directory,
                start_new_session=os.name == "posix",
                env=child_env(),
            )
        self.jobs[job] = (proc, task)
        self.active = job
        return {"job": job, "task": task}

    def status(self, job):
        if job not in self.jobs:
            raise ValueError("Unknown session job")
        proc, task = self.jobs[job]
        root = self.root / job
        step = root / "step"
        code = proc.poll()
        state = "running" if code is None else "complete" if code == 0 else "failed"
        if state == "running" and (root / "paused").exists():
            state = "paused"
        if task == "stopped":
            state = "stopped"
        data = {
            "job": job,
            "task": task,
            "state": state,
            "actions_completed": int(step.read_text()) if step.exists() else 0,
        }
        if state == "failed":
            error = root / "failure.json"
            data["reason"] = (
                json.loads(error.read_text())
                if error.exists()
                else "Interrupted worker"
            )
        if state == "complete":
            data["directory"] = str(root)
            data["result"] = json.loads(
                (root / "result.json").read_text(encoding="utf-8")
            )
        return data

    def recording(self, job):
        data = self.status(job)
        if data["task"] != "record" or data["state"] != "complete":
            raise ValueError("Use a completed recording from this session")
        return self.root / job

    def stop(self, job):
        if self.status(job)["state"] in ("running", "paused"):
            proc, _ = self.jobs[job]
            self.jobs[job] = (proc, "stopped")
            try:
                if os.name == "posix":
                    os.killpg(proc.pid, signal.SIGTERM)
                else:
                    proc.terminate()
                proc.wait(timeout=3)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                if os.name == "posix":
                    os.killpg(proc.pid, signal.SIGKILL)
                else:
                    proc.kill()
                proc.wait()
        return self.status(job)


def server(jobs):
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit(
            'Install the optional adapter with python -m pip install "showflow[mcp]"'
        ) from exc
    mcp = FastMCP("Showflow")

    @mcp.tool()
    async def showflow_preflight() -> dict:
        """Check local tools and list approved plans. No target page visits."""
        import asyncio

        from .planning import preflight

        report = await asyncio.to_thread(preflight, next(iter(jobs.plans.values())))
        return {
            "checks": report["checks"],
            "ready": report["ready"],
            "plans": {k: len(v["steps"]) for k, v in jobs.plans.items()},
        }

    @mcp.tool()
    async def showflow_inspect(plan: str) -> dict:
        """Visit the approved starting page. Return a job ID. No clicks."""
        return jobs.start("inspect", plan=jobs.plans[plan])

    @mcp.tool()
    async def showflow_record(plan: str) -> dict:
        """Start an approved walkthrough and export a silent MP4 in a fresh folder."""
        return jobs.start("record", plan=jobs.plans[plan])

    @mcp.tool()
    async def showflow_status(job: str) -> dict:
        """Return progress, then verification and timing data after completion."""
        return jobs.status(job)

    @mcp.tool()
    async def showflow_review(job: str) -> dict:
        """Return local review findings without screenshots or page text."""
        data = json.loads((jobs.recording(job) / "review.json").read_text())
        return {key: data[key] for key in ("scenes", "issues", "recommendations")}

    @mcp.tool()
    async def showflow_pause(job: str, paused: bool = True) -> dict:
        """Pause before the next step or export. Pass paused=false to resume."""
        state = jobs.status(job)
        if state["task"] != "record" or state["state"] not in ("running", "paused"):
            raise ValueError("Choose an active recording")
        flag = jobs.root / job / "pause"
        if paused:
            flag.touch()
        else:
            flag.unlink(missing_ok=True)
        return {"job": job, "pause_requested": paused}

    @mcp.tool()
    async def showflow_stop(job: str) -> dict:
        """Stop the worker. An interrupted directory may contain private partial files."""
        return jobs.stop(job)

    @mcp.tool()
    async def showflow_redact(job: str) -> dict:
        """Run local OCR and solid masking on a completed job. Requires Tesseract."""
        return jobs.start("redact", source=str(jobs.recording(job) / "recording.mp4"))

    @mcp.tool()
    async def showflow_replace_scene(
        job: str, scene: int, donor: str, source_scene: int = 1
    ) -> dict:
        """Replace one scene from a second completed capture and export a new movie."""
        return jobs.start(
            "replace",
            source=str(jobs.recording(job) / "recording.project"),
            donor=str(jobs.recording(donor) / "recording.project"),
            scene=scene,
            source_scene=source_scene,
        )

    return mcp


def main(argv=None):
    parser = argparse.ArgumentParser(prog="showflow mcp")
    parser.add_argument("--plan", type=Path, required=True, action="append")
    parser.add_argument("--output", type=Path, default=Path("recordings"))
    args = parser.parse_args(argv)
    plans = {}
    for path in args.plan:
        if path.stem in plans:
            parser.error("Use unique plan names")
        plan = json.loads(path.read_text(encoding="utf-8"))
        validate_plan(plan)
        plans[path.stem] = plan
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    jobs = Jobs(plans, root)
    try:
        server(jobs).run(transport="stdio")
    finally:
        if jobs.active:
            jobs.stop(jobs.active)


if __name__ == "__main__":
    try:
        worker()
    except Exception as exc:
        # Browser errors can contain raw URLs, field contents and selectors.
        Path("failure.json").write_text(json.dumps(type(exc).__name__))
        raise SystemExit(1)
