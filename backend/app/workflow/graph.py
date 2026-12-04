from functools import partial
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from app.core.config import image_output_dir
from app.infrastructure.svg_generator import SvgGenerator
from app.workflow import nodes
from app.workflow.routing import route_after_approval, route_after_image
from app.workflow.state import AgentState, RunFields


def build_graph(
    output_dir: Path | None = None,
    *,
    search_delay: float = 1.5,
    image_delay: float = 4.0,
) -> CompiledStateGraph[AgentState, None, RunFields, AgentState]:
    generator = SvgGenerator(output_dir or image_output_dir(), delay=image_delay)
    graph = StateGraph(AgentState, input_schema=RunFields)
    graph.add_node("search", partial(nodes.search_node, delay=search_delay))
    graph.add_node("prompt", nodes.prompt_node)
    graph.add_node("approval", nodes.approval_node)
    graph.add_node("generate_image", partial(nodes.generate_image_node, generator=generator))
    graph.add_node("final_response", nodes.final_response_node)

    graph.add_edge(START, "search")
    graph.add_edge("search", "prompt")
    graph.add_edge("prompt", "approval")
    graph.add_conditional_edges(
        "approval",
        route_after_approval,
        {"approve": "generate_image", "edit_approve": "generate_image", "reject": END},
    )
    graph.add_conditional_edges(
        "generate_image",
        route_after_image,
        {"complete": "final_response", "failed": END},
    )
    graph.add_edge("final_response", END)
    return graph.compile(checkpointer=InMemorySaver())
