"""Moving a game between disks: the internal one and a microSD (or any other DeckDrop disk).

Steam knows a non-Steam game by its shortcut, and the shortcut's app id names everything kept for
it: the Proton prefix with saves and settings (in Steam's own library, which does not move), the
artwork and the controller layout. So the game folder is copied to the other disk, the same
shortcut is pointed at the new copy (SetShortcutExe keeps the app id), DeckDrop's own records
follow, and only then is the old folder removed.

The copy goes to <disk>/Games/.deckdrop-move-<token> first and becomes the game folder by a rename
once it is complete, so a game never shows up half copied, and a cancelled or failed move leaves
the old folder as it was. Within one file system the folder is simply renamed.
"""

import os
import secrets
import shutil
import threading
from pathlib import Path

from .config import CHUNK, log
from .gameupdate import _pending as pending_update, backup_dir, game_running
from .i18n import carry, tr
from .jobs import ACTIVE, JOBS, LOCK, fail, new_job
from .patches import game_folder
from .paths import dir_size, unique_dir
from .state import STATE, STATE_LOCK, save_state
from .steam.cdp import CDP
from .steam.library import shortcuts_index
from .storage import disks, game_roots, imported_dirs, inside, root_for

MOVE_TMP = ".deckdrop-move-"
SPARE = 256 << 20                 # left free on the target disk


class Cancelled(Exception):
    pass


def _root_of(game):
    for r in game_roots():
        try:
            if r.resolve() == game.parent:
                return r.resolve()
        except OSError:
            continue
    return None


def _shortcuts(game):
    """{appid: executable path} of every Steam shortcut that starts a file of this game."""
    out = {}
    for exe, sc in shortcuts_index().items():
        if exe and inside(game, exe):
            out[sc["appid"]] = exe
    with STATE_LOCK:
        recs = dict(STATE.get("added") or {})
    for exe, rec in recs.items():
        if rec.get("appid") and inside(game, exe):
            out.setdefault(rec["appid"], exe)
    return out


def _busy(game):
    with LOCK:
        jobs = [j for j in JOBS.values() if j.status in ACTIVE]
    return any(j.kind == "move" and j.file == str(game) or (j.update or {}).get("game") == str(game)
               for j in jobs)


def check_move(path, disk):
    """The game and the folder it would move to; refuses, with the reason, what cannot be moved."""
    game = game_folder(path)
    if game in imported_dirs():
        raise ValueError(tr("move.imported"))
    here = _root_of(game)
    if here is None:
        raise ValueError(tr("move.not_in_root"))
    if not any(d["id"] == disk for d in disks()):
        raise ValueError(tr("move.no_disk"))
    target_root = root_for(disk)
    if target_root.resolve() == here:
        raise ValueError(tr("move.same_disk"))
    if game_running(game):
        raise ValueError(tr("move.running"))
    if pending_update(game) or _busy(game):
        raise ValueError(tr("move.busy"))
    if _shortcuts(game) and not CDP.available():
        raise ValueError(tr("move.need_steam"))
    return game, here, target_root


def start_move(path, disk):
    game, _, target_root = check_move(path, disk)
    size, files = dir_size(game)
    target_root.mkdir(parents=True, exist_ok=True)
    if not _same_fs(game, target_root):
        free = shutil.disk_usage(target_root).free
        if size + SPARE > free:
            raise ValueError(tr("move.no_space", need=_gb(size), free=_gb(free)))
    job = new_job("move", game.name, target_root)
    job.file = str(game)
    job.total, job.status = size, "moving"
    threading.Thread(target=carry(run_move), args=(job, game, target_root), daemon=True).start()
    return job


def _gb(n):
    return f"{n / 1e9:.1f} GB"


def _same_fs(a, b):
    try:
        return os.stat(a).st_dev == os.stat(b).st_dev
    except OSError:
        return False


