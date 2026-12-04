import logging
from xml.etree.ElementTree import ParseError

from langgraph.types import interrupt

from app.core.cancellation import check_cancelled, interruptible_sleep as sleep

from app.infrastructure.svg_generator import SvgGenerator
from app.models.run import ApprovalInput, RunInput, SearchResult
from app.workflow.prompts import build_prompt
from app.workflow.state import AgentState

logger = logging.getLogger(__name__)


def search_node(state: AgentState, *, delay: float) -> dict[str, object]:
    check_cancelled()
    request = RunInput(run_id=state["run_id"], user_input=state["user_input"])
    logger.info("开始模拟搜索 run_id=%s", request.run_id)
    sleep(delay)
    check_cancelled()
    results: list[SearchResult] = [
        {
            "title": "构图参考",
            "description": "采用清晰的视觉主体和层次分明的构图",
            "url": "https://example.com/references/composition",
        },
        {
            "title": "光线参考",
            "description": "使用统一色调和有方向的光线",
            "url": "https://example.com/references/lighting",
        },
        {
            "title": "细节参考",
            "description": "用材质纹理和环境细节增强画面质感",
            "url": "https://example.com/references/details",
        },
    ]
    return {"search_results": results, "status": "RUNNING"}


def prompt_node(state: AgentState) -> dict[str, object]:
    check_cancelled()
    prompt, explanation = build_prompt(state["user_input"], state["search_results"])
    logger.info("提示词已生成，等待审批 run_id=%s", state["run_id"])
    return {
        "prompt": prompt,
        "prompt_explanation": explanation,
        "status": "WAITING_APPROVAL",
    }


def approval_node(state: AgentState) -> dict[str, object]:
    check_cancelled()
    # 恢复时会重进本节点，interrupt 前只读取已经保存的状态。
    approval: ApprovalInput = interrupt(
        {
            "approval_id": state["run_id"],
            "prompt": state["prompt"],
            "explanation": state["prompt_explanation"],
        },
        response_schema=ApprovalInput,
    )
    logger.info("审批已提交 run_id=%s decision=%s", state["run_id"], approval.decision)
    if approval.decision == "reject":
        return {"approval_decision": "reject", "status": "REJECTED"}

    update: dict[str, object] = {
        "approval_decision": approval.decision,
        "status": "RUNNING",
        "simulate_image_failure": approval.simulate_image_failure,
    }
    if approval.decision == "edit_approve":
        update["prompt"] = approval.edited_prompt
    return update


def generate_image_node(state: AgentState, *, generator: SvgGenerator) -> dict[str, object]:
    check_cancelled()
    if "generated_image" in state:
        return {}
    if state.get("simulate_image_failure"):
        return {"status": "FAILED", "error": "调试模拟：生图失败"}

    try:
        image = generator.generate(state["run_id"], state["prompt"])
    except (OSError, ParseError):
        logger.exception("SVG 生成失败 run_id=%s", state["run_id"])
        return {"status": "FAILED", "error": "SVG 生成失败"}

    return {"generated_image": image}


def final_response_node(state: AgentState) -> dict[str, object]:
    check_cancelled()
    logger.info("工作流已完成 run_id=%s", state["run_id"])
    return {
        "final_response": f"图片已经生成完成，本次使用的提示词是：{state['generated_image']['prompt']}",
        "status": "COMPLETED",
    }
