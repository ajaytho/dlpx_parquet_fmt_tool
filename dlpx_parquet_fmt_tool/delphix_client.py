from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple, Union

import requests

log = logging.getLogger(__name__)


class DelphixAuthError(RuntimeError):
    pass


class DelphixUploadError(RuntimeError):
    pass


TimeoutType = Union[float, Tuple[float, float]]  # requests supports float or (connect, read)


@dataclass
class DelphixConfig:
    engine: str
    protocol: str = "http"
    api_version: Optional[str] = None
    insecure: bool = False
    connect_timeout: float = 5.0
    read_timeout: float = 60.0

    @property
    def timeout(self) -> Tuple[float, float]:
        return (float(self.connect_timeout), float(self.read_timeout))


def _base_url(cfg: DelphixConfig) -> str:
    engine = cfg.engine.replace("http://", "").replace("https://", "").strip("/")
    return f"{cfg.protocol}://{engine}"


def _api_path(cfg: DelphixConfig, endpoint: str) -> str:
    if cfg.api_version:
        return endpoint.replace("/masking/api/", f"/masking/api/{cfg.api_version}/", 1)
    return endpoint


def login(cfg: DelphixConfig, username: str, password: str) -> str:
    url = _base_url(cfg) + _api_path(cfg, "/masking/api/login")
    verify = not cfg.insecure

    payload = {"username": username, "password": password}
    log.debug("POST %s (verify=%s, timeout=%s)", url, verify, cfg.timeout)

    try:
        r = requests.post(url, json=payload, timeout=cfg.timeout, verify=verify)
    except requests.exceptions.ConnectTimeout as e:
        raise DelphixAuthError(f"Login connect timeout to {url}") from e
    except requests.exceptions.ReadTimeout as e:
        raise DelphixAuthError(f"Login read timeout from {url}") from e
    except requests.RequestException as e:
        raise DelphixAuthError(f"Login request failed: {e}") from e

    if r.status_code in (401, 403):
        raise DelphixAuthError("Invalid credentials (HTTP %s)" % r.status_code)

    if not r.ok:
        raise DelphixAuthError(f"Login failed (HTTP {r.status_code}): {r.text[:500]}")

    token = r.headers.get("Authorization")
    if token:
        return token.strip()

    try:
        data = r.json()
        for key in ("Authorization", "authorization", "token", "session"):
            if key in data and isinstance(data[key], str) and data[key].strip():
                return data[key].strip()
    except Exception:
        pass

    raise DelphixAuthError("Login succeeded but no Authorization token was found in response.")


def upload_file_format(
    cfg: DelphixConfig,
    file_path: Path,
    token: str,
    file_format_type: str = "PARQUET",
) -> Tuple[bool, str]:
    """Upload a file-format definition to Delphix.

    Uses a fast connect timeout by default so unreachable engines fail quickly.
    """
    url = _base_url(cfg) + _api_path(cfg, "/masking/api/file-formats")
    verify = not cfg.insecure

    headers = {"accept": "application/json", "Authorization": token}

    if file_path.suffix.lower() in (".fmt", ".txt"):
        content_type = "text/plain"
    else:
        content_type = "application/octet-stream"

    f = file_path.open("rb")
    files = {"fileFormat": (file_path.name, f, content_type)}
    data = {"fileFormatType": file_format_type}

    log.info("Uploading file format to %s (type=%s, file=%s)", url, file_format_type, file_path.name)

    try:
        r = requests.post(url, headers=headers, files=files, data=data, timeout=cfg.timeout, verify=verify)
    except requests.exceptions.ConnectTimeout:
        return (False, f"Connect timeout to {url} (connect-timeout={cfg.connect_timeout}s).")
    except requests.exceptions.ReadTimeout:
        return (False, f"Read timeout from {url} (read-timeout={cfg.read_timeout}s).")
    except requests.RequestException as e:
        return (False, f"Upload request failed: {e}")
    finally:
        try:
            f.close()
        except Exception:
            pass

    if r.status_code in (401, 403):
        return (False, "Unauthorized: invalid or expired credentials/API key.")
    if r.status_code == 409:
        return (False, "File format already exists (HTTP 409).")
    if r.ok:
        msg = "Upload successful."
        try:
            j = r.json()
            if isinstance(j, dict):
                ident = j.get("id") or j.get("name") or j.get("fileFormatName")
                if ident:
                    msg += f" Returned: {ident}"
        except Exception:
            pass
        return (True, msg)

    err_text = r.text.strip()
    try:
        j = r.json()
        if isinstance(j, dict):
            err_text = j.get("error") or j.get("message") or err_text
    except Exception:
        pass

    return (False, f"Upload failed (HTTP {r.status_code}): {err_text[:800]}")
