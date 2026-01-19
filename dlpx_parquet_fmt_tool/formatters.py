from __future__ import annotations

import logging
from pathlib import Path
from typing import List

import pyarrow as pa
import pyarrow.parquet as pq

log = logging.getLogger(__name__)


def slice_parquet_rows(input_file: Path, output_file: Path, rows: int = 1) -> None:
    """Write a Parquet file containing the first `rows` rows from `input_file`.

    Reads row groups progressively to avoid loading entire files when unnecessary.
    """
    if rows <= 0:
        raise ValueError("--rows must be >= 1")

    pf = pq.ParquetFile(str(input_file))
    collected: List[pa.Table] = []
    remaining = rows

    log.debug("Input parquet: %s (row_groups=%s)", input_file, pf.num_row_groups)

    for rg in range(pf.num_row_groups):
        if remaining <= 0:
            break
        table = pf.read_row_group(rg)
        if table.num_rows == 0:
            continue
        take = min(remaining, table.num_rows)
        collected.append(table.slice(0, take))
        remaining -= take
        log.debug("Read row_group=%d, took=%d, remaining=%d", rg, take, remaining)

    if not collected:
        schema = pf.schema_arrow
        empty = pa.Table.from_arrays([pa.array([], type=f.type) for f in schema], names=schema.names)
        pq.write_table(empty, str(output_file))
        log.info("Wrote empty parquet (input had 0 rows): %s", output_file)
        return

    out_table = collected[0] if len(collected) == 1 else pa.concat_tables(collected, promote=True)
    pq.write_table(out_table, str(output_file))
    log.info("Sliced parquet with %d rows written to %s", out_table.num_rows, output_file)


def _sanitize_name(name: str | None) -> str:
    if not name:
        return "field"
    name = str(name)
    if name.strip().isdigit():
        return f"field_{name}"
    return "".join(c if (c.isalnum() or c == "_") else "_" for c in name)


def _format_type(pa_type: pa.DataType) -> tuple[str, str]:
    if pa.types.is_boolean(pa_type):
        return "boolean", ""
    if pa.types.is_int8(pa_type) or pa.types.is_int16(pa_type) or pa.types.is_int32(pa_type):
        return "int32", ""
    if pa.types.is_int64(pa_type):
        return "int64", ""
    if pa.types.is_uint8(pa_type) or pa.types.is_uint16(pa_type) or pa.types.is_uint32(pa_type):
        return "int32", ""
    if pa.types.is_uint64(pa_type):
        return "int64", ""
    if pa.types.is_float16(pa_type) or pa.types.is_float32(pa_type):
        return "float", ""
    if pa.types.is_float64(pa_type):
        return "double", ""
    if pa.types.is_string(pa_type) or pa.types.is_large_string(pa_type):
        return "binary", "(UTF8)"
    if pa.types.is_binary(pa_type) or pa.types.is_large_binary(pa_type):
        return "binary", ""
    if pa.types.is_decimal(pa_type):
        prec = pa_type.precision
        scale = pa_type.scale
        return "fixed_len_byte_array", f"(DECIMAL({prec},{scale}))"
    if pa.types.is_date32(pa_type) or pa.types.is_date64(pa_type):
        return "int32", "(DATE)"
    if pa.types.is_time32(pa_type):
        return "int32", "(TIME_MILLIS)"
    if pa.types.is_time64(pa_type):
        return "int64", "(TIME_MICROS)"
    if pa.types.is_timestamp(pa_type):
        tz = getattr(pa_type, "tz", None)
        logical = "(TIMESTAMP_MICROS)"
        if tz:
            logical += f" /* tz={tz} */"
        return "int64", logical
    return "binary", ""