def _copy_tree(src, dst, job):
    """Copy a folder with its links and file modes, counting bytes into the job; stops on cancel."""
    for base, dirs, files in os.walk(src):
        b = Path(base)
        d = dst / b.relative_to(src)
        d.mkdir(exist_ok=True)
        shutil.copymode(b, d)
        for name in list(dirs):
            if (b / name).is_symlink():
                os.symlink(os.readlink(b / name), d / name)
                dirs.remove(name)
        for name in files:
            s, t = b / name, d / name
            if s.is_symlink():
                os.symlink(os.readlink(s), t)
                continue
            with open(s, "rb") as fi, open(t, "wb") as fo:
                while True:
                    if job.cancel:
                        raise Cancelled()
                    chunk = fi.read(CHUNK)
                    if not chunk:
                        break
                    fo.write(chunk)
                    job.done += len(chunk)
            shutil.copystat(s, t)


def _retarget(shortcuts, game, new):
    """Point each Steam shortcut at the moved copy; returns what was switched, for an undo."""
    done = []
    try:
        for appid, exe in shortcuts.items():
            target = new / Path(exe).relative_to(game)
            CDP.set_exe(appid, f'"{target}"', f'"{target.parent}"')
            done.append((appid, exe))
    except Exception:
        for appid, exe in done:                         # all or nothing: back to the old folder
            try:
                CDP.set_exe(appid, f'"{exe}"', f'"{Path(exe).parent}"')
            except Exception as e:  # noqa: BLE001
                log(f"move: shortcut {appid} not switched back: {e}")
        raise
    return done


def _records_follow(game, new):
    """DeckDrop's own records name the game's paths: the Steam record per exe, hidden, pending."""
    old_s, new_s = str(game), str(new)

    def moved(p):
        return new_s + p[len(old_s):] if p == old_s or p.startswith(old_s + os.sep) else p

    with STATE_LOCK:
        STATE["added"] = {moved(k): v for k, v in (STATE.get("added") or {}).items()}
        STATE["hidden"] = [moved(h) for h in STATE.get("hidden") or []]
        for op in STATE.get("pending") or []:
            for k in ("exe", "old"):
                if op.get(k):
                    op[k] = moved(op[k])
        save_state()


def _move_backup(game, new):
    """The last update's copies of replaced files travel with the game, so it can still be rolled back."""
    old_b, new_b = backup_dir(game), backup_dir(new)
    if not old_b.is_dir():
        return
    try:
        new_b.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old_b), str(new_b))
    except OSError as e:
        log(f"move {game.name}: update backup stays behind: {e}")


def run_move(job, game, target_root):
    tmp = target_root / f"{MOVE_TMP}{secrets.token_hex(4)}"
    new = unique_dir(target_root, game.name)
    shortcuts = _shortcuts(game)
    same_fs = _same_fs(game, target_root)
    copied = False
    try:
        if same_fs:
            os.rename(game, new)
            job.done = job.total
        else:
            _copy_tree(game, tmp, job)
            if job.cancel:
                raise Cancelled()
            os.rename(tmp, new)
            copied = True
        job.status = "switching"
        try:
            switched = _retarget(shortcuts, game, new)
        except Exception:
            if same_fs:
                os.rename(new, game)
            raise
        _records_follow(game, new)
        _move_backup(game, new)
        job.game_dir = str(new)
        job.file = None
        if copied:
            try:
                shutil.rmtree(game)
            except OSError as e:
                log(f"move {game.name}: old folder not fully removed: {e}")
                job.note = tr("move.old_left", path=str(game))
        job.status = "done"
        log(f"moved {game} -> {new} ({job.done} bytes, {len(switched)} Steam shortcuts)")
    except Cancelled:
        shutil.rmtree(tmp, ignore_errors=True)
        job.status, job.error = "cancelled", None
        log(f"move of {game.name} cancelled")
    except Exception as e:  # noqa: BLE001
        shutil.rmtree(tmp, ignore_errors=True)
        if copied and new.exists() and game.exists():
            shutil.rmtree(new, ignore_errors=True)       # the old folder is still whole: it stays the game
        fail(job, tr("move.failed", error=e))


def sweep_moves():
    """Copies left half done when DeckDrop stopped in the middle of a move."""
    for r in game_roots():
        if r.is_dir():
            for d in r.glob(MOVE_TMP + "*"):
                shutil.rmtree(d, ignore_errors=True)
