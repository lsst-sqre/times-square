"""Sentry integration helpers."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from safir.sentry import SentryConfig, initialize_sentry, should_enable_sentry

from . import __version__

__all__ = ["SENTRY_MAX_VALUE_LENGTH", "init_sentry", "make_traces_sampler"]

SENTRY_MAX_VALUE_LENGTH = 1024
"""Maximum length, in bytes, of a string serialized into a Sentry event.

The Sentry SDK leaves this unbounded, which kept events carrying notebook
source from ever reaching Sentry; the changelog entry for DM-55927 has the
rationale and the trade-off. Local variables of stack frames, where most of
that notebook source was found, are no longer sent at all, since
`safir.sentry.initialize_sentry` turns them off, but notebook source can
still appear elsewhere.

The SDK's serializer clips every string in an event, not only frame locals:
exception messages, structlog messages, tags, and ``extra`` values are all
subject to this bound. Values added after serialization by a
``before_send`` handler are not, which exempts the contexts and tags Safir
builds from a ``SlackException``.
"""

EVENTS_REGEX = re.compile("/pages/.*/events$")


def make_traces_sampler(
    original_rate: float,
) -> Callable[[dict[str, Any]], float]:
    """Don't instrument events SSE endpoint to avoid leaking memory.

    Sample every other trace at the configured rate.

    When an SSE endpoint is instrumented, Sentry accumlates spans for every
    sent event in memory until the initial connection is closed. Without Sentry
    tracing instrumentation, SSE endpoints don't leak memory.
    """

    def traces_sampler(context: dict[str, Any]) -> float:
        # Only spans for requests have an ASGI scope.
        path = context.get("asgi_scope", {}).get("path", "")
        if EVENTS_REGEX.search(path):
            return 0
        return original_rate

    return traces_sampler


def init_sentry(
    *, exclude_events_endpoints: bool = False, **additional_kwargs: Any
) -> None:
    """Initialize the Sentry SDK for a Times Square process.

    Both the FastAPI app and the arq worker call this so that the options
    they must configure identically, such as `SENTRY_MAX_VALUE_LENGTH`, are
    set in one place and cannot drift apart. Everything else comes from
    Safir's `~safir.sentry.initialize_sentry`, including reading the DSN,
    environment, and trace sample rate from the ``SENTRY_*`` environment
    variables, not sending the values of local variables, and doing nothing
    when ``SENTRY_DSN`` is not set.

    Parameters
    ----------
    exclude_events_endpoints
        Whether to never trace the SSE events endpoints. The FastAPI app sets
        this; see `make_traces_sampler`. The worker serves no SSE endpoints,
        so it uses the configured trace sample rate directly.
    **additional_kwargs
        Additional arguments to pass to ``sentry_sdk.init``. Tests need this
        to use `~safir.testing.sentry.capture_sentry`.
    """
    if not should_enable_sentry():
        return
    kwargs: dict[str, Any] = {"max_value_length": SENTRY_MAX_VALUE_LENGTH}
    if exclude_events_endpoints:
        rate = SentryConfig().traces_sample_rate
        kwargs["traces_sampler"] = make_traces_sampler(rate)
    initialize_sentry(release=__version__, **kwargs, **additional_kwargs)
