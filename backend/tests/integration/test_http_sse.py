import json
import socket
from itertools import count
from threading import Event, Thread
from time import monotonic, sleep

import httpx
import pytest
import uvicorn

from app.api.routes import runs
from app.infrastructure import svg_generator
from app.main import create_app
from app.workflow import nodes


@pytest.fixture
def live_client(tmp_path):
    app = create_app(tmp_path, search_delay=0, image_delay=0)
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", ws="none"))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        host, port = listener.getsockname()
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 8
            while not server.started and thread.is_alive() and monotonic() < deadline:
                sleep(0.01)
            assert server.started, "Uvicorn did not start"
            with httpx.Client(base_url=f"http://{host}:{port}", timeout=8, trust_env=False) as client:
                yield client
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive(), "Uvicorn did not stop"


def frames(response):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["x-accel-buffering"] == "no"
    lines = []
    for line in response.iter_lines():
        if line:
            lines.append(line)
        elif lines:
            if lines == [": heartbeat"]:
                yield lines[0]
            else:
                event_id, event, data = lines
                payload = json.loads(data.removeprefix("data: "))
                assert event == f"event: {payload['event']}"
                assert set(payload) == {"event", "run_id", "timestamp", "data", "seq"}
                assert event_id == f"id: {payload['seq']}"
                yield payload
            lines.clear()
    assert not lines, "SSE connection closed with an incomplete frame"


def create_run(client, message):
    with client.stream("POST", "/api/runs", json={"message": message}) as response:
        events = [frame for frame in frames(response) if isinstance(frame, dict)]
    assert [event["event"] for event in events] == [
        "run.started", "search.started", "search.completed", "prompt.generated", "approval.required"
    ]
    run_id = events[0]["run_id"]
    assert all(event["run_id"] == run_id for event in events)
    return run_id, events[-1]["data"]


@pytest.mark.parametrize("decision", ["approve", "edit_approve", "reject", "svg_failure"])
def test_sse_event_order_over_real_http(live_client, monkeypatch, decision):
    if decision == "svg_failure":
        def fail_write(*_):
            raise OSError("private output path")

        monkeypatch.setattr(svg_generator.SvgGenerator, "_write_svg", fail_write)

    run_id, approval = create_run(live_client, "未来城市 🏙️")
    url = f"/api/runs/{run_id}"
    waiting = live_client.get(url).json()
    assert waiting["status"] == "WAITING_APPROVAL"
    assert waiting["approval_id"] == approval["approval_id"]
    expected_prompt = approval["prompt"]
    body = {"decision": "approve" if decision == "svg_failure" else decision}
    if decision == "edit_approve":
        expected_prompt = "雨 <霓虹> & 倒影\r\n🏙️"
        body["edited_prompt"] = expected_prompt

    events = []
    delta_times = []
    with live_client.stream("POST", f"{url}/resume", json=body) as response:
        for frame in frames(response):
            if not isinstance(frame, dict):
                continue
            events.append(frame)
            if frame["event"] == "message.delta":
                delta_times.append(monotonic())
                if len(delta_times) == 1:
                    streaming_run = live_client.get(url).json()
                    assert streaming_run["status"] == "RUNNING"
                    assert streaming_run["final_response"] is None
                    assert streaming_run["partial_response"].startswith(frame["data"]["delta"])

    names = [event["event"] for event in events]
    assert all(event["run_id"] == run_id for event in events)
    run = live_client.get(url).json()
    assert events[-1]["data"]["status"] == run["status"]
    if decision == "reject":
        assert names == ["run.completed"]
        assert run["status"] == "REJECTED"
        assert run["generated_image"] is None
    elif decision == "svg_failure":
        assert names == ["image.started", "error", "run.failed"]
        assert run["status"] == "FAILED"
        assert events[1]["data"]["code"] == "SVG_GENERATION_FAILED"
        assert "private output path" not in str(events)
    else:
        assert names[:3] == ["image.started", "image.completed", "message.started"]
        assert len(names[3:-2]) > 1
        assert delta_times[-1] - delta_times[0] >= 0.1
        assert set(names[3:-2]) == {"message.delta"}
        assert names[-2:] == ["message.completed", "run.completed"]
        assert run["status"] == "COMPLETED"
        assert run["generated_image"] == events[1]["data"]
        assert run["generated_image"]["prompt"] == expected_prompt
        assert run["final_response"] == events[-2]["data"]["text"]
        assert run["final_response"] == "".join(event["data"]["delta"] for event in events[3:-2])
    assert live_client.post(f"{url}/resume", json=body).status_code == 409


