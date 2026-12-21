"""Stand-in for the full kit's check after every step, which the lean kit retired.

The extras carried over from the full kit still call two of its functions. Here they do what the lean kit does instead:
nothing is recorded behind the owner's back (a baseline an extra writes is an ordinary file the owner sees in the
note), and the last pass is the lean gate's own, from its stamped book.
"""
import os, sys


def recorded(cfg, paths):
    return None


def passed(cfg):
    lean_fg = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "fg")
    sys.path.insert(0, lean_fg)
    try:
        import gate as G, config as LC
        return (G.passes(LC.load(cfg["_root"])) or [""])[-1]
    except Exception:
        return ""
    finally:
        sys.path.remove(lean_fg)
