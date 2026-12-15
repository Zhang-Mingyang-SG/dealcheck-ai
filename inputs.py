"""Input checks and in-memory preparation for pasted text and uploaded images."""

MAX_TEXT_CHARS = 10_000
MAX_IMAGES = 3
MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}


def check_text(text: str) -> str | None:
    """Return an error message if the text is too long, else None."""
    if len(text) > MAX_TEXT_CHARS:
        return f"The text is {len(text):,} characters; the limit is {MAX_TEXT_CHARS:,}. Please shorten it."
    return None


def check_images(files: list[tuple[str, int, str]]) -> str | None:
    """Return an error message for too many, wrongly typed or oversized images, else None."""
    if len(files) > MAX_IMAGES:
        return f"Please upload at most {MAX_IMAGES} images."
    for name, size, mime in files:
        if mime not in ALLOWED_MIME:
            return f"{name} is not a JPEG, PNG or WebP image."
        if size > MAX_IMAGE_BYTES:
            return f"{name} is larger than {MAX_IMAGE_BYTES // (1024 * 1024)} MB."
    return None


EXT_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def prepare_images(files) -> tuple[list[tuple[bytes, str]], str | None]:
    """Turn uploaded files into (bytes, mime) pairs in memory, or return an error message."""
    meta = []
    for f in files or []:
        mime = (getattr(f, "type", "") or "").lower()
        if mime not in ALLOWED_MIME:
            ext = f.name.rsplit(".", 1)[-1].lower() if "." in f.name else ""
            if mime in ("", "application/octet-stream") and ext in EXT_MIME:
                mime = EXT_MIME[ext]
        meta.append((f.name, f.size, mime))
    problem = check_images(meta)
    if problem:
        return [], problem
    return [(f.getvalue(), m[2]) for f, m in zip(files or [], meta)], None
