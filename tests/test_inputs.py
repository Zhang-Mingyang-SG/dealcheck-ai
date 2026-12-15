"""Tests for input checks."""
from inputs import check_images, check_text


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
