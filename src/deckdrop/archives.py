"""Unpacking archives (with passwords) and the archives (inbox) tab."""

import os
import re
import shutil
import subprocess
import threading
import time
import zipfile
from pathlib import Path

from .config import AUTO_EXTRACT, CHUNK, KEEP_ARCHIVE, LINUX_EXTS, log
from .detect import LAUNCH_EXTS
from .i18n import carry, tr
from .jobs import ACTIVE, JOBS, LOCK, fail, new_job
from .paths import archive_stem, archive_volume, unique_dir
from .state import STATE, STATE_LOCK, save_state
from .storage import disk_label_for, game_roots, inside_any


class NeedsPassword(Exception):
    """Archive is encrypted and the given password (if any) did not work."""


PW_ERR = re.compile(r"passphrase|password|encrypt|wrong pass|incorrect pass", re.I)


def zip_member_name(info):
    name = info.filename
    if not (info.flag_bits & 0x800):
        # No UTF-8 flag: Python decoded the name as cp437. Russian archives made on
        # Windows use cp866 (OEM), so re-decode; pure-ASCII names are unaffected.
        try:
            name = name.encode("cp437").decode("cp866")
        except UnicodeError:
            pass
    return name


def zip_encrypted(path):
    try:
        with zipfile.ZipFile(path) as z:
            return any(i.flag_bits & 0x1 for i in z.infolist() if not i.is_dir())
    except (zipfile.BadZipFile, OSError):
        return False


def extract_zip_python(path, target, password=None):
    root = target.resolve()
    pwd = password.encode("utf-8") if password else None
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            name = zip_member_name(info).replace("\\", "/")
            dest = (root / name).resolve()
            if root != dest and root not in dest.parents:
                continue  # zip-slip guard
            if info.is_dir() or name.endswith("/"):
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            try:
                with z.open(info, pwd=pwd) as src, open(dest, "wb") as dst:
                    shutil.copyfileobj(src, dst, CHUNK)
            except RuntimeError as e:  # "Bad password for file" / "File is encrypted"
                if "password" in str(e).lower() or "encrypted" in str(e).lower():
                    raise NeedsPassword(tr("err.wrong_password") if password else tr("arch.encrypted")) from e
                raise


def run_tool(cmd):
    res = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if res.returncode != 0:
        msg = (res.stderr or res.stdout).strip()
        if PW_ERR.search(msg):
            raise NeedsPassword(tr("err.wrong_password") if any(a.startswith(("-p", "--passphrase")) for a in cmd[1:])
                                else tr("arch.encrypted"))
        raise RuntimeError(f"{Path(cmd[0]).name}: {msg[-300:]}")


SPLIT_RE = re.compile(r"^(.*\.(?:7z|zip|rar|tar))\.(\d{3})$", re.I)


def split_volumes(path):
    """All parts of 'Game.7z.001' in order; a missing one in the middle is an error."""
    m = SPLIT_RE.match(path.name)
    base, width = m.group(1), len(m.group(2))
    parts = []
    for n in range(int(m.group(2)), 10 ** width):
        p = path.with_name(f"{base}.{n:0{width}d}")
        if not p.is_file():
            break
        parts.append(p)
    later = [p for p in path.parent.glob(f"{glob_escape(base)}.[0-9][0-9][0-9]") if p not in parts]
    if later:
        missing = f"{base}.{int(m.group(2)) + len(parts):0{width}d}"
        raise RuntimeError(tr("arch.missing_part", name=missing))
    return parts


def glob_escape(s):
    return re.sub(r"([*?\[])", r"[\1]", s)


def extract_split(path, target, password=None):
    """'Game.7z.001', '.002', ... are one archive cut in pieces. bsdtar (all a stock SteamOS has)
    cannot read them as they are, so they are joined into one file next to them first."""
    parts = split_volumes(path)
    joined = path.with_name(".join-" + SPLIT_RE.match(path.name).group(1))
    try:
        with open(joined, "wb") as dst:
            for p in parts:
                with open(p, "rb") as src:
                    shutil.copyfileobj(src, dst, CHUNK)
        extract(joined, target, password)
    finally:
        joined.unlink(missing_ok=True)


