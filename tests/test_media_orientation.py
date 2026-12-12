import sys
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from goofish_cli.commands.media.upload import orient_jpeg


def test_noop_and_missing_pillow(monkeypatch):
    for content in (b"PNG original", b"GIF89a", b"RIFF WEBP"):
        assert orient_jpeg(content) is content
    monkeypatch.setitem(sys.modules, "PIL", None)
    original = b"\xff\xd8fake jpeg"
    assert orient_jpeg(original) is original


@pytest.mark.parametrize("orientation", range(1, 9))
def test_optional_pillow_path(monkeypatch, orientation):
    image = Mock(format="JPEG", info={})
    image.getexif.return_value = {274: orientation}
    image.__enter__ = Mock(return_value=image)
    image.__exit__ = Mock(return_value=False)
    oriented = Mock()
    oriented.save.side_effect = lambda output, **kw: output.write(b"rotated")
    ops = Mock()
    ops.exif_transpose.return_value = oriented
    monkeypatch.setitem(sys.modules, "PIL", SimpleNamespace(Image=SimpleNamespace(open=lambda _: image), ImageOps=ops))
    original = b"\xff\xd8fake jpeg"
    assert orient_jpeg(original) == (original if orientation == 1 else b"rotated")
    assert ops.exif_transpose.call_count == (orientation != 1)


@pytest.mark.parametrize("orientation", range(2, 9))
def test_real_pillow_transpose_when_installed(orientation):
    image = pytest.importorskip("PIL.Image")
    source = image.new("RGB", (12, 8), "red")
    exif = source.getexif()
    exif[274] = orientation
    output = BytesIO()
    source.save(output, format="JPEG", exif=exif)
    corrected = orient_jpeg(output.getvalue())
    with image.open(BytesIO(corrected)) as result:
        assert result.size == ((8, 12) if orientation >= 5 else (12, 8))
        assert result.getexif().get(274, 1) == 1
    assert orient_jpeg(corrected) == corrected
