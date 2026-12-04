from unittest.mock import patch

import pytest

from app.infrastructure.svg_generator import SvgGenerator
from app.workflow import nodes
from app.workflow.graph import build_graph


@pytest.fixture
def workflow(tmp_path):
    with (
        patch.object(nodes, "search_node", autospec=True, side_effect=nodes.search_node) as search,
        patch.object(nodes, "prompt_node", autospec=True, side_effect=nodes.prompt_node) as prompt,
        patch.object(
            nodes, "generate_image_node", autospec=True, side_effect=nodes.generate_image_node
        ) as generate,
        patch.object(
            SvgGenerator, "_write_svg", autospec=True, side_effect=SvgGenerator._write_svg
        ) as write_svg,
    ):
        graph = build_graph(tmp_path, search_delay=0, image_delay=0)
        yield graph, search, prompt, generate, write_svg