def extract(path, target, password=None):
    target.mkdir(parents=True, exist_ok=True)
    low = path.name.lower()
    if SPLIT_RE.match(path.name) and not shutil.which("7z"):
        return extract_split(path, target, password)
    if low.endswith(".zip"):
        if zip_encrypted(path) and not password:
            raise NeedsPassword(tr("arch.encrypted"))
        try:
            extract_zip_python(path, target, password)
            return
        except NotImplementedError:
            # AES-encrypted zip: Python can't, bsdtar / 7z can
            if not password:
                raise NeedsPassword(tr("arch.encrypted")) from None
    tools = []
    if shutil.which("bsdtar"):
        tools.append(["bsdtar"] + (["--passphrase", password] if password else []) + ["-xf", str(path), "-C", str(target)])
    if shutil.which("7z"):
        tools.append(["7z", "x", "-y", "-p" + (password or ""), "-o" + str(target), str(path)])
    if shutil.which("unrar") and low.endswith(".rar"):
        tools.append(["unrar", "x", "-y", "-p" + (password or "-"), str(path), str(target) + os.sep])
    if not tools:
        raise RuntimeError(tr("arch.no_tool"))
    last = None
    for cmd in tools:
        try:
            run_tool(cmd)
            return
        except NeedsPassword:
            raise
        except RuntimeError as e:
            last = e
    raise last


def flatten(d):
    """archive.zip -> Game/Game/*  becomes  Game/*"""
    for _ in range(3):
        entries = [e for e in d.iterdir() if e.name not in ("__MACOSX", ".DS_Store")]
        if len(entries) == 1 and entries[0].is_dir():
            tmp = d / (".flatten_" + entries[0].name)
            entries[0].rename(tmp)
            for e in tmp.iterdir():
                shutil.move(str(e), str(d / e.name))
            tmp.rmdir()
        else:
            break


# what a file starts with, for files whose name says nothing ("download", "get.php?id=1", "Game.bin")
MAGIC = ((b"PK\x03\x04", ".zip"), (b"Rar!\x1a\x07", ".rar"), (b"7z\xbc\xaf\x27\x1c", ".7z"),
         (b"\x1f\x8b", ".tar.gz"), (b"\xfd7zXZ\x00", ".tar.xz"), (b"BZh", ".tar.bz2"))
INSTALLER_NAME = re.compile(r"(^|[^a-z])(setup|install|installer|instal)([^a-z]|$)", re.I)
INSTALLER_MARKS = (b"Inno Setup", b"Nullsoft", b"NullsoftInst", b"InstallShield", b"WiseMain")


def sniff_archive(path):
    """The archive extension a file's first bytes say it has, or None."""
    try:
        with open(path, "rb") as f:
            head = f.read(8)
            f.seek(257)
            tar = f.read(5)
    except OSError:
        return None
    for sig, ext in MAGIC:
        if head.startswith(sig):
            return ext
    return ".tar" if tar == b"ustar" else None


def is_installer(path):
    """setup.exe and the like: Inno Setup, NSIS, InstallShield or an installer's name."""
    if INSTALLER_NAME.search(Path(path).stem):
        return True
    try:
        with open(path, "rb") as f:
            head = f.read(4 << 20)
    except OSError:
        return False
    return any(m in head for m in INSTALLER_MARKS)


def _loose_file(job, path):
    """A download that is not an archive. Returns the path to unpack, or None when it is settled.

    An archive with a name that hides it is renamed and unpacked as usual. A game in one file
    (an .exe or a Linux binary) gets its own game folder, so it shows on the Games tab and can be
    added to Steam. An installer, or anything else, stays in _inbox, and the task says why.
    """
    ext = sniff_archive(path)
    if ext:
        stem = archive_stem(path.name) if archive_volume(path.name) else path.name
        dest = path.with_name(stem + ext)
        i = 2
        while dest.exists():
            dest = path.with_name(f"{stem} ({i}){ext}")
            i += 1
        path.rename(dest)
        job.file = str(dest)
        log(f"job {job.id}: {path.name} is a {ext} archive, renamed to {dest.name}")
        return dest
    if not path.name.lower().endswith(LAUNCH_EXTS):
        job.note = tr("finish.not_game", name=path.name)
        return None
    if is_installer(path):
        job.note = tr("finish.installer", name=path.name)
        return None
    stem = re.sub(r"\s*\(\d+\)\s*$", "", Path(path.name).stem).strip() or Path(path.name).stem
    target = unique_dir(job.root, stem)
    target.mkdir(parents=True)
    dest = target / re.sub(r"\s*\(\d+\)(?=\.[^.]+$)", "", path.name)
    shutil.move(str(path), str(dest))
    if dest.name.lower().endswith(LINUX_EXTS):
        dest.chmod(dest.stat().st_mode | 0o111)
    job.file = None
    job.game_dir = str(target)
    job.note = tr("finish.single_file", name=dest.name)
    log(f"job {job.id}: single-file game {dest.name} -> {target}")
    return None


