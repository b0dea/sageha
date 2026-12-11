"""Tests for machine events: the event entity and the phone notifications."""

import asyncio
from datetime import timedelta
from typing import Any
from unittest.mock import MagicMock

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)
from sagecoffee.errors import parse_errors
from sagecoffee.models import DeviceState

from custom_components.sagecoffee.const import (
    CONF_BRAND,
    CONF_NOTIFY_EVENTS,
    CONF_NOTIFY_TARGETS,
    CONF_REFRESH_TOKEN,
    DOMAIN,
    MACHINE_TYPE_SAGE,
)
from custom_components.sagecoffee.machine_events import (
    MachineEvent,
    MachineEventTracker,
)
from custom_components.sagecoffee.notifications import _message

from .conftest import MOCK_AUTH0_SUB, MOCK_REFRESH_TOKEN, MOCK_SERIAL

WATER_TANK_EMPTY = {"code": 29120}
OTHER_FAULT = {"code": 12345}


def stored(state: str | None, errors: Any = ()) -> dict[str, Any]:
    """The coordinator's view of a report: errors parsed by the library."""
    raw = list(errors) if isinstance(errors, (list, tuple)) else errors
    return {"reported_state": state, "errors": parse_errors(raw)}


def events(*reports: dict[str, Any]) -> list[tuple[str, str | None]]:
    """The events of the last report, after the tracker has seen the earlier ones."""
    tracker = MachineEventTracker()
    result: list[tuple[str, str | None]] = []
    for report in reports:
        result = [(event.type, event.fault) for event in tracker.update("X", report)]
    return result


@pytest.mark.parametrize(
    ("reports", "expected"),
    [
        ((stored("warming"), stored("ready")), [("ready", None)]),
        ((stored("asleep"), stored("warming")), [("turned_on", None)]),
        # A warm machine can skip the warming report.
        ((stored("asleep"), stored("ready")), [("turned_on", None), ("ready", None)]),
        ((stored("ready"), stored("asleep")), [("turned_off", None)]),
        ((stored("warming"), stored("asleep")), [("turned_off", None)]),
        ((stored("ready"), stored("ready")), []),
        # Coming back from a dropped connection is not the machine finishing a warm-up.
        ((stored("ready"), stored("offline"), stored("ready")), []),
        # But one that finished warming up while off the cloud did become ready.
        ((stored("warming"), stored("offline"), stored("ready")), [("ready", None)]),
        ((stored("ready"), stored("offline"), stored("asleep")), [("turned_off", None)]),
        ((stored("ready"), stored("ready", [WATER_TANK_EMPTY])), [("water_low", None)]),
        ((stored("ready"), stored("ready", [OTHER_FAULT])), [("fault", "12345")]),
        (
            (stored("ready", [OTHER_FAULT]), stored("ready", [OTHER_FAULT])),
            [],
        ),
        # A report whose errors can't be read says nothing about faults: the fault
        # it interrupts is neither cleared nor announced again.
        (
            (
                stored("ready", [OTHER_FAULT]),
                stored("ready", None),
                stored("ready", [OTHER_FAULT]),
            ),
            [],
        ),
        (
            (stored("ready", [OTHER_FAULT]), stored("ready"), stored("ready", [OTHER_FAULT])),
            [("fault", "12345")],
        ),
    ],
)
def test_events_between_reports(
    reports: tuple[dict[str, Any], ...], expected: list[tuple[str, str | None]]
) -> None:
    assert events(*reports) == expected


def test_first_report_announces_nothing() -> None:
    """Home Assistant starting up next to a ready machine with a fault is not news."""
    assert events(stored("ready", [WATER_TANK_EMPTY, OTHER_FAULT])) == []


def report(state: str, errors: list[dict[str, Any]] | None = None) -> DeviceState:
    """A state report as the library delivers it."""
    return DeviceState(
        raw_data={"reported": {"state": state, "errors": errors or []}},
        serial_number=MOCK_SERIAL,
        version=1,
    )


async def setup_with_stream(
    hass: HomeAssistant, mock_client: MagicMock, entry: MockConfigEntry
) -> asyncio.Queue[DeviceState]:
    """Set up the entry with a sleeping machine and a state stream fed from a queue."""
    queue: asyncio.Queue[DeviceState] = asyncio.Queue()

    async def tail_state(**kwargs: Any):
        while True:
            yield await queue.get()

    mock_client.tail_state = tail_state
    mock_client.get_last_state.return_value = report("asleep")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return queue


async def push(
    hass: HomeAssistant, queue: asyncio.Queue[DeviceState], state: DeviceState
) -> None:
    await queue.put(state)
    await hass.async_block_till_done()


