import asyncio
import json
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from xml.etree import ElementTree as ET

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.routes import runs
from app.infrastructure.svg_generator import SvgGenerator
from app.main import create_app
from app.workflow import nodes


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path, search_delay=0, image_delay=0)) as client:
        yield client


def parse_events(response):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    assert response.text.endswith("\n\n")

    events = []
    for frame in response.text.removesuffix("\n\n").split("\n\n"):
        if frame.startswith(":"):
            continue
        id_line, event_line, data_line = frame.splitlines()
        assert event_line.startswith("event: ")
        assert data_line.startswith("data: ")
        payload = json.loads(data_line.removeprefix("data: "))
        assert set(payload) == {"event", "run_id", "timestamp", "data", "seq"}
        assert id_line == f"id: {payload['seq']}"
        assert payload["event"] == event_line.removeprefix("event: ")
        assert isinstance(payload["timestamp"], int) and payload["timestamp"] > 0
        assert isinstance(payload["data"], dict)
        events.append(payload)
    assert len({event["run_id"] for event in events}) == 1
    return events


def create_run(client, message="未来城市 / 汉字"):
    events = parse_events(client.post("/api/runs", json={"message": message}))
    assert [event["event"] for event in events] == [
        "run.started", "search.started", "search.completed", "prompt.generated", "approval.required",
    ]
    return events[0]["run_id"], events


def test_create_sse_and_waiting_snapshot(client):
    run_id, events = create_run(client)
    response = client.get(f"/api/runs/{run_id}")
    assert response.status_code == 200
    run = response.json()

    assert run["status"] == "WAITING_APPROVAL"
    assert run["current_step"] == "approval"
    assert run["user_input"] == "未来城市 / 汉字"
    assert run["search_results"] == events[2]["data"]["search_results"]
    assert len(run["search_results"]) == 3
    assert run["prompt"] == events[3]["data"]["prompt"] == events[4]["data"]["prompt"]
    assert run["prompt_explanation"] == events[4]["data"]["explanation"]
    assert run["approval_id"] == events[4]["data"]["approval_id"]
    assert run["generated_image"] is None
    assert run["final_response"] is None
    assert run["error"] is None


def test_conversation_returns_finished_turns_and_current_turn(client):
    conversation = str(uuid4())
    other = str(uuid4())

    def start(message, conversation_id):
        events = parse_events(client.post(
            "/api/runs", json={"message": message, "conversation_id": conversation_id}
        ))
        return events[0]["run_id"]

    first = start("已完成的用户消息", conversation)
    client.post(f"/api/runs/{first}/resume", json={"decision": "approve"}).raise_for_status()
    second = start("已拒绝的用户消息", conversation)
    client.post(f"/api/runs/{second}/resume", json={"decision": "reject"}).raise_for_status()
    outsider = start("另一个会话", other)
    third = start("当前待审批消息", conversation)

    response = client.get(f"/api/conversations/{conversation}/runs")
    response.raise_for_status()
    runs = response.json()
    assert [run["run_id"] for run in runs] == [first, second, third]
    assert [run["status"] for run in runs] == ["COMPLETED", "REJECTED", "WAITING_APPROVAL"]
    assert [run["user_input"] for run in runs] == ["已完成的用户消息", "已拒绝的用户消息", "当前待审批消息"]
    assert runs[0]["generated_image"]["image_url"]
    assert runs[0]["final_response"]
    assert runs[0]["partial_response"] is None
    assert runs[2]["approval_id"]
    assert [run["run_id"] for run in client.get(f"/api/conversations/{other}/runs").json()] == [outsider]
    assert client.get(f"/api/conversations/{uuid4()}/runs").json() == []
    assert client.get("/api/conversations/invalid/runs").status_code == 422