def _volume_busy(path):
    """Another part of the same split archive is still being downloaded or uploaded."""
    stem = archive_stem(path.name)
    with LOCK:
        jobs = [j for j in JOBS.values() if j.status in ACTIVE]
    for j in jobs:
        for p in (j.work, j.file):
            if not p:
                continue
            p = Path(p)
            name = p.name[:-5] if p.name.endswith(".part") else p.name
            if p.parent == path.parent and name != path.name and archive_volume(name) \
                    and archive_stem(name) == stem and j.status != "waiting_parts":
                return True
    return False


def _primary_of(path):
    """The first part of the split archive a later part belongs to, if it is here."""
    stem = archive_stem(path.name)
    for p in path.parent.iterdir():
        if p.is_file() and archive_volume(p.name) == "primary" and archive_stem(p.name) == stem:
            return p
    return None


def try_extract(path, target, password):
    """Extract into a fresh dir; on failure remove the partial dir and re-raise."""
    try:
        extract(path, target, password)
    except Exception:
        shutil.rmtree(target, ignore_errors=True)
        raise


def finish(job, path, password=None):
    """Post-download: unpack archives (with remembered passwords), locate game dir."""
    try:
        if archive_volume(path.name) is None:
            if job.update:                           # a new version: only a hidden archive is renamed
                ext = sniff_archive(path)
                if ext:
                    path = _loose_file(job, path)
            else:
                path = _loose_file(job, path)
                if path is None:
                    job.status = "done"
                    log(f"job {job.id} done: {job.game_dir or job.file}")
                    return
        if job.update:
            from .gameupdate import stage_update      # imported here: it builds on this module
            return stage_update(job, path, password)
        vol = archive_volume(path.name)
        if vol == "secondary":
            job.status = "done"
            log(f"job {job.id} done: {job.file}")
            try:
                _last_part_arrived(path)
            except Exception as e:  # noqa: BLE001  this part itself is fine
                log(f"after {path.name}: {e}")
            return
        if not (AUTO_EXTRACT and vol == "primary"):
            job.status = "done"
            log(f"job {job.id} done: {job.file}")
            return
        job.file = str(path)
        waited = time.time()
        while _volume_busy(path) and time.time() - waited < 12 * 3600:
            job.status = "waiting_parts"           # unpacking now would fail on a missing part
            time.sleep(2)
        job.status = "extracting"
        stem = archive_stem(path.name)
        stem = re.sub(r"\s*\(\d+\)\s*$", "", stem).strip() or stem   # 'Game (1).zip' from a PC re-download
        target = unique_dir(job.root, stem)
        candidates = [password] if password else [None] + list(STATE.get("archive_passwords") or [])
        err = None
        for cand in candidates:
            try:
                try_extract(path, target, cand)
                err = None
                break
            except NeedsPassword as e:
                err = e
        if err is not None:
            job.status = "needs_password"
            job.error = str(err)
            return
        flatten(target)
        job.game_dir = str(target)
        if not KEEP_ARCHIVE:
            path.unlink()
            job.file = None
        job.status = "done"
        log(f"job {job.id} done: {job.game_dir}")
    except Exception as e:  # noqa: BLE001
        fail(job, tr("arch.extract_failed", error=e))


