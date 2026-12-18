"""Tests for the Sentry SDK configuration.

These are regression tests for DM-55927, in which errors raised while a large
notebook was in the local variables of stack frames produced events too large
for Sentry to accept. Two things now keep those events small: Safir's
`~safir.sentry.initialize_sentry` does not send the values of local variables,
and `timessquare.sentry.SENTRY_MAX_VALUE_LENGTH` bounds every string that is
sent.
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import sys
from collections.abc import Callable, Iterator
from typing import Any

import httpx2
import pytest
import respx
import sentry_sdk
from httpx2 import AsyncClient
from safir.sentry import before_send_handler
from safir.testing.sentry import Captured, capture_sentry
from sentry_sdk.integrations.logging import LoggingIntegration

from timessquare import __version__
from timessquare.config import config
from timessquare.sentry import SENTRY_MAX_VALUE_LENGTH, init_sentry

from .support.github import DATA
from .support.noteburst import NOTEBURST_URL, queued_job_response

SENTRY_INGEST_LIMIT = 1_048_576
"""Largest event Sentry's ingest API accepts, in bytes (1 MiB)."""

MAX_EVENT_SIZE = SENTRY_INGEST_LIMIT // 2
"""Largest acceptable serialized event.

Half of `SENTRY_INGEST_LIMIT`, so the test fails while there is still ample
headroom rather than at the point where real events start being dropped.
"""

MIN_IPYNB_SIZE = 100_000
"""Smallest notebook `_large_ipynb` may return, in bytes.

An event that included the local variables holding the notebook unbounded
would only grow past `MAX_EVENT_SIZE` once the notebook is larger than roughly
47 KB, so a filler that silently shrank below that would leave the test
passing even if local variables were sent again without a bound.
"""


def _large_ipynb() -> str:
    """Return a notebook large enough that unbounded serialization of the
    frame locals holding it would overflow Sentry's event size limit.
    """
    notebook = json.loads((DATA / "demo.ipynb").read_text())
    filler = [
        f"Filler line {i:04d} of a deliberately enormous markdown cell.\n"
        for i in range(2000)
    ]
    notebook["cells"].insert(
        1,
        {
            "cell_type": "markdown",
            "id": "9d4b2f16-0000-4000-8000-000000000000",
            "metadata": {},
            "source": filler,
        },
    )
    ipynb = json.dumps(notebook)
    assert len(ipynb) > MIN_IPYNB_SIZE
    return ipynb


def _capture_sentry_init(
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Any]:
    """Replace ``sentry_sdk.init`` with a recorder of its keyword arguments."""
    captured: dict[str, Any] = {}

    def fake_init(**kwargs: Any) -> None:
        captured.update(kwargs)

    monkeypatch.setattr(sentry_sdk, "init", fake_init)
    return captured


def _entrypoint_sentry_options(
    monkeypatch: pytest.MonkeyPatch, module_name: str
) -> dict[str, Any]:
    """Return the keyword arguments an entrypoint module passes to
    ``sentry_sdk.init`` when it is imported.

    Both entrypoints initialize Sentry as a module-level side effect, and both
    are already imported — with their init calls already spent — before any
    test runs. The module is therefore executed a second time here, in a
    throwaway namespace and with ``sentry_sdk.init`` replaced by a recorder,
    so that neither the real `sys.modules` entry nor the live Sentry client is
    disturbed. Asserting on the live client instead would only ever describe
    whichever entrypoint the test session imported last.
    """
    captured = _capture_sentry_init(monkeypatch)
    origin = importlib.import_module(module_name).__file__
    assert origin is not None
    # The probe's dotted name keeps it inside the real package, so the
    # module's relative imports resolve against the already-imported
    # timessquare modules instead of re-executing them.
    probe_name = f"{module_name}__sentry_probe"
    spec = importlib.util.spec_from_file_location(probe_name, origin)
    assert spec is not None
    assert spec.loader is not None
    probe = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, probe_name, probe)
    spec.loader.exec_module(probe)
    return captured


def _iter_strings(value: Any, path: str = "") -> Iterator[tuple[str, str]]:
    """Yield ``(path, string)`` for every string leaf of a serialized Sentry
    value, where ``path`` is the dotted path of keys and indexes to it.
    """
    match value:
        case str():
            yield path, value
        case dict():
            for key, item in value.items():
                yield from _iter_strings(item, f"{path}.{key}")
        case list() | tuple():
            for index, item in enumerate(value):
                yield from _iter_strings(item, f"{path}.{index}")
        case _:
            pass


