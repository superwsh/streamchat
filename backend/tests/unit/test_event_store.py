import asyncio

from app.infrastructure.event_store import RunEventStream
from app.models.event import BusinessEvent


def test_phase_boundary_and_independent_readers():
    async def scenario():
        initial = RunEventStream()
        initial.publish(BusinessEvent.create("run.started", "run"))
        initial.publish(BusinessEvent.create("approval.required", "run"))
        initial.close()

        resumed = initial.next_phase()
        assert resumed.start_after == 2
        first_reader = asyncio.create_task(resumed.next_event(2))
        second_reader = asyncio.create_task(resumed.next_event(2))
        await asyncio.sleep(0)
        resumed.publish(BusinessEvent.create("run.completed", "run"))
        resumed.close()

        first, second = await asyncio.gather(first_reader, second_reader)
        assert first == second
        assert first.seq == 3
        assert first.event == "run.completed"
        assert await resumed.next_event(1) == await initial.next_event(1)
        assert await initial.next_event(2) is None
        assert await resumed.next_event(3) is None

    asyncio.run(asyncio.wait_for(scenario(), timeout=5))
