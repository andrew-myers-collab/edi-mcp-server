"""Settings from the environment, and the one-time import of x12val."""
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GS1_NAME = "gs1.exe" if os.name == "nt" else "gs1"


class X12valMissing(Exception):
    """x12val cannot be imported from X12VAL_PATH."""


@dataclass
class Settings:
    x12val_path: Path
    samples_dir: Path
    max_bytes: int = 1_000_000
    gs1_bin: Path | None = None
    now: datetime | None = None   # fixed 997 time stamp for tests


def load_settings(env=None):
    """Return Settings from environment variables, with the documented defaults."""
    env = os.environ if env is None else env
    return Settings(
        x12val_path=Path(env.get("X12VAL_PATH") or REPO.parent / "x12-edi-validator"),
        samples_dir=Path(env.get("EDI_MCP_SAMPLES") or REPO / "samples"),
        max_bytes=int(env.get("EDI_MCP_MAX_BYTES") or 1_000_000),
        gs1_bin=Path(env.get("GS1_BIN") or REPO.parent / "gs1-toolkit-rs" / "target" / "release" / GS1_NAME),
    )


def load_x12val(path):
    """Put path at the front of sys.path once, then import x12val. Raise X12valMissing."""
    folder = str(Path(path).resolve())
    if folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        import x12val.ack, x12val.diff, x12val.explain, x12val.parser, x12val.rules_config  # noqa: E401,F401
        import x12val.codes, x12val.validator  # noqa: E401,F401
    except ImportError as exc:
        raise X12valMissing(f"x12val not found at {path}; clone x12-edi-validator there or set X12VAL_PATH") from exc
    return x12val
