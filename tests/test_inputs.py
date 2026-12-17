"""Tests for input checks."""
import base64
from types import SimpleNamespace

import inputs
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


def img(name, data, mime="image/png"):
    """An image dict as the app stores it, before it has an id."""
    return {"name": name, "data": data, "mime": mime}


def test_add_images_merges_and_skips_duplicates():
    merged, err = inputs.add_images([], [img("a.png", b"1"), img("a-again.png", b"1"), img("b.png", b"2")])
    assert err is None
    assert [i["name"] for i in merged] == ["a.png", "b.png"]
    assert all(i["id"] for i in merged)
    again, err = inputs.add_images(merged, [img("b.png", b"2")])
    assert err is None and again == merged


def test_add_images_stops_at_the_limit():
    merged, err = inputs.add_images([], [img(f"{n}.png", bytes([n])) for n in range(5)])
    assert [i["name"] for i in merged] == ["0.png", "1.png", "2.png"]
    assert "at most 3" in err and "3.png" in err and "4.png" in err


def test_add_images_rejects_wrong_type_and_size():
    merged, err = inputs.add_images([], [img("a.gif", b"1", "image/gif"),
                                         img("big.png", b"x" * (inputs.MAX_IMAGE_BYTES + 1))])
    assert merged == []
    assert "a.gif is not a JPEG, PNG or WebP image." in err and "big.png is larger than 10 MB." in err


def test_guess_mime_falls_back_to_extension():
    assert inputs.guess_mime("a.JPG", "application/octet-stream") == "image/jpeg"
    assert inputs.guess_mime("a.png", "image/png") == "image/png"
    assert inputs.guess_mime("a.gif", "image/gif") == "image/gif"