def test_disconnect_during_resume_and_parallel_image_over_real_http(live_client, tmp_path, monkeypatch):
    delay_calls = count()
    first_rendering = Event()
    release_first = Event()

    def hold_first_image(_delay):
        if next(delay_calls) == 0:
            first_rendering.set()
            assert release_first.wait(10)

    monkeypatch.setattr(svg_generator, "sleep", hold_first_image)
    monkeypatch.setattr(runs, "_HEARTBEAT_SECONDS", 0.2)
    first, _ = create_run(live_client, "第一张图")
    second, _ = create_run(live_client, "第二张图")
    resume = {"decision": "approve"}

    try:
        with live_client.stream("POST", f"/api/runs/{first}/resume", json=resume) as response:
            stream = frames(response)
            first_event = next(frame for frame in stream if isinstance(frame, dict))
            assert first_event["event"] == "image.started"
            assert first_rendering.wait(5)
            assert next(stream) == ": heartbeat"
            assert live_client.get("/health").json() == {"status": "ok"}
            duplicate = live_client.post(f"/api/runs/{first}/resume", json={"decision": "reject"})
            assert duplicate.status_code == 409
            assert duplicate.json()["detail"]["status"] == "RUNNING"

        with live_client.stream("POST", f"/api/runs/{second}/resume", json=resume) as response:
            second_events = [frame for frame in frames(response) if isinstance(frame, dict)]
        assert second_events[-1]["data"]["status"] == "COMPLETED"
        first_snapshot = live_client.get(f"/api/runs/{first}").json()
        assert first_snapshot["status"] == "RUNNING"
        assert first_snapshot["current_step"] == "generate_image"
        assert first_snapshot["generated_image"] is None
    finally:
        release_first.set()

    deadline = monotonic() + 8
    while monotonic() < deadline:
        first_snapshot = live_client.get(f"/api/runs/{first}").json()
        if first_snapshot["status"] != "RUNNING":
            break
        sleep(0.02)
    assert first_snapshot["status"] == "COMPLETED"
    assert live_client.get(first_snapshot["generated_image"]["image_url"]).status_code == 200
    assert next(delay_calls) == 2
    assert len(list(tmp_path.glob("*.svg"))) == 2
    with live_client.stream("GET", f"/api/runs/{first}/events?after={first_event['seq']}") as response:
        replay = list(frames(response))
    assert replay[0]["event"] == "image.completed"
    assert replay[-1]["event"] == "run.completed"
    assert [event["seq"] for event in replay] == list(range(first_event["seq"] + 1, replay[-1]["seq"] + 1))


def test_reconnect_replays_then_follows_live_events(live_client, monkeypatch):
    release = Event()

    def hold_search(_):
        assert release.wait(8)

    monkeypatch.setattr(nodes, "sleep", hold_search)
    try:
        with live_client.stream("POST", "/api/runs", json={"message": "replay test"}) as response:
            started = next(frames(response))
        assert started["seq"] == 1
        run_id = started["run_id"]
        path = f"/api/runs/{run_id}"

        with live_client.stream("GET", f"{path}/events", headers={"Last-Event-ID": "1"}) as response:
            replay = frames(response)
            search = next(replay)
            assert (search["seq"], search["event"]) == (2, "search.started")
            assert live_client.get(path).json()["status"] == "RUNNING"
            release.set()
            tail = list(replay)

        assert [event["event"] for event in tail] == [
            "search.completed", "prompt.generated", "approval.required",
        ]
        assert [event["seq"] for event in tail] == [3, 4, 5]
        before = live_client.get(path).json()
        assert before["status"] == "WAITING_APPROVAL"
        assert live_client.get(f"{path}/events?after=5").text == ""
        resumed = live_client.post(f"{path}/resume", json={"decision": "reject"})
        (rejected,) = list(frames(resumed))
        assert (rejected["seq"], rejected["data"]["status"]) == (6, "REJECTED")
        replayed = live_client.get(f"{path}/events?after=4")
        assert list(frames(replayed)) == [tail[-1], rejected]
        assert live_client.get(f"{path}/events?after=7").status_code == 409
        assert live_client.get(f"{path}/events?after=-1").status_code == 422
        assert live_client.get("/api/runs/missing/events").status_code == 404
    finally:
        release.set()


@pytest.mark.parametrize("stage", ["search", "generate_image"])
def test_cancel_interrupts_active_delay_and_next_run_starts_fresh(live_client, tmp_path, monkeypatch, stage):
    if stage == "search":
        original_delay = nodes.sleep
        delays = iter((4, 0))
        monkeypatch.setattr(nodes, "sleep", lambda _: original_delay(next(delays)))
        path = "/api/runs"
        body = {"message": "old prompt"}
        boundary = "search.started"
    else:
        original_delay = svg_generator.sleep
        monkeypatch.setattr(svg_generator, "sleep", lambda _: original_delay(4))
        run_id, _ = create_run(live_client, "old prompt")
        path = f"/api/runs/{run_id}/resume"
        body = {"decision": "approve"}
        boundary = "image.started"

    with live_client.stream("POST", path, json=body) as response:
        events = frames(response)
        event = next(event for event in events if isinstance(event, dict) and event["event"] == boundary)
        run_id = event["run_id"]
        run_path = f"/api/runs/{run_id}"
        start = monotonic()
        cancelled = live_client.post(f"{run_path}/cancel")
        assert monotonic() - start < 3
        assert cancelled.status_code == 200
        assert cancelled.json()["status"] == "CANCELLED"
        tail = list(events)
        assert [event["event"] for event in tail] == ["run.cancelled"]
        assert tail[0]["seq"] == event["seq"] + 1

    assert live_client.post(f"{run_path}/resume", json={"decision": "approve"}).status_code == 409
    assert live_client.post(f"{run_path}/cancel").json()["status"] == "CANCELLED"
    assert not list(tmp_path.glob("*.svg"))
    replacement, approval = create_run(live_client, "replacement prompt")
    assert replacement != run_id
    assert "replacement prompt" in approval["prompt"]
    assert "old prompt" not in approval["prompt"]


def test_cancel_waiting_approval_is_replayable(live_client):
    run_id, _ = create_run(live_client, "pause then cancel")
    run_path = f"/api/runs/{run_id}"
    assert live_client.post(f"{run_path}/cancel").json()["status"] == "CANCELLED"
    assert live_client.post(f"{run_path}/resume", json={"decision": "approve"}).status_code == 409
    (event,) = list(frames(live_client.get(f"{run_path}/events?after=5")))
    assert event["event"] == "run.cancelled"
    assert event["seq"] == 6
