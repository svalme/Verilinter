"""Plain-data serialization codec for caching `ElaboratedWidths` records."""
from __future__ import annotations

from .elaborated_widths import ElaboratedWidths
from .limit_effects import LimitEffects
from .type_origin import TypeOrigin

PAYLOAD_LAYOUT = 5  # the shape `to_payload` writes; `from_payload` refuses another


def _pair_order(pair: list[int | None]) -> tuple[int, int]:
    return (pair[0] or 0, -1 if pair[1] is None else pair[1])


def to_payload(record: ElaboratedWidths) -> dict:
    """Serialize `record` as plain data for the elaboration cache. Paths are listed once and spans refer to them."""
    files: dict[str, int] = {}
    spans = []
    for (span, is_name), widths in record._widths.items():
        path, start, end = span
        index = files.setdefault(path, len(files))
        signed = sorted(int(flag) for flag in record._signed[(span, is_name)])
        origin = record._origins.get((span, is_name))
        spans.append([index, start, end, int(is_name), sorted(widths), signed, origin.value if origin else ""])
    connections = [
        [parent, instance, port, sorted(([port_width, expr_width] for port_width, expr_width in pairs), key=_pair_order)]
        for (parent, instance, port), pairs in record._connections.items()
    ]
    return {
        "layout": PAYLOAD_LAYOUT,
        "files": list(files),
        "spans": spans,
        "port_width_pairs": connections,
        "file_count": record.file_count,
        "error_count": record.error_count,
        "limited_modules": [list(limited) for limited in sorted(record.limited_modules)],
        "limit_effects": record.limit_effects.to_payload(),
        "arrays": [
            [path, line, col, offset, int(names), sorted(list(sizes) for sizes in all_sizes)]
            for (path, line, col), (offset, names, all_sizes) in sorted(record._arrays.items())
        ],
    }


def from_payload(payload: dict) -> ElaboratedWidths:
    """Rebuild an `ElaboratedWidths` record from `to_payload` data. Raises ValueError for another layout or shape."""
    if payload.get("layout") != PAYLOAD_LAYOUT:
        raise ValueError("elaboration cache payload has another layout")
    record = ElaboratedWidths()
    try:
        files = [str(path) for path in payload["files"]]
        for index, start, end, is_name, widths, signed, origin in payload["spans"]:
            key = ((files[index], int(start), int(end)), bool(is_name))
            record._widths[key] = {int(width) for width in widths}
            record._signed[key] = {bool(flag) for flag in signed}
            if origin:
                record._origins[key] = TypeOrigin(origin)
        for parent, instance, port, pairs in payload["port_width_pairs"]:
            record._connections[(str(parent), str(instance), str(port))] = {
                (int(port_width), None if expr_width is None else int(expr_width)) for port_width, expr_width in pairs
            }
        record.file_count = int(payload["file_count"])
        record.error_count = int(payload["error_count"])
        for name, path, line, column in payload["limited_modules"]:
            record.add_limited_module(str(name), str(path), int(line), int(column))
        record.limit_effects = LimitEffects.from_payload(payload["limit_effects"])
        for path, line, col, offset, names, all_sizes in payload["arrays"]:
            for sizes in all_sizes:
                record.add_array((str(path), int(line), int(col)), int(offset), bool(names), tuple(int(size) for size in sizes))
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise ValueError(f"elaboration cache payload is malformed: {error}") from error
    return record
