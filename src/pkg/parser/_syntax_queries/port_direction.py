"""The direction keyword of a port or argument, as a `PortDirection`."""
from __future__ import annotations

import pyslang as sl

from ...vocabulary.symbols.port_direction import PortDirection
from ..node_access import kind_of

PORT_DIRECTION_BY_TOKEN_KIND = {
    sl.TokenKind.InputKeyword: PortDirection.INPUT,
    sl.TokenKind.OutputKeyword: PortDirection.OUTPUT,
    sl.TokenKind.InOutKeyword: PortDirection.INOUT,
    sl.TokenKind.RefKeyword: PortDirection.REF,
}


def port_direction_of_token(token: object, default: PortDirection | None = None) -> PortDirection | None:
    """The direction `token` names, or `default` when it is not a direction keyword (an omitted direction is an empty token)."""
    return PORT_DIRECTION_BY_TOKEN_KIND.get(kind_of(token), default)
