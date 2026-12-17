import base64
import binascii
from collections import OrderedDict
from threading import Lock
from typing import Callable, Optional, Tuple

from fastapi.responses import RedirectResponse, Response

_IMAGE_CACHE_MAX = 128
_image_cache: "OrderedDict[str, Tuple[bytes, str]]" = OrderedDict()
_cache_lock = Lock()


def decode_data_uri_image(value: Optional[str]) -> Optional[Tuple[bytes, str]]:
    """Decode a data:image/...;base64,... string (or raw base64) into (bytes, media_type)."""
    if not value or not isinstance(value, str):
        return None

    text = value.strip()
    if not text:
        return None

    media_type = "image/png"
    payload = text

    if text.startswith("data:"):
        header, _, data_part = text.partition(",")
        if not data_part:
            return None
        meta = header[5:]
        mime_part = meta.split(";")[0].strip()
        if mime_part.startswith("image/"):
            media_type = mime_part
        payload = data_part

    try:
        raw = base64.b64decode(payload, validate=False)
    except (binascii.Error, ValueError):
        return None

    if not raw:
        return None

    return raw, media_type


def get_cached_image_response(
    cache_key: str,
    fetch_source: Callable[[], Optional[str]],
) -> Optional[Response]:
    """Return a cached binary HTTP Response for a stored image value or external URL."""
    with _cache_lock:
        cached = _image_cache.get(cache_key)
        if cached is not None:
            _image_cache.move_to_end(cache_key)
            raw_bytes, media_type = cached
            return Response(
                content=raw_bytes,
                media_type=media_type,
                headers={"Cache-Control": "public, max-age=86400"},
            )

    source = fetch_source()
    if not source or not isinstance(source, str):
        return None

    trimmed = source.strip()
    if trimmed.startswith(("http://", "https://", "/static/")):
        return RedirectResponse(url=trimmed, status_code=307)

    decoded = decode_data_uri_image(trimmed)
    if not decoded:
        return None

    raw_bytes, media_type = decoded
    with _cache_lock:
        _image_cache[cache_key] = (raw_bytes, media_type)
        _image_cache.move_to_end(cache_key)
        while len(_image_cache) > _IMAGE_CACHE_MAX:
            _image_cache.popitem(last=False)

    return Response(
        content=raw_bytes,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )
