from uuid import uuid4
from xml.etree import ElementTree as ET

import pytest
from langgraph.types import Command
from pydantic import ValidationError

from app.workflow.graph import build_graph

SVG_NS = {"svg": "http://www.w3.org/2000/svg"}


def start_run(graph, user_input="帮我生成一张未来科技城市的图片"):
    config = {"configurable": {"thread_id": uuid4().hex}}
    paused = graph.invoke(
        {"run_id": uuid4().hex, "user_input": user_input},
        config=config,
        version="v2",
    )
    return config, paused


@pytest.mark.parametrize("decision", ["approve", "edit_approve", "reject"])
def test_approval_flow(workflow, tmp_path, decision):
    graph, search, prompt, generate, write_svg = workflow
    config, paused = start_run(graph)
    snapshot = graph.get_state(config)

    assert snapshot.next == ("approval",)
    assert snapshot.values["status"] == "WAITING_APPROVAL"
    assert len(paused.value["search_results"]) == 3
    assert len(paused.interrupts) == 1
    assert paused.interrupts[0].value == {
        "approval_id": paused.value["run_id"],
        "prompt": paused.value["prompt"],
        "explanation": paused.value["prompt_explanation"],
    }
    search.assert_called_once()
    prompt.assert_called_once()
    generate.assert_not_called()
    write_svg.assert_not_called()
    assert not list(tmp_path.iterdir())

    resume = {"decision": decision}
    expected_prompt = paused.value["prompt"]
    if decision == "edit_approve":
        expected_prompt = '雨中的未来科技城市 <青色> & "暖光"\r\n倒影'
        resume["edited_prompt"] = expected_prompt

    resumed = graph.invoke(
        Command(resume={snapshot.interrupts[0].id: resume}), config=config, version="v2"
    )
    result = resumed.value

    assert not resumed.interrupts
    assert graph.get_state(config).next == ()
    assert result["run_id"] == paused.value["run_id"]
    assert result["approval_decision"] == decision
    assert result["search_results"] == paused.value["search_results"]
    assert result["prompt"] == expected_prompt
    search.assert_called_once()
    prompt.assert_called_once()

    if decision == "reject":
        assert result["status"] == "REJECTED"
        assert "generated_image" not in result
        assert "final_response" not in result
        generate.assert_not_called()
        write_svg.assert_not_called()
        assert not list(tmp_path.iterdir())
    else:
        assert result["status"] == "COMPLETED"
        assert expected_prompt in result["final_response"]
        generate.assert_called_once()
        write_svg.assert_called_once()

        (svg_path,) = tmp_path.iterdir()
        image = result["generated_image"]
        assert svg_path.name == f"{image['image_id']}.svg"
        assert image["image_url"] == svg_path.as_uri()
        assert image["mime_type"] == "image/svg+xml"
        assert image["prompt"] == expected_prompt
        svg = ET.parse(svg_path).getroot()
        assert svg.findtext("svg:desc", namespaces=SVG_NS) == expected_prompt
        assert svg.find("svg:text/svg:tspan", SVG_NS) is not None


def test_replay_from_before_image_reuses_svg(workflow, tmp_path):
    graph, search, prompt, generate, write_svg = workflow
    config, _ = start_run(graph)
    first = graph.invoke(Command(resume={"decision": "approve"}), config=config, version="v2")
    before_image = next(
        state for state in graph.get_state_history(config) if state.next == ("generate_image",)
    )

    replay = graph.invoke(None, config=before_image.config, version="v2")

    assert replay.value["status"] == "COMPLETED"
    assert replay.value["generated_image"] == first.value["generated_image"]
    search.assert_called_once()
    prompt.assert_called_once()
    assert generate.call_count == 2
    write_svg.assert_called_once()
    assert len(list(tmp_path.iterdir())) == 1


def test_duplicate_resume_after_completion_has_no_side_effects(workflow, tmp_path):
    graph, search, prompt, generate, write_svg = workflow
    config, _ = start_run(graph)
    completed = graph.invoke(Command(resume={"decision": "approve"}), config=config, version="v2")

    duplicate = graph.invoke(Command(resume={"decision": "reject"}), config=config, version="v2")

    assert duplicate.value == completed.value
    assert graph.get_state(config).next == ()
    search.assert_called_once()
    prompt.assert_called_once()
    generate.assert_called_once()
    write_svg.assert_called_once()
    assert len(list(tmp_path.iterdir())) == 1


def test_workflow_checkpoints_are_isolated_by_thread_id(workflow):
    graph, search, prompt, generate, write_svg = workflow
    first_config, first = start_run(graph, "未来城市")
    second_config, second = start_run(graph, "森林木屋")

    graph.invoke(Command(resume={"decision": "reject"}), config=first_config, version="v2")

    assert graph.get_state(first_config).values["status"] == "REJECTED"
    assert graph.get_state(second_config).values == second.value
    assert graph.get_state(second_config).next == ("approval",)
    assert first.value["prompt"] != second.value["prompt"]
    assert search.call_count == prompt.call_count == 2
    generate.assert_not_called()
    write_svg.assert_not_called()


@pytest.mark.parametrize(
    "invalid",
    [
        {"decision": "unknown"},
        {"decision": "edit_approve"},
        {"decision": "edit_approve", "edited_prompt": "  "},
    ],
)
def test_invalid_approval_can_be_corrected(workflow, invalid):
    graph, search, prompt, generate, write_svg = workflow
    config, _ = start_run(graph)

    with pytest.raises(ValidationError):
        graph.invoke(Command(resume=invalid), config=config, version="v2")

    generate.assert_not_called()
    write_svg.assert_not_called()
    result = graph.invoke(Command(resume={"decision": "approve"}), config=config, version="v2")
    assert result.value["status"] == "COMPLETED"
    search.assert_called_once()
    prompt.assert_called_once()
    generate.assert_called_once()
    write_svg.assert_called_once()


def test_blank_user_input_is_rejected(workflow):
    graph, _, prompt, generate, write_svg = workflow

    with pytest.raises(ValidationError, match="user_input"):
        start_run(graph, " \t ")

    prompt.assert_not_called()
    generate.assert_not_called()
    write_svg.assert_not_called()


def test_svg_write_failure_ends_workflow(tmp_path):
    output_dir = tmp_path / "blocked"
    output_dir.touch()
    graph = build_graph(output_dir, search_delay=0, image_delay=0)
    config, _ = start_run(graph)

    result = graph.invoke(Command(resume={"decision": "approve"}), config=config, version="v2")

    assert result.value["status"] == "FAILED"
    assert result.value["error"] == "SVG 生成失败"
    assert "final_response" not in result.value
    assert "generated_image" not in result.value
    assert graph.get_state(config).next == ()
