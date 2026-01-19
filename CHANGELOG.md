# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] - 2026-01-16

### Initial Release

First public release of **dlpx_parquet_fmt_tool** - a CLI utility to generate and upload Delphix-compatible Parquet file format definitions.

#### Features

**Commands:**
- `generate` - Generate Parquet format files (sample or schema methods)
- `upload` - Upload format files to Delphix Masking/Compliance Engine
- `list` - Display rows from Parquet files with optional limit
- `inspect` - Inspect Parquet file schema with comprehensive details

**Generate Command:**
- Sample method: Create small parquet files with N rows
- Schema method: Generate .fmt/.txt format definition files
- Support for custom output directories
- Option to generate and upload in one step

**Upload Command:**
- Upload sample parquet format files
- Upload schema format files
- API key authentication (recommended)
- Username/password authentication with secure prompting

**List Command:**
- Display rows in well-formatted tabular output
- Optional row limit for large files
- File metadata display (rows, columns, row groups)
- Works with or without pandas dependency

**Inspect Command:**
- File metadata (rows, row groups, columns, format version)
- Arrow schema with types and nullability
- Parquet physical schema representation
- Delphix-compatible format schema preview
- Row group compression statistics

**General Features:**
- Configurable timeouts to prevent hanging
- Comprehensive logging with adjustable log levels (DEBUG, INFO, WARNING, ERROR)
- Flexible input specification (positional or flag-based)
- Protocol configuration (HTTP/HTTPS)
- Support for self-signed certificates (insecure mode)
- Error handling with meaningful exit codes

#### Exit Codes
- 0: Success
- 2: File not found
- 3: Authentication/processing failure
- 7: Upload request failed
- 8: Upload rejected by engine
- 9: Invalid arguments
- 130: Interrupted (Ctrl+C)

#### Use Cases
- Generate Delphix format files from Parquet data
- Upload format definitions to Delphix Compliance Engine
- Inspect and preview Parquet file contents
- Automate format file generation and deployment
- Demo and POC scenarios
