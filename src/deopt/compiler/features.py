"""From nested JSON results to flat, named, typed fields.

Names are readable and stable, because they appear in the compiled program:
`get_invoice.total`, `count(get_receipts.receipts)`, `sum(get_invoice.lines[].amount)`.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence

from deopt.contracts import Json

CASE_ID = "case_id"


def type_name(value: Json) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int | float):
        return "number"
    if isinstance(value, str):
        return "string"
    return "list" if isinstance(value, Sequence) else "object"


def same(left: Json, right: Json) -> bool:
    """Equality that keeps `1` and `True` apart, as JSON does."""
    return type_name(left) == type_name(right) and left == right


def leaves(name: str, value: Json) -> Iterator[tuple[str, Json]]:
    """Every scalar or list below `value`, without entering lists."""
    if isinstance(value, Mapping):
        for key, child in value.items():
            yield from leaves(f"{name}.{key}", child)
    else:
        yield name, value


def schema(name: str, value: Json) -> dict[str, set[str]]:
    """Types found at each leaf, list items included. A renamed field changes the names."""
    found: dict[str, set[str]] = {}
    for leaf, content in leaves(name, value):
        found.setdefault(leaf, set()).add(type_name(content))
        if type_name(content) == "list":
            for item in content:
                for inner, types in schema(f"{leaf}[]", item).items():
                    found.setdefault(inner, set()).update(types)
    return found


def case_fields(case_id: str, results: Mapping[str, Json]) -> dict[str, Json]:
    """Scalars and lists of every result. A list is kept as rows, lists inside it are appended."""
    fields: dict[str, Json] = {CASE_ID: case_id}
    for tool, result in results.items():
        _collect(tool, result, fields)
    return fields


def _collect(name: str, value: Json, fields: dict[str, Json]) -> None:
    for leaf, content in leaves(name, value):
        if type_name(content) != "list":
            fields[leaf] = content
            continue
        rows = fields.setdefault(leaf, [])
        for item in content:
            row = {k.removeprefix("."): v for k, v in leaves("", item)}
            rows.append({k: v for k, v in row.items() if type_name(v) != "list"})
            for key, inner in row.items():
                if type_name(inner) == "list":
                    _collect(f"{leaf}[].{key}", inner, fields)


def rows_of(path: str, fields: Mapping[str, Json]) -> list[dict[str, Json]] | None:
    """Rows of a list, or None if it was not read. No receipt means no receipt line either."""
    if path in fields:
        return fields[path]
    outer, nested, _ = path.rpartition("[]")
    return [] if nested and rows_of(outer, fields) == [] else None


def feature_value(feature: str, fields: Mapping[str, Json]) -> Json:
    """Value of a field or of a derived feature. None means missing."""
    kind, _, inside = feature.partition("(")
    if kind not in _DERIVED:
        return fields.get(feature)
    return _DERIVED[kind](fields, *inside[:-1].split(", "))


def _count(fields: Mapping[str, Json], path: str) -> Json:
    rows = rows_of(path, fields)
    return None if rows is None else len(rows)


def _sum(fields: Mapping[str, Json], path: str) -> Json:
    values = column(fields, path)
    # A partial sum would look valid, so one unreadable item cancels the whole sum.
    if values is None or any(type_name(v) != "number" for v in values):
        return None
    return round(math.fsum(values), 6)


def column(fields: Mapping[str, Json], path: str) -> list[Json] | None:
    rows, key = _split_column(fields, path)
    return None if rows is None else [row.get(key) for row in rows]


def _split_column(fields: Mapping[str, Json], path: str):
    table, _, key = path.rpartition("[]")
    return rows_of(table, fields), key.removeprefix(".")


def _ratio(fields: Mapping[str, Json], left: str, right: str) -> Json:
    a, b = feature_value(left, fields), feature_value(right, fields)
    if type_name(a) != "number" or type_name(b) != "number" or b == 0:
        return None
    return round(a / b, 9)


def _equal(fields: Mapping[str, Json], left: str, right: str) -> Json:
    a, b = fields.get(left), fields.get(right)
    return None if a is None or b is None else same(a, b)


def _line_ratios(fields: Mapping[str, Json], left: str, right: str, key: str) -> list[float]:
    """left / right for each right row, with the left rows summed per key.

    Compares line by line what totals would average out: received against billed, for instance.
    """
    (above, x), (below, y) = _split_column(fields, left), _split_column(fields, right)
    if above is None or below is None:
        return []
    if any(type_name(v) != "number" for v in [r.get(x) for r in above] + [r.get(y) for r in below]):
        return []
    totals: dict[Json, float] = {}
    for row in above:
        totals[row.get(key)] = totals.get(row.get(key), 0) + row[x]
    return [round(totals.get(row.get(key), 0) / row[y], 9) for row in below if row[y]]


def _lowest(fields: Mapping[str, Json], left: str, right: str, key: str) -> Json:
    return min(_line_ratios(fields, left, right, key), default=None)


def _highest(fields: Mapping[str, Json], left: str, right: str, key: str) -> Json:
    return max(_line_ratios(fields, left, right, key), default=None)


_DERIVED = {
    "count": _count,
    "sum": _sum,
    "ratio": _ratio,
    "equal": _equal,
    "lowest": _lowest,
    "highest": _highest,
}


def text_of(paths: Sequence[str], fields: Mapping[str, Json]) -> str:
    """The texts found at these paths, one per line. Lists use `get_invoice.lines[].label`."""
    parts: list[Json] = []
    for path in paths:
        parts += (column(fields, path) or []) if "[]" in path else [fields.get(path)]
    return "\n".join(part for part in parts if isinstance(part, str) and part)


def label(name: str) -> str:
    return f"label({name})"
