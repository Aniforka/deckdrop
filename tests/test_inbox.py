"""What a finished download becomes: an unpacked game, a game in one file, or a file left in _inbox.

Runs finish() in this process on throwaway folders. Archives are zips, which DeckDrop unpacks
itself, so no unpacker has to be installed; split volumes are joined the way a stock SteamOS
(bsdtar only, no 7z) needs.
"""
import io
import sys
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from deckdrop import archives  # noqa: E402
from deckdrop.jobs import JOBS, LOCK, new_job  # noqa: E402


def zip_bytes(files):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for rel, data in files.items():
            z.writestr(rel, data)
    return buf.getvalue()


class Finish(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "Games"
        self.inbox = self.root / "_inbox"
        self.inbox.mkdir(parents=True)

    def tearDown(self):
        with LOCK:
            JOBS.clear()
        self.tmp.cleanup()

    def finish(self, name, data, wait=True):
        path = self.inbox / name
        path.write_bytes(data)
        job = new_job("download", name, self.root)
        job.file = str(path)
        if wait:
            archives.finish(job, path)
        return job, path

    def test_single_exe_gets_its_own_game_folder(self):
        job, _ = self.finish("Lantern.exe", b"MZ" + b"\0" * 100)
        self.assertEqual(job.status, "done")
        self.assertEqual(job.game_dir, str(self.root / "Lantern"))
        self.assertTrue((self.root / "Lantern" / "Lantern.exe").is_file())
        self.assertFalse(list(self.inbox.iterdir()))
        self.assertTrue(job.note)

    def test_linux_file_is_made_executable(self):
        self.finish("Lantern.x86_64", b"\x7fELF" + b"\0" * 100)
        f = self.root / "Lantern" / "Lantern.x86_64"
        self.assertTrue(f.stat().st_mode & 0o111)

    def test_installer_stays_in_inbox(self):
        for name, data in (("setup.exe", b"MZ"), ("Lantern.exe", b"MZ..Inno Setup Setup Data..")):
            job, path = self.finish(name, data)
            self.assertEqual(job.status, "done")
            self.assertIsNone(job.game_dir)
            self.assertTrue(path.exists())
            self.assertIn(name, job.note)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["_inbox"])

    def test_other_file_stays_in_inbox_with_a_note(self):
        job, path = self.finish("manual.pdf", b"%PDF-1.4")
        self.assertEqual(job.status, "done")
        self.assertTrue(path.exists())
        self.assertIn("manual.pdf", job.note)

    def test_archive_without_a_name_is_unpacked(self):
        job, _ = self.finish("download", zip_bytes({"Game.exe": b"MZ"}))
        self.assertEqual(job.status, "done", job.error)
        self.assertEqual(job.game_dir, str(self.root / "download"))
        self.assertTrue((self.root / "download" / "Game.exe").is_file())

    def test_split_zip_without_7z(self):
        data = zip_bytes({"Lantern/Game.exe": b"MZ", "Lantern/data.bin": bytes(range(256)) * 400})
        third = len(data) // 3 + 1
        for i in range(3):
            (self.inbox / f"Lantern.zip.00{i + 1}").write_bytes(data[i * third:(i + 1) * third])
        job = new_job("extract", "Lantern.zip.001", self.root)
        with mock.patch.object(archives.shutil, "which", lambda n: None if n == "7z" else "/usr/bin/" + n):
            archives.finish(job, self.inbox / "Lantern.zip.001")
        self.assertEqual(job.status, "done", job.error)
        self.assertEqual((self.root / "Lantern" / "data.bin").read_bytes(), bytes(range(256)) * 400)
        self.assertFalse(list(self.inbox.glob(".join-*")), "the joined copy is removed")

    def test_split_zip_with_a_missing_part(self):
        data = zip_bytes({"Game.exe": b"MZ" * 5000})
        (self.inbox / "G.zip.001").write_bytes(data[:100])
        (self.inbox / "G.zip.003").write_bytes(data[200:])
        job = new_job("extract", "G.zip.001", self.root)
        with mock.patch.object(archives.shutil, "which", lambda n: None if n == "7z" else "/usr/bin/" + n):
            archives.finish(job, self.inbox / "G.zip.001")
        self.assertEqual(job.status, "error")
        self.assertIn("G.zip.002", job.error)

    def test_first_part_waits_for_the_others(self):
        data = zip_bytes({"Game.exe": b"MZ" * 5000})
        half = len(data) // 2
        (self.inbox / "G.zip.001").write_bytes(data[:half])
        other = new_job("download", "G.zip.002", self.root)       # still downloading the second part
        other.status, other.work = "downloading", str(self.inbox / "G.zip.002.part")
        job = new_job("download", "G.zip.001", self.root)
        with mock.patch.object(archives.shutil, "which", lambda n: None if n == "7z" else "/usr/bin/" + n):
            t = threading.Thread(target=archives.finish, args=(job, self.inbox / "G.zip.001"))
            t.start()
            time.sleep(0.5)
            self.assertEqual(job.status, "waiting_parts")
            (self.inbox / "G.zip.002").write_bytes(data[half:])
            other.status, other.work = "done", None
            t.join(10)
        self.assertEqual(job.status, "done", job.error)
        self.assertTrue((self.root / "G" / "Game.exe").is_file())

    def test_last_part_unpacks_a_first_part_that_failed(self):
        data = zip_bytes({"Game.exe": b"MZ" * 5000})
        half = len(data) // 2
        (self.inbox / "G.zip.001").write_bytes(data[:half])
        first = new_job("download", "G.zip.001", self.root)
        first.status, first.file = "error", str(self.inbox / "G.zip.001")
        with mock.patch.object(archives.shutil, "which", lambda n: None if n == "7z" else "/usr/bin/" + n):
            job, _ = self.finish("G.zip.002", data[half:])
            self.assertEqual(job.status, "done")
            deadline = time.time() + 10
            while not (self.root / "G" / "Game.exe").exists() and time.time() < deadline:
                time.sleep(0.1)
        self.assertTrue((self.root / "G" / "Game.exe").is_file())


if __name__ == "__main__":
    unittest.main()
