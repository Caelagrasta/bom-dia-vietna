"""Guards shared by the commands: who signs the commits, and folders that are never reused."""

import subprocess
from pathlib import Path


class SafetyError(Exception):
    """A safety rule of this project would be broken."""


def check_git_identity(root: Path) -> None:
    """The site belongs to the author alone: commits must carry a personal, non-institutional e-mail."""
    result = subprocess.run(["git", "-C", str(root), "config", "--local", "user.email"],
                            capture_output=True, text=True)
    email = result.stdout.strip() if result.returncode == 0 else ""
    if not email:
        raise SafetyError("git user.email is not set for this repository "
                          "(run: git config --local user.email <the author's personal e-mail>)")
    if email.lower().endswith(".jus.br"):
        raise SafetyError(f"git user.email is an institutional address ({email}): "
                          "this site must not be tied to a .jus.br account")


def fresh_dir(base: Path) -> Path:
    """Creates and returns base, or base-2, base-3... — the first that does not exist yet."""
    base = Path(base)
    base.parent.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        candidate = base if number == 1 else base.with_name(f"{base.name}-{number}")
        try:
            candidate.mkdir()
            return candidate
        except FileExistsError:
            number += 1
