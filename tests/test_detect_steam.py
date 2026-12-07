"""Finding a game's executable, finding Steam's shared page, and never recording a guessed app id.

    python -m unittest discover -s tests
"""
import http.server
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from deckdrop import detect, state  # noqa: E402
from deckdrop.art import covers  # noqa: E402
from deckdrop.steam import cdp, shortcuts  # noqa: E402


class FindExesTest(unittest.TestCase):
    def setUp(self):
        self.game = Path(tempfile.mkdtemp()) / "Game"
        self.game.mkdir()
        detect._EXES.clear()

    def put(self, *rels):
        for rel in rels:
            (self.game / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.game / rel).write_bytes(b"MZ")

    def test_any_letter_case(self):
        self.put("GAME.EXE", "sys/Config.Exe")
        self.assertEqual(detect.find_exes(self.game), ["GAME.EXE", "sys/Config.Exe"])

    def test_deeper_only_when_nothing_is_near(self):
        self.put("Lantern/Binaries/Win64/Lantern-Win64-Shipping.exe",
                 "Engine/Binaries/Win64/CrashReportClient.exe")
        self.assertEqual(detect.find_exes(self.game), ["Lantern/Binaries/Win64/Lantern-Win64-Shipping.exe"])
        self.put("Launcher.exe")
        detect._EXES.clear()
        self.assertEqual(detect.find_exes(self.game), ["Launcher.exe"])

    def test_appimage(self):
        self.put("Lantern-x86_64.AppImage")
        self.assertEqual(detect.find_exes(self.game), ["Lantern-x86_64.AppImage"])
        self.assertTrue(detect.is_linux_exe("Lantern-x86_64.AppImage"))


class SharedContextTest(unittest.TestCase):
    def serve(self, targets):
        body = json.dumps(targets).encode()

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_port

    def test_renamed_shared_context_wins_over_other_pages(self):
        port = self.serve([
            {"title": "Steam Big Picture Mode", "type": "page", "webSocketDebuggerUrl": "ws://x/bpm"},
            {"title": "Steam Shared Context presented by Valve™", "type": "page",
             "webSocketDebuggerUrl": "ws://x/shared"}])
        with mock.patch.dict(state.STATE, {"cef_enabled": True}):
            self.assertEqual(cdp.SteamCDP(port).target(force=True), "ws://x/shared")


class GuessedAppidTest(unittest.TestCase):
    def test_a_guess_is_not_recorded(self):
        exe = str(Path(tempfile.mkdtemp()) / "Lantern.exe")
        Path(exe).write_bytes(b"MZ")
        icon = (2, 2, b"\xff" * 16)
        with mock.patch.dict(state.STATE, {"added": {}, "pending": [], "vndb_auto": False}), \
                mock.patch.object(state, "save_state"), mock.patch.object(shortcuts, "save_state"), \
                mock.patch.object(covers, "resolve_appid", return_value=None), \
                mock.patch.object(covers, "shortcuts_index", return_value={}), \
                mock.patch.object(covers, "load_icon", return_value=icon), \
                mock.patch.object(covers, "capsule_png", return_value=b"png"), \
                mock.patch.object(covers, "apply_artwork", return_value="files"):
            covers.ensure_art(exe)
            rec = state.STATE["added"][exe]
            self.assertNotIn("appid", rec)
            self.assertFalse(rec["art"])
            self.assertEqual(state.STATE["pending"], [{"op": "art", "exe": exe}])


if __name__ == "__main__":
    unittest.main()
