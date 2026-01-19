from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional

from . import __version__
from .delphix_client import DelphixConfig, login, upload_file_format
from .formatters import slice_parquet_rows, write_schema_file, list_parquet_rows, inspect_parquet_schema
from .utils import (
    add_common_upload_args,
    derive_sample_output_name,
    derive_schema_output_name,
    ensure_out_dir,
    prompt_if_none,
    setup_logging,
)

log = logging.getLogger(__name__)


def _add_global_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--version", action="version", version=f"Script Version: v{__version__}")
    p.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Log level (default: INFO)",
    )


def _resolve_one_path(positional: Optional[str], flagged: Optional[str], what: str) -> Path:
    value = flagged or positional
    if not value:
        raise SystemExit(f"Error: missing required {what}. Provide it as a positional argument or via a flag.")
    return Path(value).expanduser().resolve()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dlpx_parquet_fmt_tool",
        description="Generate Delphix-compatible format files from a Parquet input and upload file-format definitions to a Delphix Compliance Engine.",
    )
    _add_global_args(p)

    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="Generate a format file using sample or schema method")
    g.add_argument("input", nargs="?", help="Input Parquet file (positional)")
    g.add_argument("--input", dest="input_flag", help="Input Parquet file (flag alternative to positional)")
    g.add_argument("--method", choices=["sample", "schema"], required=True, help="Generation method")
    g.add_argument("--rows", type=int, default=1, help="Rows to slice for method=sample (default: 1)")
    g.add_argument("--out-dir", help="Output directory (default: current directory)")
    g.add_argument("--upload", action="store_true", help="Upload the generated file-format to Delphix")
    add_common_upload_args(g)

    u = sub.add_parser("upload", help="Upload an existing format file to Delphix")
    u.add_argument("file", nargs="?", help="Format file to upload (positional)")
    u.add_argument("--file", dest="file_flag", help="Format file to upload (flag alternative)")
    u.add_argument("--method", choices=["sample", "schema"], required=True, help="Upload method: sample (.parquet) or schema (.fmt/.txt)")
    add_common_upload_args(u)

    lst = sub.add_parser("list", help="List rows from a Parquet file")
    lst.add_argument("input", nargs="?", help="Input Parquet file (positional)")
    lst.add_argument("--input", dest="input_flag", help="Input Parquet file (flag alternative to positional)")
    lst.add_argument("--limit", type=int, help="Maximum number of rows to display (default: all rows)")

    insp = sub.add_parser("inspect", help="Inspect the schema of a Parquet file")
    insp.add_argument("input", nargs="?", help="Input Parquet file (positional)")
    insp.add_argument("--input", dest="input_flag", help="Input Parquet file (flag alternative to positional)")

    return p


def _make_cfg(
    engine: str,
    protocol: str,
    api_version: Optional[str],
    insecure: bool,
    connect_timeout: float,
    read_timeout: float,
) -> DelphixConfig:
    return DelphixConfig(
        engine=engine,
        protocol=protocol or "http",
        api_version=api_version,
        insecure=bool(insecure),
        connect_timeout=float(connect_timeout),
        read_timeout=float(read_timeout),
    )


def _do_upload(
    file_path: Path,
    method: str,
    engine: Optional[str],
    protocol: str,
    api_version: Optional[str],
    insecure: bool,
    connect_timeout: float,
    read_timeout: float,
    api_key: Optional[str],
    username: Optional[str],
    password: Optional[str],
) -> int:
    if not file_path.exists():
        log.error("File not found: %s", file_path)
        return 2

    m = method.lower().strip()

    if m == "schema":
        if file_path.suffix.lower() not in (".fmt", ".txt"):
            log.error("For --method schema, expected a .fmt or .txt file. Got: %s", file_path.name)
            return 9
    elif m == "sample":
        if file_path.suffix.lower() != ".parquet":
            log.error("For --method sample, expected a .parquet file (e.g., *.fmt.parquet). Got: %s", file_path.name)
            return 9
    else:
        log.error("Invalid --method: %s", method)
        return 9

    eng = prompt_if_none(engine, "Engine hostname/IP")
    cfg = _make_cfg(
        engine=eng,
        protocol=protocol,
        api_version=api_version,
        insecure=insecure,
        connect_timeout=connect_timeout,
        read_timeout=read_timeout,
    )

    token = api_key
    if not token:
        user = prompt_if_none(username, "Username")
        pw = prompt_if_none(password, "Password", secret=True)
        try:
            token = login(cfg, username=user, password=pw)
        except Exception as e:
            log.error("Login failed: %s", e)
            return 3

    created, msg = upload_file_format(cfg, file_path=file_path, token=token, file_format_type="PARQUET")
    if created:
        log.info(msg)
        return 0

    log.warning(msg)
    return 8