@pytest.mark.parametrize("decision", ["approve", "edit_approve"])
def test_resume_sse_streams_image_and_message(client, tmp_path, decision):
    run_id, events = create_run(client)
    expected_prompt = events[-1]["data"]["prompt"]
    body = {"decision": decision}
    if decision == "edit_approve":
        expected_prompt = '夜间的 <未来城市> & "霓虹"'
        body["edited_prompt"] = expected_prompt

    events = parse_events(client.post(f"/api/runs/{run_id}/resume", json=body))
    names = [event["event"] for event in events]
    assert names[:3] == ["image.started", "image.completed", "message.started"]
    assert names[3:-2] == ["message.delta"] * len(names[3:-2])
    assert len(names[3:-2]) > 1
    assert names[-2:] == ["message.completed", "run.completed"]
    assert all(event["run_id"] == run_id for event in events)
    assert events[-1]["data"] == {"status": "COMPLETED"}
    image = events[1]["data"]
    text = "".join(event["data"]["delta"] for event in events[3:-2])
    assert text == events[-2]["data"]["text"]
    assert expected_prompt in text
    assert image["prompt"] == expected_prompt
    assert image["image_url"] == f"/api/images/{image['image_id']}.svg"

    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "COMPLETED"
    assert run["current_step"] == "final_response"
    assert run["approval_decision"] == decision
    assert run["prompt"] == expected_prompt
    assert run["generated_image"] == image
    assert run["final_response"] == text

    svg_response = client.get(image["image_url"])
    assert svg_response.status_code == 200
    assert svg_response.headers["content-type"] == "image/svg+xml"
    svg = ET.fromstring(svg_response.content)
    assert svg.findtext("{http://www.w3.org/2000/svg}desc") == expected_prompt
    assert len(list(tmp_path.glob("*.svg"))) == 1
    assert client.post(f"/api/runs/{run_id}/resume", json=body).status_code == 409


def test_reject_closes_sse_with_rejected_status(client, tmp_path):
    run_id, _ = create_run(client)
    response = client.post(f"/api/runs/{run_id}/resume", json={"decision": "reject"})
    (event,) = parse_events(response)
    assert event["event"] == "run.completed"
    assert event["data"] == {"status": "REJECTED"}
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "REJECTED"
    assert run["approval_decision"] == "reject"
    assert run["generated_image"] is None
    assert run["final_response"] is None
    assert not list(tmp_path.iterdir())


def test_simulated_image_failure_is_scoped_to_approved_run(client, tmp_path):
    run_id, _ = create_run(client)
    response = client.post(
        f"/api/runs/{run_id}/resume", json={"decision": "approve", "simulate_image_failure": True}
    )
    events = parse_events(response)
    assert [event["event"] for event in events] == ["image.started", "error", "run.failed"]
    assert events[1]["data"]["message"] == "调试模拟：生图失败"
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "FAILED"
    assert not list(tmp_path.glob("*.svg"))

    next_id, _ = create_run(client)
    normal = client.post(f"/api/runs/{next_id}/resume", json={"decision": "approve"})
    assert parse_events(normal)[-1]["data"]["status"] == "COMPLETED"


