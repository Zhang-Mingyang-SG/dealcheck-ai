"""Tests for input checks."""
import base64
from types import SimpleNamespace

from inputs import check_images, check_text, prepare_images


def test_text_too_long():
    assert "10,000" in check_text("x" * 10_001)


def test_text_ok():
    assert check_text("Sofa $1,799") is None


def test_too_many_images():
    assert "3" in check_images([("a.png", 10, "image/png")] * 4)


def test_wrong_type():
    assert check_images([("a.gif", 10, "image/gif")]) is not None


def test_too_big():
    assert check_images([("a.png", 11 * 1024 * 1024, "image/png")]) is not None


def test_images_ok():
    assert check_images([("a.png", 10, "image/png"), ("b.webp", 5, "image/webp")]) is None


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def fake_file(name="a.png", data=PNG, mime="image/png", size=None):
    """A stand-in for Streamlit's UploadedFile."""
    return SimpleNamespace(name=name, size=len(data) if size is None else size, type=mime,
                           getvalue=lambda: data)


def test_prepare_valid_png():
    images, err = prepare_images([fake_file()])
    assert err is None
    assert images == [(PNG, "image/png")]


def test_prepare_four_files_error_mentions_three():
    images, err = prepare_images([fake_file() for _ in range(4)])
    assert images == [] and "3" in err


def test_prepare_gif_error():
    images, err = prepare_images([fake_file("a.gif", mime="image/gif")])
    assert images == [] and "a.gif" in err


def test_prepare_too_big_error():
    images, err = prepare_images([fake_file(size=11 * 1024 * 1024)])
    assert images == [] and "10 MB" in err


def test_prepare_derives_mime_from_extension():
    images, err = prepare_images([fake_file("Photo.JPG", mime="")])
    assert err is None and images[0][1] == "image/jpeg"
    images, err = prepare_images([fake_file("x.webp", mime="application/octet-stream")])
    assert err is None and images[0][1] == "image/webp"


def test_prepare_no_files():
    assert prepare_images([]) == ([], None)
