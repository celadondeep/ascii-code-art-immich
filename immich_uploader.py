"""Immich REST API client for uploading generated PNG snapshots and MP4 animations.

Configuration is read from environment variables or a local `.env` file:
    IMMICH_URL=https://your-immich-server.example.com
    IMMICH_API_KEY=your_api_key_here
    IMMICH_ALBUM_ID=optional_album_uuid
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import mimetypes
import os
from pathlib import Path
from typing import Any

import requests


@dataclass(frozen=True)
class ImmichConfig:
    base_url: str
    api_key: str
    album_id: str | None = None
    verify_ssl: bool = True


def load_dotenv(env_path: Path | None = None) -> dict[str, str]:
    """Read key=value pairs from a local .env file without extra dependencies."""
    if env_path is None:
        env_path = Path(__file__).resolve().parent / ".env"
    values: dict[str, str] = {}
    if not env_path.is_file():
        return values

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


def _normalize_api_base(url: str) -> str:
    clean = url.strip().rstrip("/")
    if clean.endswith("/api"):
        return clean
    return f"{clean}/api"


def get_immich_config(
    url_override: str | None = None,
    api_key_override: str | None = None,
    album_id_override: str | None = None,
) -> ImmichConfig:
    env_file = load_dotenv()

    def _pick(override: str | None, env_key: str, default: str = "") -> str:
        if override and override.strip():
            return override.strip()
        return (os.environ.get(env_key) or env_file.get(env_key) or default).strip()

    raw_url = _pick(url_override, "IMMICH_URL")
    api_key = _pick(api_key_override, "IMMICH_API_KEY")
    album_id = _pick(album_id_override, "IMMICH_ALBUM_ID") or None
    verify_str = _pick(None, "IMMICH_VERIFY_SSL", "true").lower()
    verify_ssl = verify_str not in ("0", "false", "no")

    if not raw_url:
        raise ValueError(
            "Nerastas IMMICH_URL. Sukurkite .env failą pagal .env.example arba nurodykite --immich-url."
        )
    if not api_key:
        raise ValueError(
            "Nerastas IMMICH_API_KEY. Įrašykite savo Immich API raktą į .env arba nurodykite --immich-key."
        )

    return ImmichConfig(
        base_url=_normalize_api_base(raw_url),
        api_key=api_key,
        album_id=album_id,
        verify_ssl=verify_ssl,
    )


def test_immich_connection(config: ImmichConfig) -> dict[str, Any]:
    """Verify Immich server reachability and API key validity via GET /api/users/me."""
    resp = requests.get(
        f"{config.base_url}/users/me",
        headers={"x-api-key": config.api_key, "Accept": "application/json"},
        timeout=15,
        verify=config.verify_ssl,
    )
    resp.raise_for_status()
    return resp.json()


def add_asset_to_album(config: ImmichConfig, album_id: str, asset_id: str) -> dict[str, Any]:
    """Attach an uploaded asset ID to an Immich album via PUT /api/albums/{id}/assets."""
    resp = requests.put(
        f"{config.base_url}/albums/{album_id}/assets",
        headers={
            "x-api-key": config.api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        json={"ids": [asset_id]},
        timeout=20,
        verify=config.verify_ssl,
    )
    resp.raise_for_status()
    return resp.json()


def upload_asset_to_immich(
    file_path: Path,
    config: ImmichConfig,
    is_favorite: bool = False,
) -> dict[str, Any]:
    """Upload a local image or video file to Immich via POST /api/assets."""
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Failas nerastas: {path}")

    stat = path.stat()
    created_iso = datetime.fromtimestamp(stat.st_ctime, tz=timezone.utc).isoformat()
    modified_iso = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()
    mime_type, _ = mimetypes.guess_type(path.name)
    if not mime_type:
        mime_type = "video/mp4" if path.suffix.lower() == ".mp4" else "application/octet-stream"

    device_asset_id = f"ascii-tree-{path.name}-{stat.st_size}-{int(stat.st_mtime)}"
    data = {
        "deviceAssetId": device_asset_id,
        "deviceId": "ascii-code-art-python",
        "fileCreatedAt": created_iso,
        "fileModifiedAt": modified_iso,
        "isFavorite": "true" if is_favorite else "false",
    }

    with path.open("rb") as fh:
        files = {"assetData": (path.name, fh, mime_type)}
        resp = requests.post(
            f"{config.base_url}/assets",
            headers={"x-api-key": config.api_key, "Accept": "application/json"},
            data=data,
            files=files,
            timeout=180,
            verify=config.verify_ssl,
        )
    resp.raise_for_status()
    result = resp.json()

    asset_id = result.get("id")
    if config.album_id and asset_id:
        add_asset_to_album(config, config.album_id, str(asset_id))
        result["addedToAlbum"] = config.album_id

    return result
