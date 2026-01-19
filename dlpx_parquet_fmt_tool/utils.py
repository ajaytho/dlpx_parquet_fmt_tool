from __future__ import annotations

import argparse
import getpass
import logging
import sys
from pathlib import Path
from typing import Optional


def setup_logging(log_level: str) -> None:
    """Configure console logging with timestamps."""
    level = getattr(logging, (log_level or "INFO").upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def ensure_out_dir(out_dir: Optional[str]) -> Path:
    p = Path(out_dir) if out_dir else Path.cwd()
    p.mkdir(parents=True, exist_ok=True)
    return p.resolve()


def derive_sample_output_name(input_path: Path) -> str:
    """Create <input_base_name>.fmt.parquet without duplicating .parquet.parquet."""
    name = input_path.name
    if name.lower().endswith(".parquet"):
        stem = name[:-len(".parquet")]
        return f"{stem}.fmt.parquet"
    return f"{name}.fmt.parquet"


def derive_schema_output_name(input_path: Path) -> str:
    """Create <input_filename>.fmt (e.g., part.parquet.fmt)."""
    return f"{input_path.name}.fmt"


def prompt_if_none(value: Optional[str], prompt: str, secret: bool = False) -> str:
    if value:
        return value
    if not sys.stdin.isatty():
        raise ValueError(f"Missing required value for: {prompt}")
    if secret:
        return getpass.getpass(prompt + ": ")
    return input(prompt + ": ").strip()


def add_common_upload_args(parser: argparse.ArgumentParser) -> None:
    g = parser.add_argument_group("Delphix upload options")
    g.add_argument("--engine", help="Delphix Masking/Compliance Engine hostname or IP")
    g.add_argument("--protocol", choices=["http", "https"], default="http", help="Protocol to use (default: http)")
    g.add_argument("--api-version", help="API version like v5.1.43 (optional). If omitted, version segment is not used.")
    g.add_argument("--insecure", action="store_true", help="Allow insecure HTTPS (skip TLS verification)")

    # Timeouts: tuple(connect, read). Make connect fail fast by default.
    g.add_argument("--connect-timeout", type=float, default=5.0, help="Connect timeout seconds (default: 5)")
    g.add_argument("--read-timeout", type=float, default=60.0, help="Read timeout seconds (default: 60)")

    auth = g.add_mutually_exclusive_group()
    auth.add_argument("--api-key", help="API key/token for Authorization header (skips login)")
    g.add_argument("--username", help="Username for login")
    g.add_argument("--password", help="Password for login (if omitted, you will be prompted)")
