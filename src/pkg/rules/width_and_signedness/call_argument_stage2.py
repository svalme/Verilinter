"""Call argument sites as Stage 2 reads them: read back from the plain data the workers return."""
from __future__ import annotations

from collections.abc import Iterable

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.call_arguments.call_argument_sites import CallArgumentSite


def call_argument_sites_of_payloads(payloads: Iterable[dict]) -> list[CallArgumentSite]:
    return [CallArgumentSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.CALL_ARGUMENT]
