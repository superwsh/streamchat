import logging
from _thread import LockType
from pathlib import Path
from tempfile import NamedTemporaryFile
from textwrap import wrap
from threading import Lock
from uuid import NAMESPACE_URL, uuid5
from weakref import WeakValueDictionary
from xml.etree import ElementTree as ET

from app.core.cancellation import check_cancelled, interruptible_sleep as sleep
from app.models.run import GeneratedImage, validate_text

_SVG_NS = "http://www.w3.org/2000/svg"
logger = logging.getLogger(__name__)


class SvgGenerator:
    def __init__(self, output_dir: Path, *, delay: float) -> None:
        self.output_dir = output_dir.resolve()
        self.delay = delay
        self._locks_guard = Lock()
        self._image_locks: WeakValueDictionary[str, LockType] = WeakValueDictionary()

    def generate(self, run_id: str, prompt: str) -> GeneratedImage:
        validate_text(prompt)
        image_id = uuid5(NAMESPACE_URL, f"streamchat:image:{run_id}").hex
        path = self.output_dir / f"{image_id}.svg"

        with self._locks_guard:
            lock = self._image_locks.get(image_id)
            if lock is None:
                lock = Lock()
                self._image_locks[image_id] = lock

        # 复用本次运行已写入的文件，覆盖文件写入后、checkpoint 提交前的重试。
        with lock:
            if path.is_symlink():
                raise OSError("生图文件不能是符号链接")
            if path.exists():
                svg = ET.parse(path).getroot()
                if svg.tag != f"{{{_SVG_NS}}}svg" or svg.findtext(f"{{{_SVG_NS}}}desc") != prompt:
                    raise OSError("运行任务已存在使用其他提示词的 SVG")
                try:
                    width, height = int(svg.attrib["width"]), int(svg.attrib["height"])
                except (KeyError, ValueError) as error:
                    raise OSError("已保存的 SVG 缺少有效尺寸") from error
                if width <= 0 or height <= 0:
                    raise OSError("已保存的 SVG 缺少有效尺寸")
            else:
                logger.info("开始模拟生图 run_id=%s image_id=%s", run_id, image_id)
                sleep(self.delay)
                width, height = self._write_svg(path, prompt)

        return {
            "image_id": image_id,
            "image_url": path.as_uri(),
            "prompt": prompt,
            "mime_type": "image/svg+xml",
            "width": width,
            "height": height,
        }

    def _write_svg(self, path: Path, prompt: str) -> tuple[int, int]:
        lines = [
            line
            for paragraph in prompt.splitlines()
            for line in (wrap(paragraph, width=48) or [""])
        ]
        width = 1000
        height = max(300, 178 + 30 * len(lines))
        svg = ET.Element(
            "svg", xmlns=_SVG_NS, width=str(width), height=str(height),
            viewBox=f"0 0 {width} {height}", role="img",
        )
        ET.SubElement(svg, "title").text = "Streamchat · 生图预览"
        ET.SubElement(svg, "desc").text = prompt
        ET.SubElement(svg, "rect", width=str(width), height=str(height), fill="#102235")
        ET.SubElement(svg, "circle", cx="930", cy="75", r="110", fill="#1b4657")
        ET.SubElement(svg, "rect", x="42", y="54", width="6", height="38", fill="#76d6c5")
        ET.SubElement(svg, "text", x="66", y="83", fill="#e9fcff", **{"font-size": "28"}).text = (
            "本次生图提示词"
        )
        text = ET.SubElement(
            svg, "text", fill="#deedf0",
            **{"font-size": "18", "font-family": "sans-serif"},
        )
        for index, line in enumerate(lines):
            ET.SubElement(text, "tspan", x="66", y=str(142 + 30 * index)).text = line

        path.parent.mkdir(parents=True, exist_ok=True)
        data = ET.tostring(svg, encoding="utf-8", xml_declaration=True)
        data = data.replace(b"\r", b"&#13;")
        temporary_path = None
        try:
            with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as temporary:
                temporary_path = Path(temporary.name)
                temporary.write(data)
            check_cancelled()
            temporary_path.replace(path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
        return width, height