def cmd_generate(args: argparse.Namespace) -> int:
    setup_logging(args.log_level)

    input_path = _resolve_one_path(args.input, args.input_flag, "input file")
    if not input_path.exists():
        log.error("Input file not found: %s", input_path)
        return 2

    out_dir = ensure_out_dir(args.out_dir)

    if args.method == "sample":
        out_path = (out_dir / derive_sample_output_name(input_path)).resolve()
        slice_parquet_rows(input_path, out_path, rows=args.rows)

        if args.upload:
            return _do_upload(
                file_path=out_path,
                method="sample",
                engine=args.engine,
                protocol=args.protocol,
                api_version=args.api_version,
                insecure=args.insecure,
                connect_timeout=args.connect_timeout,
                read_timeout=args.read_timeout,
                api_key=args.api_key,
                username=args.username,
                password=args.password,
            )
        return 0

    out_path = (out_dir / derive_schema_output_name(input_path)).resolve()
    write_schema_file(input_path, out_path)

    if args.upload:
        return _do_upload(
            file_path=out_path,
            method="schema",
            engine=args.engine,
            protocol=args.protocol,
            api_version=args.api_version,
            insecure=args.insecure,
            connect_timeout=args.connect_timeout,
            read_timeout=args.read_timeout,
            api_key=args.api_key,
            username=args.username,
            password=args.password,
        )

    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    setup_logging(args.log_level)

    file_path = _resolve_one_path(args.file, args.file_flag, "format file")
    return _do_upload(
        file_path=file_path,
        method=args.method,
        engine=args.engine,
        protocol=args.protocol,
        api_version=args.api_version,
        insecure=args.insecure,
        connect_timeout=args.connect_timeout,
        read_timeout=args.read_timeout,
        api_key=args.api_key,
        username=args.username,
        password=args.password,
    )


def cmd_list(args: argparse.Namespace) -> int:
    setup_logging(args.log_level)

    input_path = _resolve_one_path(args.input, args.input_flag, "input file")
    if not input_path.exists():
        log.error("Input file not found: %s", input_path)
        return 2

    try:
        list_parquet_rows(input_path, limit=args.limit)
        return 0
    except Exception as e:
        log.error("Failed to list rows: %s", e)
        return 3


def cmd_inspect(args: argparse.Namespace) -> int:
    setup_logging(args.log_level)

    input_path = _resolve_one_path(args.input, args.input_flag, "input file")
    if not input_path.exists():
        log.error("Input file not found: %s", input_path)
        return 2

    try:
        inspect_parquet_schema(input_path)
        return 0
    except Exception as e:
        log.error("Failed to inspect schema: %s", e)
        return 3


def run(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Display version before executing any command
    print(f"Script Version: v{__version__}\n")

    if args.command == "generate":
        return cmd_generate(args)
    if args.command == "upload":
        return cmd_upload(args)
    if args.command == "list":
        return cmd_list(args)
    if args.command == "inspect":
        return cmd_inspect(args)

    parser.print_help()
    return 1


def main() -> None:
    try:
        raise SystemExit(run())
    except KeyboardInterrupt:
        # Exit code 130 is the conventional SIGINT exit status.
        log.error("Interrupted by user (Ctrl+C).")
        raise SystemExit(130)
