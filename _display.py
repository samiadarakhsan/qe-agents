"""
Small terminal-output helpers, kept separate from pipeline logic.

Purpose: raw print() calls scattered across graph.py made runs hard to
read -- long code dumps, no visual separation between stages, and (before
this) uncaught exceptions dumping a full Python traceback at the user
mid-demo. These helpers give every stage a consistent banner style and a
short, truncated view of anything long, so a live run reads as a clear
narrative instead of a wall of text.
"""

_WIDTH = 60


def banner(title: str) -> None:
    print(f"\n{'=' * _WIDTH}\n{title}\n{'=' * _WIDTH}")


def info(msg: str) -> None:
    print(f"  {msg}")


def warn(msg: str) -> None:
    print(f"  ⚠ {msg}")


def truncate(text: str, limit: int = 100) -> str:
    text = text.replace("\n", " ").strip()
    return text if len(text) <= limit else text[:limit] + "…"
