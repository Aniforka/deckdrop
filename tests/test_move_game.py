"""Moving a game to another disk: the copy, the Steam shortcut switch, and every way back.

The copy itself runs in this process on throwaway folders, with Steam replaced by a mock; the
checks before a move run against DeckDrop started from src/ with a second disk.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from deckdrop import gamemove, state  # noqa: E402
from deckdrop.jobs import new_job  # noqa: E402
from test_user_data import Running  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def tree(d):
    return {p.relative_to(d).as_posix(): (os.readlink(p) if p.is_symlink() else p.read_bytes())
            for p in sorted(d.rglob("*")) if p.is_file() or p.is_symlink()}


class RunMove(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.internal, self.sd = base / "home" / "Games", base / "sd" / "Games"
        self.sd.mkdir(parents=True)
        self.game = self.internal / "Lantern"
        (self.game / "data").mkdir(parents=True)
        (self.game / "Lantern.exe").write_bytes(b"MZ v1")
        (self.game / "tool.exe").write_bytes(b"MZ tool")
        (self.game / "data" / "a.bin").write_bytes(bytes(range(256)) * 2000)
        (self.game / "run.sh").write_text("#!/bin/sh\n")
        (self.game / "run.sh").chmod(0o755)
        os.symlink("data/a.bin", self.game / "link.bin")
        self.game = self.game.resolve()
        self.before = tree(self.game)
        self.exe, self.tool = str(self.game / "Lantern.exe"), str(self.game / "tool.exe")
        index = {self.exe: {"appid": 3000000001, "name": "Lantern"},
                 self.tool: {"appid": 3000000002, "name": "Tool"}}
        self.state = {"added": {self.exe: {"appid": 3000000001, "compat": "proton_9"}},
                      "hidden": [str(self.game)], "pending": [{"op": "rename", "exe": self.exe, "name": "L"}]}
        self.set_exe = mock.Mock()
        for p in (mock.patch.dict(state.STATE, self.state), mock.patch.object(gamemove, "save_state"),
                  mock.patch.object(gamemove, "shortcuts_index", return_value=index),
                  mock.patch.object(gamemove.CDP, "set_exe", self.set_exe)):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def move(self, same_fs=False):
        job = new_job("move", "Lantern", self.sd)
        job.total, job.status, job.file = 1, "moving", str(self.game)
        with mock.patch.object(gamemove, "_same_fs", return_value=same_fs):
            gamemove.run_move(job, self.game, self.sd)
        return job

    def test_copy_switches_the_shortcut_and_records(self):
        job = self.move()
        new = self.sd / "Lantern"
        self.assertEqual(job.status, "done", job.error)
        self.assertEqual(job.game_dir, str(new))
        self.assertFalse(self.game.exists())
        self.assertEqual(tree(new), self.before)
        self.assertTrue(os.stat(new / "run.sh").st_mode & 0o111)
        self.assertTrue((new / "link.bin").is_symlink())
        self.set_exe.assert_any_call(3000000001, f'"{new / "Lantern.exe"}"', f'"{new}"')
        self.set_exe.assert_any_call(3000000002, f'"{new / "tool.exe"}"', f'"{new}"')
        st = state.STATE
        self.assertEqual(st["added"], {str(new / "Lantern.exe"): {"appid": 3000000001, "compat": "proton_9"}})
        self.assertEqual(st["hidden"], [str(new)])
        self.assertEqual(st["pending"][0]["exe"], str(new / "Lantern.exe"))
        self.assertFalse(list(self.sd.glob(".deckdrop-move-*")))

    def test_cancel_leaves_the_game_where_it_was(self):
        job = new_job("move", "Lantern", self.sd)
        job.status, job.cancel = "moving", True
        with mock.patch.object(gamemove, "_same_fs", return_value=False):
            gamemove.run_move(job, self.game, self.sd)
        self.assertEqual(job.status, "cancelled")
        self.assertEqual(tree(self.game), self.before)
        self.assertEqual(sorted(p.name for p in self.sd.iterdir()), [])
        self.set_exe.assert_not_called()

    def test_steam_refusing_undoes_everything(self):
        self.set_exe.side_effect = [None, RuntimeError("Steam JS: no"), None]
        job = self.move()
        self.assertEqual(job.status, "error")
        self.assertEqual(tree(self.game), self.before)
        self.assertEqual(sorted(p.name for p in self.sd.iterdir()), [])
        first_appid = self.set_exe.call_args_list[0][0][0]
        old = self.exe if first_appid == 3000000001 else self.tool
        self.assertEqual(self.set_exe.call_args_list[-1][0], (first_appid, f'"{old}"', f'"{self.game}"'))
        self.assertIn(self.exe, state.STATE["added"])

    def test_same_disk_is_a_rename_and_comes_back_on_failure(self):
        self.set_exe.side_effect = RuntimeError("Steam JS: no")
        job = self.move(same_fs=True)
        self.assertEqual(job.status, "error")
        self.assertEqual(tree(self.game), self.before)
        self.set_exe.side_effect = None
        job = self.move(same_fs=True)
        self.assertEqual(job.status, "done", job.error)
        self.assertEqual(tree(self.sd / "Lantern"), self.before)

    def test_name_taken_on_the_target(self):
        (self.sd / "Lantern").mkdir()
        job = self.move()
        self.assertEqual(job.game_dir, str(self.sd / "Lantern (2)"))


class Checks(unittest.TestCase):
    """What the page is told before anything is copied."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        home = Path(self.tmp.name)
        self.sd = home / "sd"
        (self.sd / "Games").mkdir(parents=True)
        self.game = home / "Games" / "Harbor"
        self.game.mkdir(parents=True)
        (self.game / "Harbor.exe").write_bytes(b"MZ")
        self.steam = home / "Games" / "Lantern"
        self.steam.mkdir()
        (self.steam / "Lantern.exe").write_bytes(b"MZ")
        st = home / ".config" / "deckdrop" / "state.json"
        st.parent.mkdir(parents=True)
        st.write_text(json.dumps({"admin_pin": "4321", "added": {
            str((self.steam / "Lantern.exe").resolve()): {"at": 1, "appid": 3000000001, "via": "cdp"}}}))
        env = {k: v for k, v in os.environ.items() if not k.startswith("DECKDROP_")}
        env.update(HOME=str(home), DECKDROP_CEF="0", DECKDROP_STEAM=str(home / "Steam"),
                   DECKDROP_DISKS=f"microSD={self.sd}")
        self.app = Running(ROOT / "tools" / "dev.py", env)
        _, s = self.app.get("/api/state")
        self.sd_id = next(d["id"] for d in s["disks"] if d["id"] != "internal")

    def tearDown(self):
        self.app.stop()
        self.tmp.cleanup()

    def wait(self, job_id):
        deadline = time.time() + 20
        while time.time() < deadline:
            _, s = self.app.get("/api/state")
            j = next(x for x in s["jobs"] if x["id"] == job_id)
            if j["status"] not in ("moving", "switching"):
                return j
            time.sleep(0.2)
        self.fail("the move did not finish")

    def test_move_there_and_back(self):
        job = self.app.post_ok("/api/game/move", {"path": str(self.game), "disk": self.sd_id})
        j = self.wait(job["id"])
        self.assertEqual(j["status"], "done", j)
        moved = self.sd / "Games" / "Harbor"
        self.assertTrue((moved / "Harbor.exe").is_file())
        self.assertFalse(self.game.exists())
        _, s = self.app.get("/api/state")
        self.assertIn(str(moved), [g["path"] for g in s["games"]])
        job = self.app.post_ok("/api/game/move", {"path": str(moved), "disk": "internal"})
        self.assertEqual(self.wait(job["id"])["status"], "done")
        self.assertTrue((self.game / "Harbor.exe").is_file())

    def test_refusals(self):
        cases = (({"path": str(self.game), "disk": "internal"}, "already"),
                 ({"path": str(self.game), "disk": "sd:nowhere"}, "no such disk"),
                 ({"path": str(self.steam), "disk": self.sd_id}, "Steam control"))
        for body, words in cases:
            status, res = self.app.call("/api/game/move", body)
            self.assertEqual(status, 400, res)
            self.assertIn(words, res["error"])
        proc = subprocess.Popen(["sleep", "30"], cwd=self.game)
        try:
            status, res = self.app.call("/api/game/move", {"path": str(self.game), "disk": self.sd_id})
            self.assertIn("running", res["error"])
        finally:
            proc.kill()
            proc.wait()
        self.assertTrue((self.game / "Harbor.exe").is_file())
        self.assertTrue((self.steam / "Lantern.exe").is_file())


if __name__ == "__main__":
    unittest.main()