def _print_field(field: pa.Field, indent: str = "") -> list[str]:
    lines: list[str] = []
    pa_type = field.type
    repetition = "optional" if field.nullable else "required"
    name = _sanitize_name(field.name)

    if pa.types.is_struct(pa_type):
        lines.append(f"{indent}{repetition} group {name} {{")
        for subfield in pa_type:
            lines.extend(_print_field(subfield, indent + "  "))
        lines.append(f"{indent}}}")
    elif pa.types.is_list(pa_type) or pa.types.is_large_list(pa_type):
        element_field = pa_type.value_field
        lines.append(f"{indent}{repetition} group {name} (LIST) {{")
        lines.append(f"{indent}  repeated group list {{")
        elem = pa.field("element", element_field.type, nullable=element_field.nullable)
        lines.extend(_print_field(elem, indent + "    "))
        lines.append(f"{indent}  }}")
        lines.append(f"{indent}}}")
    elif pa.types.is_map(pa_type):
        key_field = pa_type.key_field
        item_field = pa_type.item_field
        lines.append(f"{indent}{repetition} group {name} (MAP) {{")
        lines.append(f"{indent}  repeated group key_value {{")
        key_type, key_logical = _format_type(key_field.type)
        value_type, value_logical = _format_type(item_field.type)
        lines.append(f"{indent}    required {key_type} key {key_logical};".rstrip())
        lines.append(f"{indent}    optional {value_type} value {value_logical};".rstrip())
        lines.append(f"{indent}  }}")
        lines.append(f"{indent}}}")
    else:
        physical_type, logical_type = _format_type(pa_type)
        suffix = f" {logical_type}" if logical_type else ""
        lines.append(f"{indent}{repetition} {physical_type} {name}{suffix};".rstrip())

    return lines


def generate_delphix_schema_text(input_file: Path) -> str:
    pf = pq.ParquetFile(str(input_file))
    arrow_schema = pf.schema_arrow
    lines: list[str] = []
    lines.append("message root {")
    for field in arrow_schema:
        lines.extend(_print_field(field, indent="  "))
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_schema_file(input_file: Path, output_file: Path) -> None:
    text = generate_delphix_schema_text(input_file)
    output_file.write_text(text, encoding="utf-8")
    log.info("Generated schema file: %s", output_file)


def list_parquet_rows(input_file: Path, limit: int | None = None) -> None:
    """Read and display rows from a Parquet file.

    Args:
        input_file: Path to the Parquet file
        limit: Maximum number of rows to display (None = all rows)
    """
    pf = pq.ParquetFile(str(input_file))

    if limit is not None and limit <= 0:
        log.warning("Limit must be > 0. Showing all rows.")
        limit = None

    # Read the table
    if limit is None:
        table = pf.read()
    else:
        # Read row groups progressively until we have enough rows
        collected: List[pa.Table] = []
        remaining = limit

        for rg in range(pf.num_row_groups):
            if remaining <= 0:
                break
            rg_table = pf.read_row_group(rg)
            if rg_table.num_rows == 0:
                continue
            take = min(remaining, rg_table.num_rows)
            collected.append(rg_table.slice(0, take))
            remaining -= take

        if not collected:
            table = pf.read()
        else:
            table = collected[0] if len(collected) == 1 else pa.concat_tables(collected, promote=True)

    # Display metadata
    print(f"\n{'='*80}")
    print(f"File: {input_file.name}")
    print(f"Total rows in file: {pf.metadata.num_rows}")
    print(f"Number of row groups: {pf.num_row_groups}")
    print(f"Number of columns: {len(table.schema)}")
    if limit is not None:
        print(f"Displaying: {min(limit, table.num_rows)} rows")
    else:
        print(f"Displaying: all {table.num_rows} rows")
    print(f"{'='*80}\n")

    # Display the table
    if table.num_rows == 0:
        print("(No rows to display)")
    else:
        # Convert to pandas for pretty printing
        try:
            import pandas as pd
            df = table.to_pandas()
            # Configure pandas display options for better output
            with pd.option_context('display.max_columns', None,
                                   'display.max_rows', None,
                                   'display.width', None,
                                   'display.max_colwidth', 50):
                print(df)
        except ImportError:
            # Fallback: display using well-formatted table
            col_names = table.column_names

            # Prepare all data with proper string conversion
            rows_data = []
            for i in range(table.num_rows):
                row = []
                for col_name in col_names:
                    value = table.column(col_name)[i].as_py()
                    # Convert value to string, handling None values
                    if value is None:
                        str_value = "NULL"
                    else:
                        str_value = str(value)
                    # Truncate very long strings
                    if len(str_value) > 50:
                        str_value = str_value[:47] + "..."
                    row.append(str_value)
                rows_data.append(row)

            # Calculate column widths
            col_widths = [len(name) for name in col_names]
            for row in rows_data:
                for idx, cell in enumerate(row):
                    col_widths[idx] = max(col_widths[idx], len(cell))

            # Create format string for each row
            def format_row(values, widths):
                formatted = []
                for val, width in zip(values, widths):
                    formatted.append(val.ljust(width))
                return " | ".join(formatted)

            # Create separator lines
            top_border = "+-" + "-+-".join(["-" * width for width in col_widths]) + "-+"
            header_separator = "+-" + "=+-".join(["=" * width for width in col_widths]) + "=+"

            # Print header
            print(top_border)
            print("| " + format_row(col_names, col_widths) + " |")
            print(header_separator)

            # Print rows
            for row_data in rows_data:
                print("| " + format_row(row_data, col_widths) + " |")

            # Print bottom border
            print(top_border)

    print()