async def test_event_entity_fires_for_each_event(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    queue = await setup_with_stream(hass, mock_client, config_entry)
    entity_id = er.async_get(hass).async_get_entity_id(
        "event", DOMAIN, f"{MOCK_SERIAL}_event"
    )
    assert entity_id is not None
    assert hass.states.get(entity_id).attributes.get("event_type") is None

    await push(hass, queue, report("warming"))
    assert hass.states.get(entity_id).attributes["event_type"] == "turned_on"

    await push(hass, queue, report("ready"))
    assert hass.states.get(entity_id).attributes["event_type"] == "ready"

    await push(hass, queue, report("ready", [OTHER_FAULT]))
    state = hass.states.get(entity_id)
    assert state.attributes["event_type"] == "fault"
    assert state.attributes["fault"] == "12345"


async def test_chosen_events_are_sent_to_the_chosen_notifiers(
    hass: HomeAssistant, mock_client: MagicMock
) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_phone")
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=MOCK_AUTH0_SUB,
        data={CONF_REFRESH_TOKEN: MOCK_REFRESH_TOKEN, CONF_BRAND: MACHINE_TYPE_SAGE},
        options={
            CONF_NOTIFY_TARGETS: ["mobile_app_phone"],
            CONF_NOTIFY_EVENTS: ["ready", "water_low"],
        },
    )
    entry.add_to_hass(hass)
    queue = await setup_with_stream(hass, mock_client, entry)

    # Switching on is not among the chosen events.
    await push(hass, queue, report("warming"))
    assert calls == []

    await push(hass, queue, report("ready"))
    assert len(calls) == 1
    assert calls[0].data["title"] == "Kitchen"
    assert calls[0].data["message"] == "Ready to brew."

    await push(hass, queue, report("ready", [WATER_TANK_EMPTY]))
    assert len(calls) == 2
    assert calls[1].data["message"] == "The water tank needs refilling."
    # Each kind of event replaces its own earlier notification, not the others.
    assert calls[0].data["data"]["tag"] != calls[1].data["data"]["tag"]


async def test_a_fault_notification_names_the_fault_in_words(
    hass: HomeAssistant, mock_client: MagicMock
) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_phone")
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=MOCK_AUTH0_SUB,
        data={CONF_REFRESH_TOKEN: MOCK_REFRESH_TOKEN, CONF_BRAND: MACHINE_TYPE_SAGE},
        options={CONF_NOTIFY_TARGETS: ["mobile_app_phone"], CONF_NOTIFY_EVENTS: ["fault"]},
    )
    entry.add_to_hass(hass)
    queue = await setup_with_stream(hass, mock_client, entry)

    await push(hass, queue, report("asleep", [{"code": 16101}, OTHER_FAULT]))

    assert [call.data["message"] for call in calls] == [
        "The machine reports a fault: code 12345.",
        "The machine reports a fault: Grinder motor overheat.",
    ]


