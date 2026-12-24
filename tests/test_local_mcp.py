"""Test the optional stdio boundary without visiting a website."""

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(importlib.util.find_spec("mcp"), "Install the mcp extra")
class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_approved_names_only(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        root = Path(__file__).resolve().parents[1]
        plan = root / "examples/plans/python-tutorial.json"
        with tempfile.TemporaryDirectory() as tmp:
            params = StdioServerParameters(
                command=sys.executable,
                args=[
                    "-c",
                    "from showflow.cli import main; main()",
                    "mcp",
                    "--plan",
                    str(plan),
                    "--output",
                    tmp,
                ],
                env={"PYTHONPATH": str(root / "src")},
            )
            async with stdio_client(params) as (reader, writer):
                async with ClientSession(reader, writer) as session:
                    await session.initialize()
                    names = {t.name for t in (await session.list_tools()).tools}
                    self.assertTrue(
                        {
                            "showflow_record",
                            "showflow_status",
                            "showflow_pause",
                            "showflow_stop",
                        }
                        <= names
                    )
                    for tool, args in (
                        ("showflow_record", {"plan": str(plan)}),
                        ("showflow_review", {"job": "../"}),
                        ("showflow_inspect", {"plan": "unknown"}),
                    ):
                        result = await session.call_tool(tool, args)
                        self.assertTrue(result.isError)
                    self.assertEqual(os.listdir(tmp), [])
                    self.assertTrue(json.loads(plan.read_text())["steps"])
