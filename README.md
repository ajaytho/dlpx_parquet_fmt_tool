# dlpx_parquet_fmt_tool

`dlpx_parquet_fmt_tool` is a demo-ready CLI utility to generate and upload **Delphix-compatible Parquet file format definitions** for use with **Delphix Masking / Compliance Engine**.

---

## What this tool does

- **List rows** from Parquet files with optional row limits
- **Inspect schema** of Parquet files (Arrow, Parquet, and Delphix formats)
- Generate **Parquet sample format files** (small parquet with N rows)
- Generate **Parquet schema format files** (`.fmt` / `.txt`)
- Upload either **sample parquet** or **schema format** to Delphix
- Authenticate using **API key** or **username/password**
- Suitable for demo, POCs, and automation

---

## Requirements

- Network access to Delphix Masking / Compliance Engine
- Valid **Delphix API key** or **username/password**

---

## Installation for Development

### Prerequisites

- Python 3.8 or higher
- pip

### Install dependencies

```bash
pip install -r requirements.txt
```

### Verify installation

```bash
python dlpx_parquet_fmt_tool.py --help
```

You should see the command help with all available commands: `generate`, `upload`, `list`, and `inspect`.

---

## CLI Overview

```bash
dlpx_parquet_fmt_tool <command> [options]
```

### Commands

| Command   | Description                                  |
|----------|----------------------------------------------|
| generate | Generate a format file from Parquet input    |
| upload   | Upload an existing format file to Delphix    |
| list     | List rows from a Parquet file                |
| inspect  | Inspect the schema of a Parquet file         |

---

## Generate Commands

### Generate sample parquet format

```bash
dlpx_parquet_fmt_tool generate input.parquet --method sample
```

Output:
```
input.fmt.parquet
```

Generate with specific row count:

```bash
dlpx_parquet_fmt_tool generate input.parquet --method sample --rows 5
```

---

### Generate schema format file

```bash
dlpx_parquet_fmt_tool generate input.parquet --method schema
```

Output:
```
input.parquet.fmt
```

---

### Specify output directory

```bash
dlpx_parquet_fmt_tool generate input.parquet --method sample --out-dir ./out
```

---

### Generate and upload in one step

```bash
dlpx_parquet_fmt_tool generate input.parquet --method sample --upload \
  --engine <ENGINE> --api-key <TOKEN>
```

---

## List Commands

### List all rows from a Parquet file

```bash
dlpx_parquet_fmt_tool list input.parquet
```

This will display:
- File metadata (total rows, row groups, columns)
- All rows from the Parquet file in a tabular format

---

### List limited number of rows

```bash
dlpx_parquet_fmt_tool list input.parquet --limit 10
```

This displays only the first 10 rows, useful for large files.

---

## Inspect Commands

### Inspect Parquet file schema

```bash
dlpx_parquet_fmt_tool inspect input.parquet
```

This displays comprehensive schema information:
- **File metadata** (total rows, row groups, columns, format version)
- **Arrow schema** (field names, types, nullability)
- **Parquet schema** (physical storage format)
- **Delphix format schema** (compatible format definition)
- **Row group details** (size, compression info)

This is useful for understanding the structure of a Parquet file before generating format definitions.

---

## Upload Commands

### Upload sample parquet format

Requirements:
- File must end with `.parquet`
- Use `--method sample`

```bash
dlpx_parquet_fmt_tool upload part-000000000000.fmt.parquet \
  --method sample \
  --engine <ENGINE> --api-key <TOKEN>
```

---

### Upload schema format file

Requirements:
- File must end with `.fmt` or `.txt`
- Use `--method schema`

```bash
dlpx_parquet_fmt_tool upload part-000000000000.parquet.fmt \
  --method schema \
  --engine <ENGINE> --api-key <TOKEN>
```

---

## Authentication

### API Key (recommended)

```bash
--api-key <TOKEN>
```

No login API call is made.

---

### Username / Password

```bash
--username admin --password mypassword
```

If `--password` is omitted, you will be prompted securely.

---

## Timeouts (no hanging)

Defaults:
- Connect timeout: **5 seconds**
- Read timeout: **60 seconds**

Override if needed:

```bash
dlpx_parquet_fmt_tool upload file.fmt.parquet --method schema \
  --engine <ENGINE> --api-key <TOKEN> \
  --connect-timeout 3 --read-timeout 15
```

---

## Logging

Control verbosity:

```bash
--log-level DEBUG | INFO | WARNING | ERROR
```

---

## Exit Codes

| Code | Meaning                         |
|-----:|---------------------------------|
| 0    | Success                         |
| 2    | File not found                  |
| 3    | Authentication failure          |
| 7    | Upload request failed           |
| 8    | Upload rejected by engine       |
| 9    | Invalid arguments               |
| 130  | Interrupted (Ctrl+C)            |

---

## Troubleshooting

### API key works in curl but not CLI
- Verify engine hostname
- Verify protocol (`http` vs `https`)
- Test manually:

```bash
curl -H "Authorization: <TOKEN>" http://engine/masking/api/applications
```

---

### Connection timeout
- Engine unreachable (VPN, DNS, security group)
- Reduce timeout to fail faster:

```bash
--connect-timeout 2
```

---

## Typical Workflows

### Workflow 1: Inspect, Generate, and Upload

```bash
# 1. Inspect the Parquet file to understand its schema
dlpx_parquet_fmt_tool inspect data.parquet

# 2. Preview the data
dlpx_parquet_fmt_tool list data.parquet --limit 5

# 3. Generate format file
dlpx_parquet_fmt_tool generate data.parquet --method sample

# 4. Upload to Delphix
dlpx_parquet_fmt_tool upload data.fmt.parquet --method sample \
  --engine <ENGINE> --api-key <TOKEN>
```

### Workflow 2: Quick Generate and Upload

```bash
dlpx_parquet_fmt_tool generate data.parquet --method sample --upload \
  --engine <ENGINE> --api-key <TOKEN>
```

### Workflow 3: Schema-based Upload

```bash
dlpx_parquet_fmt_tool generate data.parquet --method schema
dlpx_parquet_fmt_tool upload data.parquet.fmt --method schema \
  --engine <ENGINE> --api-key <TOKEN>
```

---

## Summary

This tool is suitable for:
- demos
- POCs
- Automation and scripting

