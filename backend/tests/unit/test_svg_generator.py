from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from xml.etree import ElementTree as ET

import pytest

from app.infrastructure.svg_generator import SvgGenerator

SVG = "{http://www.w3.org/2000/svg}"


def test_svg_escapes_markup_and_preserves_prompt(tmp_path):
    prompt = "<script>alert('x')</script> & \"双引号\" ]]> 🏙️\r\n第二行\t末尾"
    generator = SvgGenerator(tmp_path, delay=0)
    image = generator.generate("../task", prompt)
    (file,) = tmp_path.iterdir()
    tree = ET.parse(file)

    assert tree.getroot().tag == f"{SVG}svg"
    assert tree.findtext(f"{SVG}desc") == prompt == image["prompt"]
    assert tree.find(f".//{SVG}script") is None
    assert tree.find(f".//{SVG}tspan") is not None
    assert file.stem == image["image_id"]
    assert image["image_url"] == file.as_uri()
    assert generator.generate("../task", prompt) == image


@pytest.mark.parametrize("prompt", ["包含\x00", "代理字符\ud800", " \t "])
def test_invalid_prompt_cannot_publish_svg(tmp_path, prompt):
    with pytest.raises(ValueError):
        SvgGenerator(tmp_path, delay=0).generate("run", prompt)

    assert not list(tmp_path.iterdir())


def test_failed_atomic_publish_cleans_temporary_file(tmp_path, monkeypatch):
    generator = SvgGenerator(tmp_path, delay=0)

    def deny_replace(source, _target):
        assert source.is_file()
        raise PermissionError("publish failed")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "replace", deny_replace)
        with pytest.raises(PermissionError, match="publish failed"):
            generator.generate("run", "海边城市")

    assert not list(tmp_path.iterdir())
    generator.generate("run", "海边城市")
    assert len(list(tmp_path.glob("*.svg"))) == 1


def test_concurrent_same_image_is_written_once(tmp_path, monkeypatch):
    generator = SvgGenerator(tmp_path, delay=0)
    start = Barrier(6)
    write_svg = generator._write_svg
    writes = []

    def tracked_write(path, prompt):
        writes.append(path)
        return write_svg(path, prompt)

    def generate(_):
        start.wait(timeout=5)
        return generator.generate("same-run", "未来城市")

    monkeypatch.setattr(generator, "_write_svg", tracked_write)
    with ThreadPoolExecutor(max_workers=6) as pool:
        images = list(pool.map(generate, range(6)))

    assert all(image == images[0] for image in images)
    assert len(writes) == 1
    assert list(tmp_path.iterdir()) == writes
    with pytest.raises(OSError, match="其他提示词"):
        generator.generate("same-run", "另一个提示词")
    assert generator.generate("same-run", "未来城市") == images[0]
