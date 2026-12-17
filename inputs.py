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


def guess_mime(name: str, mime: str | None) -> str:
    """Return the file's MIME type, falling back to its extension when the browser sent none."""
    mime = (mime or "").lower()
    if mime in ALLOWED_MIME:
        return mime
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if mime in ("", "application/octet-stream") and ext in EXT_MIME:
        return EXT_MIME[ext]
    return mime


def add_images(current: list[dict], new: list[dict]) -> tuple[list[dict], str | None]:
    """Merge new images into the attached list, skipping duplicates; return the list and any error.

    Each image is a dict with name, data (bytes), mime and id (a hash of the bytes). An image of the
    wrong type or size is skipped; once MAX_IMAGES are attached, the rest are skipped too.
    """
    import hashlib

    merged = list(current)
    seen = {img["id"] for img in merged}
    errors = []
    for img in new:
        img = {**img, "id": img.get("id") or hashlib.sha1(img["data"]).hexdigest()[:12]}
        if img["id"] in seen:
            continue
        problem = check_images([(img["name"], len(img["data"]), img["mime"])])
        if problem:
            errors.append(problem)
            continue
        if len(merged) >= MAX_IMAGES:
            errors.append(f"You can attach at most {MAX_IMAGES} screenshots, so {img['name']} was not added.")
            continue
        merged.append(img)
        seen.add(img["id"])
    return merged, (" ".join(errors) or None)


def is_blank(value) -> bool:
    """True for None, NaN and empty strings."""
    return value is None or (isinstance(value, float) and value != value) or (
        isinstance(value, str) and not value.strip())


def alternatives_from_rows(rows: list[dict]) -> list[dict]:
    """Turn alternatives table rows into dicts; rows with neither a name nor a price are skipped.

    A blank delivery or fee counts as 0, and a blank currency means the deal's currency.
    """
    alts = []
    for i, row in enumerate(rows, 1):
        name, price = row.get("Name"), row.get("Price")
        if is_blank(name) and is_blank(price):
            continue
        extra, fees, cur = row.get("Delivery / installation"), row.get("Fees"), row.get("Currency")
        alts.append({
            "name": f"Alternative {i}" if is_blank(name) else str(name).strip(),
            "price": None if is_blank(price) else float(price),
            "extra_costs": 0.0 if is_blank(extra) else float(extra),
            "fees": 0.0 if is_blank(fees) else float(fees),
            "currency": None if is_blank(cur) else str(cur).strip(),
        })
    return alts
