import os
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from showflow import Recorder, capabilities, record_desktop
from showflow.backends import resolve_backend
from showflow._apple_terminal import fit_frame


class BackendTests(unittest.TestCase):
    def test_routing(self):
        for host, backend in (("linux", "x11"), ("macos", "screencapturekit"),
                              ("windows", "windows"), ("other", "browser")):
            with patch("showflow.backends.host", return_value=host):
                self.assertEqual(Recorder().backend, backend)
                self.assertEqual(resolve_backend(backend), backend)
                self.assertEqual(resolve_backend("browser"), "browser")
                with self.assertRaises(ValueError):
                    resolve_backend("windows" if host != "windows" else "x11")

    def test_browser_rejects_native(self):
        rec = Recorder(backend="browser")
        with self.assertRaises(ValueError):
            rec.open_editor("app.py")
        with self.assertRaises(ValueError):
            rec.open_terminal()

    @patch("showflow.backends.host", return_value="macos")
    @patch("showflow.backends.platform.mac_ver", return_value=("15.2", (), ""))
    @patch("showflow.backends.apple_tools", return_value=True)
    @patch("showflow.backends.editor_path", return_value="/Applications/Code")
    @patch("showflow.backends.shutil.which", return_value="/usr/bin/tool")
    def test_mac_permissions(self, *_):
        for allowed in (True, False, None):
            with patch("showflow.backends._screen_permission", return_value=allowed):
                result = capabilities()
                json.dumps(result)
                self.assertTrue(result["side_by_side"])
                self.assertEqual(result["terminal"], bool(allowed))
                self.assertEqual(result["full_display"], bool(allowed))
                self.assertNotIn("Xvfb", str(result))

    @patch("showflow.backends.host", return_value="macos")
    def test_mac_routes(self, _):
        rec = Recorder()
        with patch.object(rec, "_open_native") as op:
            rec.open_editor("app.py")
            op.assert_called_once_with("code", "editor", ("app.py",), {})
            rec.open_terminal(window="terminal")
            op.assert_called_with("terminal", "terminal", (None, "zsh"), {})
            with self.assertRaises(ValueError):
                rec.open_terminal(shell="bash")

    @patch("showflow.backends.host", return_value="windows")
    def test_windows_terminal(self, _):
        with self.assertRaisesRegex(ValueError, "macOS or Linux"):
            Recorder().open_terminal(window="terminal")

    @patch("showflow.backends.host", return_value="macos")
    def test_mac_requires_explicit_display(self, _):
        with tempfile.TemporaryDirectory() as tmp, patch("showflow._apple_terminal._swift") as swift:
            path = Path(tmp) / "screen.mp4"
            for name in ("", "terminal", ":0"):
                with self.assertRaises(ValueError), record_desktop(path, display=name):
                    self.fail()
            swift.assert_not_called()
            with record_desktop(path, display="main", scale=.5, draw_mouse=False) as out:
                self.assertEqual(out, path)
                path.write_bytes(b"test")
            args = swift.call_args.args
            self.assertEqual(args[0], "--main-display")
            self.assertEqual(args[-2:], ("0.5", "0"))

    def test_terminal_preserves_aspect(self):
        source = io.BytesIO()
        Image.new("RGB", (500, 500), "white").save(source, "PNG")
        frame = Image.open(io.BytesIO(fit_frame(source.getvalue(), 1)))
        self.assertEqual(frame.size, (1920, 1080))
        self.assertLess(frame.getpixel((400, 500))[0], 40)
        self.assertGreater(frame.getpixel((430, 500))[0], 240)

    @unittest.skipUnless(os.getenv("SHOWFLOW_TEST_MIXED"), "Requires Chromium")
    def test_layout_drag_events(self):
        from playwright.sync_api import sync_playwright
        from showflow.browser_runtime import launch_checked
        from showflow.paired import LayoutPointer
        with sync_playwright() as pw:
            browser, _ = launch_checked(pw)
            pointer = LayoutPointer(browser)
            try:
                with pointer.capture():
                    self.assertEqual(pointer.sample(100, 40, False), (100, 40))
                    pointer.button(True)
                    self.assertEqual(pointer.sample(350, 80, True), (350, 80))
                    pointer.button(False)
                    self.assertEqual(pointer.sample(350, 80, False), (350, 80))
                self.assertTrue(pointer.page.is_closed())
            finally:
                browser.close()

    def test_profile_lock_retry(self):
        from showflow.native_windows import _workspace_directory
        locked = PermissionError("agenthost.log")
        locked.winerror = 32
        with patch("showflow.native_windows.tempfile.TemporaryDirectory") as tmp:
            cleanup = tmp.return_value.cleanup
            cleanup.side_effect = [locked, None]
            with _workspace_directory():
                pass
            self.assertEqual(cleanup.call_count, 2)
            cleanup.side_effect = PermissionError("other error")
            with self.assertRaises(PermissionError), _workspace_directory():
                pass

    @patch("showflow.backends.host", return_value="macos")
    def test_find_mac_binary_by_bundle_metadata(self, _):
        import plistlib
        from showflow.backends import editor_path
        with tempfile.TemporaryDirectory() as root:
            app = Path(root) / "Visual Studio Code.app"
            exe = app / "Contents/MacOS/Code"
            exe.parent.mkdir(parents=True)
            exe.touch(mode=0o700)
            with (app / "Contents/Info.plist").open("wb") as stream:
                plistlib.dump({"CFBundleExecutable": "Code"}, stream, fmt=plistlib.FMT_BINARY)
            with patch.dict(os.environ, VSCODE_DESKTOP=str(app)):
                self.assertEqual(editor_path(), str(exe.resolve()))

    def test_wait_for_unlocked_port(self):
        from showflow.desktop import _workbench_process
        with patch("showflow.desktop.subprocess.Popen") as launch, patch("time.sleep"):
            launch.return_value.poll.side_effect = [None, None, None, 0]
            with patch.object(Path, "read_text", side_effect=[
                PermissionError("locked"), "123", "12345\n/devtools/browser/test"
            ]):
                with _workbench_process("code", Path("project"), Path("data"), {}, 1) as url:
                    self.assertEqual(url, "http://127.0.0.1:12345")

    def test_keychain_flags_only_in_disposable_mac_profile(self):
        from showflow.desktop import _workbench_process
        for platform in ("darwin", "linux", "win32"):
            with patch("showflow.desktop.sys.platform", platform), \
                    patch("showflow.desktop.subprocess.Popen") as launch, \
                    patch.object(Path, "read_text", return_value="12345\n/devtools/browser/test"):
                launch.return_value.poll.side_effect = [None, 0]
                child = {"PATH": "/usr/bin"}
                with _workbench_process("code", Path("project"), Path("data"), child, 1):
                    args = launch.call_args.args[0]
                    for flag in ("--use-inmemory-secretstorage", "--use-mock-keychain"):
                        self.assertEqual(flag in args, platform == "darwin")
                    self.assertIn("--user-data-dir=data", args)
                    self.assertEqual(child, {"PATH": "/usr/bin"})

    def test_mac_editor_density_is_constant_during_drag(self):
        from showflow.desktop import _fit_workbench
        for width, height, density, expected in (
            (1280, 720, 1, (1920, 1080)),
            (633, 720, 1, (950, 1080)),
            (1266, 1440, 2, (1899, 2160)),
            (1920, 1080, 1, (1920, 1080)),
        ):
            source = io.BytesIO()
            Image.new("RGB", (width, height), "white").save(source, "JPEG")
            data = source.getvalue()
            result = _fit_workbench(data, density, 94)
            with Image.open(io.BytesIO(result)) as frame:
                self.assertEqual(frame.size, expected)
            if height == expected[1]:
                self.assertIs(data, result)
