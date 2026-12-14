"""Port connection sites as Stage 2 reads them: read back from the plain data the workers return."""
from __future__ import annotations

from collections.abc import Iterable

from ...analysis.assignments.width_sites import WidthSiteFamily
from ...analysis.port_connections.port_connection_sites import PortConnectionSite


def port_connection_sites_of_payloads(payloads: Iterable[dict]) -> list[PortConnectionSite]:
    return [PortConnectionSite.from_payload(payload) for payload in payloads if payload["family"] == WidthSiteFamily.PORT_CONNECTION]