def test_errors_before_streaming_and_health(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.post("/api/runs", json={"message": "   "}).status_code == 422
    assert client.get("/api/runs/missing").status_code == 404
    assert client.post("/api/runs/missing/resume", json={"decision": "approve"}).status_code == 404
    assert client.get("/api/images/missing.svg").status_code == 404
    assert client.get(f"/api/images/{'0' * 32}.svg").status_code == 404

    run_id, _ = create_run(client)
    for payload in ({"decision": "invalid"}, {"decision": "edit_approve"}):
        assert client.post(f"/api/runs/{run_id}/resume", json=payload).status_code == 422
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "WAITING_APPROVAL"


@pytest.mark.parametrize(
    "body",
    [
        br'{"message":"\ud800"}',
        br'{"message":NaN}',
        br'{"message":"test","\ud800":1}',
    ],
)
def test_invalid_json_values_return_422_without_echoing_input(client, body):
    response = client.post("/api/runs", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    (error,) = response.json()["detail"]
    assert set(error) == {"loc", "msg", "type"}


def test_invalid_unicode_approval_does_not_claim_run(client):
    run_id, _ = create_run(client)
    response = client.post(
        f"/api/runs/{run_id}/resume",
        content=br'{"decision":"edit_approve","edited_prompt":"\ud800"}',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert client.get(f"/api/runs/{run_id}").json()["status"] == "WAITING_APPROVAL"


@pytest.mark.parametrize(
    ("error_type", "code"),
    [(OSError, "SVG_GENERATION_FAILED"), (RuntimeError, "WORKFLOW_FAILED")],
)
def test_failure_is_streamed_and_saved(client, monkeypatch, error_type, code):
    def fail(*args):
        raise error_type("private detail")

    monkeypatch.setattr(SvgGenerator, "_write_svg", fail)
    run_id, _ = create_run(client)
    events = parse_events(client.post(f"/api/runs/{run_id}/resume", json={"decision": "approve"}))

    assert [event["event"] for event in events] == ["image.started", "error", "run.failed"]
    assert events[1]["data"]["code"] == code
    assert "private detail" not in str(events)
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "FAILED"
    assert run["current_step"] == "generate_image"
    assert run["error"] == events[1]["data"]["message"]
    assert client.post(f"/api/runs/{run_id}/resume", json={"decision": "approve"}).status_code == 409


def test_concurrent_resume_claims_approval_once(client, tmp_path, monkeypatch):
    generating = Event()
    release = Event()
    original = SvgGenerator.generate
    calls = []

    def hold_generation(self, run_id, prompt):
        calls.append(run_id)
        generating.set()
        assert release.wait(10)
        return original(self, run_id, prompt)

    monkeypatch.setattr(SvgGenerator, "generate", hold_generation)
    run_id, _ = create_run(client)
    url = f"/api/runs/{run_id}/resume"

    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(client.post, url, json={"decision": "approve"})
        try:
            assert generating.wait(10)
            duplicate = client.post(url, json={"decision": "reject"})
            assert duplicate.status_code == 409
            assert duplicate.json()["detail"]["status"] == "RUNNING"
            in_progress = client.get(f"/api/runs/{run_id}").json()
            assert in_progress["status"] == "RUNNING"
            assert in_progress["current_step"] == "generate_image"
            assert in_progress["approval_decision"] == "approve"
            assert in_progress["generated_image"] is None
        finally:
            release.set()
        events = parse_events(first.result(timeout=10))

    assert events[-1]["data"]["status"] == "COMPLETED"
    assert calls == [run_id]
    assert len(list(tmp_path.glob("*.svg"))) == 1


def test_cors_allows_vite_fetch_post(client):
    response = client.options(
        "/api/runs",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_first_frames_heartbeat_and_disconnect(tmp_path, monkeypatch):
    release_search = Event()

    def hold_search(_):
        assert release_search.wait(10)

    monkeypatch.setattr(nodes, "sleep", hold_search)
    monkeypatch.setattr(runs, "_HEARTBEAT_SECONDS", 0.02)

    async def scenario():
        app = create_app(tmp_path)
        inbound = asyncio.Queue()
        outbound = asyncio.Queue()
        inbound.put_nowait({
            "type": "http.request", "body": b'{"message":"test"}', "more_body": False,
        })
        scope = {
            "type": "http", "asgi": {"version": "3.0", "spec_version": "2.3"},
            "http_version": "1.1", "method": "POST", "scheme": "http", "path": "/api/runs",
            "root_path": "", "query_string": b"", "headers": [(b"content-type", b"application/json")],
        }

        async def send(message):
            outbound.put_nowait(message)

        async with app.router.lifespan_context(app):
            request = asyncio.create_task(app(scope, inbound.get, send))
            try:
                async with asyncio.timeout(5):
                    assert (await outbound.get())["status"] == 200
                    start_frame = (await outbound.get())["body"].decode()
                    data_line = next(line for line in start_frame.splitlines() if line.startswith("data: "))
                    run_id = json.loads(data_line.removeprefix("data: "))["run_id"]
                    frames = set()
                    while not ({"event: search.started", ": heartbeat"} <= frames):
                        chunk = (await outbound.get())["body"].decode()
                        frames.update(chunk.splitlines())
                    inbound.put_nowait({"type": "http.disconnect"})
                    await request
            finally:
                release_search.set()
                if not request.done():
                    request.cancel()
                    await asyncio.gather(request, return_exceptions=True)

            await app.state.run_service.close()
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client:
                run = (await client.get(f"/api/runs/{run_id}")).json()
                assert run["status"] == "WAITING_APPROVAL"

    asyncio.run(scenario())