def _last_part_arrived(part):
    """A later part of a split archive is here. When it was the last one missing, unpack the
    archive: its first part may have arrived earlier and failed, or was never tried."""
    primary = _primary_of(part)
    if not primary or _volume_busy(primary):
        return
    with LOCK:
        jobs = list(JOBS.values())
    for j in jobs:                               # its own task is waiting, unpacking or asking a password
        if j.file and Path(j.file) == primary and j.status in ACTIVE + ("needs_password",):
            return
    if (part.parent.parent / archive_stem(primary.name)).exists():
        return                                   # unpacked already
    if AUTO_EXTRACT:
        log(f"{part.name} completes {primary.name}: unpacking")
        job = new_job("extract", primary.name, part.parent.parent)
        job.file = str(primary)
        threading.Thread(target=carry(finish), args=(job, primary), daemon=True).start()


def job_password(job_id, password, remember=False):
    with LOCK:
        job = JOBS.get(job_id)
    if not job or job.status != "needs_password" or not job.file:
        raise ValueError(tr("arch.no_password_wait"))
    if remember and password:
        with STATE_LOCK:
            pws = list(STATE.get("archive_passwords") or [])
            if password not in pws:
                pws.append(password)
            STATE["archive_passwords"] = pws
            save_state()
    job.status = "extracting"
    job.error = None
    threading.Thread(target=carry(finish), args=(job, Path(job.file), password), daemon=True).start()
    return job


def list_archives():
    out = []
    for root in game_roots():
        inbox = root / "_inbox"
        if not inbox.is_dir():
            continue
        label = disk_label_for(root)
        for f in inbox.iterdir():
            if not f.is_file() or f.name.endswith(".part"):
                continue
            stem, vol = archive_stem(f.name), archive_volume(f.name)
            game = root / stem
            st = f.stat()
            out.append({"name": f.name, "path": str(f), "size": st.st_size, "time": int(st.st_mtime),
                        "disk": label, "archive": vol == "primary", "part": vol == "secondary",
                        "extracted": game.is_dir(), "game_dir": str(game) if game.is_dir() else None})
    out.sort(key=lambda a: a["time"], reverse=True)
    return out


def archive_path(path):
    p = Path(path).resolve()
    if not p.is_file() or p.parent.name != "_inbox" or not inside_any(p):
        raise ValueError(tr("err.bad_path"))
    return p


def archive_extract_job(path):
    p = archive_path(path)
    if archive_volume(p.name) != "primary":
        raise ValueError(tr("arch.not_first_part"))
    job = new_job("extract", p.name, p.parent.parent)
    job.file = str(p)
    threading.Thread(target=carry(finish), args=(job, p), daemon=True).start()
    return job


def archive_delete(path):
    p = archive_path(path)
    p.unlink()
    return p.name


def archive_cleanup():
    removed = []
    for a in list_archives():
        if a["extracted"]:
            Path(a["path"]).unlink()
            removed.append(a["name"])
    return removed


def _tree_size(p):
    if p.is_symlink() or not p.is_dir():
        return p.lstat().st_size
    return sum(f.lstat().st_size for f in p.rglob("*") if f.is_file() and not f.is_symlink())


def inbox_clear(dry_run=False):
    """Empty every _inbox: archives unpacked or not, loose files, leftovers of stopped downloads.

    Game folders are never touched, and neither is whatever a running job is writing or
    unpacking at this moment. With dry_run it only counts what would go.
    """
    with LOCK:
        jobs = list(JOBS.values())
    busy = {Path(p).resolve() for j in jobs if j.status in ACTIVE for p in (j.work, j.file) if p}
    out = {"removed": 0, "skipped": 0, "freed": 0}
    for root in game_roots():
        inbox = root / "_inbox"
        if not inbox.is_dir():
            continue
        for e in list(inbox.iterdir()):
            try:
                if e.resolve() in busy:
                    out["skipped"] += 1
                    continue
                size = _tree_size(e)
                if not dry_run:
                    if e.is_dir() and not e.is_symlink():
                        shutil.rmtree(e)
                    else:
                        e.unlink()
                out["removed"] += 1
                out["freed"] += size
            except OSError as ex:
                log(f"inbox clear: {e}: {ex}")
                out["skipped"] += 1
    if not dry_run:
        for j in jobs:                         # a job waiting for a password just lost its archive
            if j.status == "needs_password" and j.file and not Path(j.file).exists():
                j.status, j.error = "error", tr("arch.removed_by_clear")
        log(f"inbox cleared: {out}")
    return out