async def test_nothing_is_sent_without_notifiers(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_phone")
    queue = await setup_with_stream(hass, mock_client, config_entry)

    await push(hass, queue, report("ready"))

    assert calls == []


async def test_repair_issue_while_the_machine_refuses_remote_power_on(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    queue = await setup_with_stream(hass, mock_client, config_entry)
    issue_id = f"remote_power_off_{MOCK_SERIAL}"
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, issue_id) is None

    refusing = report("asleep")
    refusing.raw_data["reported"]["pairing"] = {"remote_wake": False}
    await push(hass, queue, refusing)
    assert issues.async_get_issue(DOMAIN, issue_id) is not None

    allowing = report("asleep")
    allowing.raw_data["reported"]["pairing"] = {"remote_wake": True}
    await push(hass, queue, allowing)
    assert issues.async_get_issue(DOMAIN, issue_id) is None


async def test_repair_issue_while_the_machine_keeps_another_clock(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    """Zones that only share a name with ours are fine; ones an hour off are not."""
    await hass.config.async_set_time_zone("Europe/London")
    queue = await setup_with_stream(hass, mock_client, config_entry)
    issue_id = f"clock_differs_{MOCK_SERIAL}"
    issues = ir.async_get(hass)

    def in_zone(zone: str) -> DeviceState:
        state = report("asleep")
        state.raw_data["reported"]["cfg"] = {"default": {"timezone": zone}}
        return state

    await push(hass, queue, in_zone("Europe/Berlin"))
    assert issues.async_get_issue(DOMAIN, issue_id) is not None

    # Lisbon shows London's time all year.
    await push(hass, queue, in_zone("Europe/Lisbon"))
    assert issues.async_get_issue(DOMAIN, issue_id) is None


async def test_a_failing_notifier_does_not_silence_the_others(
    hass: HomeAssistant, mock_client: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_phone")

    async def broken(call: Any) -> None:
        raise ValueError("no such chat")

    hass.services.async_register("notify", "broken", broken)
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=MOCK_AUTH0_SUB,
        data={CONF_REFRESH_TOKEN: MOCK_REFRESH_TOKEN, CONF_BRAND: MACHINE_TYPE_SAGE},
        options={
            CONF_NOTIFY_TARGETS: ["broken", "mobile_app_phone"],
            CONF_NOTIFY_EVENTS: ["turned_on"],
        },
    )
    entry.add_to_hass(hass)
    queue = await setup_with_stream(hass, mock_client, entry)

    await push(hass, queue, report("warming"))

    assert len(calls) == 1
    assert "notify.broken" in caplog.text
    # The tag travels through push services; the serial number must not be in it.
    assert MOCK_SERIAL not in calls[0].data["data"]["tag"]


async def test_repair_issues_go_when_the_integration_is_unloaded(
    hass: HomeAssistant, mock_client: MagicMock, config_entry: MockConfigEntry
) -> None:
    queue = await setup_with_stream(hass, mock_client, config_entry)
    refusing = report("asleep")
    refusing.raw_data["reported"]["pairing"] = {"remote_wake": False}
    await push(hass, queue, refusing)
    issues = ir.async_get(hass)
    assert issues.async_get_issue(DOMAIN, f"remote_power_off_{MOCK_SERIAL}") is not None

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert issues.async_get_issue(DOMAIN, f"remote_power_off_{MOCK_SERIAL}") is None


def ready_after(freezer: FrozenDateTimeFactory, *steps: tuple[dict[str, Any], int]) -> float | None:
    """Feed reports, each after a wait in seconds, and return the ready event's warm-up time."""
    tracker = MachineEventTracker()
    found: list[float | None] = []
    for state, wait in steps:
        freezer.tick(timedelta(seconds=wait))
        found += [e.warm_up_seconds for e in tracker.update("X", state) if e.type == "ready"]
    assert len(found) == 1
    return found[0]


def test_ready_says_how_long_the_warm_up_took(freezer: FrozenDateTimeFactory) -> None:
    assert ready_after(
        freezer, (stored("asleep"), 0), (stored("warming"), 5), (stored("ready"), 270)
    ) == 270


@pytest.mark.parametrize(
    "steps",
    [
        # Watching began in the middle of the warm-up: its start is unknown.
        ((stored("warming"), 0), (stored("ready"), 60)),
        # Off the cloud in the middle: when it became ready is unknown.
        ((stored("asleep"), 0), (stored("warming"), 5), (stored("offline"), 30), (stored("ready"), 90)),
        # A hot machine can skip warming altogether.
        ((stored("asleep"), 0), (stored("ready"), 5)),
    ],
)
def test_ready_has_no_warm_up_time_when_it_was_not_measured(
    freezer: FrozenDateTimeFactory, steps: tuple[tuple[dict[str, Any], int], ...]
) -> None:
    assert ready_after(freezer, *steps) is None


async def test_the_ready_notification_includes_the_warm_up_time(
    hass: HomeAssistant, mock_client: MagicMock, freezer: FrozenDateTimeFactory
) -> None:
    calls = async_mock_service(hass, "notify", "mobile_app_phone")
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=2,
        unique_id=MOCK_AUTH0_SUB,
        data={CONF_REFRESH_TOKEN: MOCK_REFRESH_TOKEN, CONF_BRAND: MACHINE_TYPE_SAGE},
        options={CONF_NOTIFY_TARGETS: ["mobile_app_phone"], CONF_NOTIFY_EVENTS: ["ready"]},
    )
    entry.add_to_hass(hass)
    queue = await setup_with_stream(hass, mock_client, entry)

    await push(hass, queue, report("warming"))
    freezer.tick(timedelta(minutes=4, seconds=30))
    await push(hass, queue, report("ready"))

    assert [call.data["message"] for call in calls] == ["Ready to brew. Heated up in 4 min 30 s."]
    entity_id = er.async_get(hass).async_get_entity_id("event", DOMAIN, f"{MOCK_SERIAL}_event")
    assert hass.states.get(entity_id).attributes["warm_up_seconds"] == 270


@pytest.mark.parametrize(
    ("seconds", "text"),
    [(45, "45 s"), (60, "1 min"), (270, "4 min 30 s"), (269.6, "4 min 30 s")],
)
def test_warm_up_time_is_written_in_minutes_and_seconds(seconds: float, text: str) -> None:
    assert _message(MachineEvent("ready", warm_up_seconds=seconds)) == (
        f"Ready to brew. Heated up in {text}."
    )