def _iter_frames(event: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Yield every stack frame of every exception in an event."""
    for exception in event.get("exception", {}).get("values", []):
        yield from exception.get("stacktrace", {}).get("frames", [])


@pytest.fixture
def sentry_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Set the Sentry environment variables Phalanx gives every process.

    `init_sentry` is a no-op without a DSN, so tests of what it configures
    need a fake one.
    """
    monkeypatch.setenv("SENTRY_DSN", "https://public@sentry.example.com/1")
    monkeypatch.setenv("SENTRY_ENVIRONMENT", "pytest")
    monkeypatch.setenv("SENTRY_TRACES_SAMPLE_RATE", "0.1")


@pytest.fixture
def sentry_events(sentry_env: None) -> Iterator[Captured]:
    """Capture the events sent by a Sentry client that the FastAPI app's
    `init_sentry` call configured.

    `~safir.testing.sentry.capture_sentry` calls `init_sentry` and only adds
    options that keep the client from sending anything or starting background
    threads. Nothing here re-states a limit, so if `init_sentry` stops
    bounding the values it serializes, the captured events stop being bounded
    too. The previous global client is restored afterwards, and the
    breadcrumbs recorded during the test are discarded.
    """
    with capture_sentry(
        init_sentry, exclude_events_endpoints=True
    ) as captured:
        try:
            yield captured
        finally:
            # Breadcrumbs live on the isolation scope, which outlives the
            # client. Left in place, they would be attached to the events of
            # the next test that uses this fixture.
            sentry_sdk.get_isolation_scope().clear_breadcrumbs()


@pytest.mark.asyncio
async def test_noteburst_error_event_size_is_bounded(
    client: AsyncClient,
    httpx2_mock: respx.Router,
    sentry_events: Captured,
) -> None:
    """An uncaught Noteburst error for a large notebook is small enough for
    Sentry to accept.
    """
    post_route = httpx2_mock.post(NOTEBURST_URL)
    post_route.mock(return_value=queued_job_response())
    r = await client.post(
        f"{config.path_prefix}/v1/pages",
        json={"title": "Demo", "ipynb": _large_ipynb()},
    )
    assert r.status_code == 201
    html_status_url = r.json()["html_status_url"]

    # Noteburst is now unreachable, as during a TLS outage. Polling a page
    # instance with no job in flight triggers a fresh execution request, and
    # the connection error propagates uncaught out of the handler.
    post_route.mock(side_effect=httpx2.ConnectError("Connection refused"))
    # A must differ from demo.ipynb's default of 4: with the default
    # parameters, get_html_and_status finds the job already stored for the
    # page at creation and polls it with get_job rather than POSTing a new
    # execution request, which fails on the unmocked GET with a confusing
    # respx AllMockedAssertionError instead of the ConnectError under test.
    with pytest.raises(httpx2.ConnectError):
        await client.get(html_status_url, params={"A": 2})

    assert len(sentry_events.errors) == 1
    event = sentry_events.errors[0]

    # The notebook is held in local variables, which are not sent.
    assert [
        f.get("function") for f in _iter_frames(event) if "vars" in f
    ] == []

    # Everything else is bounded. Contexts are skipped because the
    # before_send handler adds them after the bound is applied.
    oversized = [
        (path, len(string.encode()))
        for path, string in _iter_strings(
            {k: v for k, v in event.items() if k != "contexts"}
        )
        if len(string.encode()) > SENTRY_MAX_VALUE_LENGTH
    ]
    assert oversized == []

    assert len(json.dumps(event).encode()) < MAX_EVENT_SIZE


@pytest.mark.usefixtures("sentry_env")
@pytest.mark.parametrize(
    ("module_name", "tracing_check"),
    [
        pytest.param(
            "timessquare.main",
            lambda options: callable(options["traces_sampler"]),
            id="api",
        ),
        pytest.param(
            "timessquare.worker.main",
            lambda options: (
                "traces_sampler" not in options
                and options["traces_sample_rate"] == 0.1
            ),
            id="worker",
        ),
    ],
)
def test_entrypoint_bounds_serialized_values(
    monkeypatch: pytest.MonkeyPatch,
    module_name: str,
    tracing_check: Callable[[dict[str, Any]], bool],
) -> None:
    """Both processes bound serialized values, and each brings its own
    tracing option.

    The bug this pins is asymmetric by nature: an entrypoint that stopped
    going through `init_sentry` would keep reporting oversized events even
    though the other entrypoint, and every assertion made against the
    captured events, still looked correct. The same goes for Safir's default
    of not sending the values of local variables, which keeps the notebooks
    in them out of events.
    """
    options = _entrypoint_sentry_options(monkeypatch, module_name)

    assert options["max_value_length"] == SENTRY_MAX_VALUE_LENGTH
    assert options["dsn"] == "https://public@sentry.example.com/1"
    assert options["environment"] == "pytest"
    assert options["release"] == __version__
    assert options["before_send"] is before_send_handler
    assert options["data_collection"]["stack_frame_variables"] is False
    assert any(
        isinstance(i, LoggingIntegration) for i in options["integrations"]
    )
    assert tracing_check(options)


@pytest.mark.usefixtures("sentry_env")
def test_init_sentry_excludes_events_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The FastAPI app never traces the SSE events endpoints."""
    captured = _capture_sentry_init(monkeypatch)

    init_sentry(exclude_events_endpoints=True)

    sampler = captured["traces_sampler"]
    events_path = f"{config.path_prefix}/v1/pages/demo/events"
    assert sampler({"asgi_scope": {"path": events_path}}) == 0
    pages_path = f"{config.path_prefix}/v1/pages/demo"
    assert sampler({"asgi_scope": {"path": pages_path}}) == 0.1
    assert sampler({}) == 0.1


def test_init_sentry_without_dsn_is_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without ``SENTRY_DSN``, `init_sentry` leaves Sentry uninitialized."""
    monkeypatch.delenv("SENTRY_DSN", raising=False)
    captured = _capture_sentry_init(monkeypatch)

    init_sentry(exclude_events_endpoints=True)

    assert captured == {}