def inspect_parquet_schema(input_file: Path) -> None:
    """Inspect and display the schema of a Parquet file.

    Args:
        input_file: Path to the Parquet file
    """
    pf = pq.ParquetFile(str(input_file))

    print(f"\n{'='*80}")
    print(f"Parquet File Schema Inspection")
    print(f"File: {input_file.name}")
    print(f"{'='*80}\n")

    # File metadata
    print("File Metadata:")
    print(f"  Total rows: {pf.metadata.num_rows}")
    print(f"  Number of row groups: {pf.num_row_groups}")
    print(f"  Number of columns: {pf.metadata.num_columns}")
    print(f"  Created by: {pf.metadata.created_by or 'Unknown'}")
    print(f"  Format version: {pf.metadata.format_version}")
    print()

    # Schema - Arrow format
    print("Arrow Schema:")
    print("-" * 80)
    arrow_schema = pf.schema_arrow
    for i, field in enumerate(arrow_schema):
        nullable = "nullable" if field.nullable else "not null"
        print(f"  {i}. {field.name}: {field.type} ({nullable})")
    print()

    # Schema - Parquet format
    print("Parquet Schema:")
    print("-" * 80)
    parquet_schema = pf.schema
    print(parquet_schema)
    print()

    # Delphix format schema
    print("Delphix Format Schema:")
    print("-" * 80)
    delphix_schema = generate_delphix_schema_text(input_file)
    print(delphix_schema)

    # Row group information
    print("Row Groups:")
    print("-" * 80)
    for i in range(pf.num_row_groups):
        rg_meta = pf.metadata.row_group(i)
        print(f"  Row Group {i}:")
        print(f"    Rows: {rg_meta.num_rows}")
        print(f"    Total byte size: {rg_meta.total_byte_size:,} bytes")
        if i < 3:  # Show details for first 3 row groups only
            for col_idx in range(rg_meta.num_columns):
                col_meta = rg_meta.column(col_idx)
                print(f"      Column {col_idx} ({col_meta.path_in_schema}): "
                      f"{col_meta.total_compressed_size:,} bytes compressed, "
                      f"{col_meta.total_uncompressed_size:,} bytes uncompressed")
        elif i == 3:
            print(f"    ... ({pf.num_row_groups - 3} more row groups)")
            break
    print()


