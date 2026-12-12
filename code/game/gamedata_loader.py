import json
import os

GAMEDATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gamedata.json")

_cache = None
_cache_mtime = None


def load_gamedata(force=False):
    """Return (alignment_by_role, playerdata), re-reading gamedata.json
    only when the file has changed since the last call (or when force=True)."""
    global _cache, _cache_mtime

    mtime = os.path.getmtime(GAMEDATA_PATH)
    if force or _cache is None or mtime != _cache_mtime:
        with open(GAMEDATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        _cache = (data["alignment_by_role"], data["playerdata"])
        _cache_mtime = mtime

    return _cache