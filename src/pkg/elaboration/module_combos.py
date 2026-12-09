"""The widths of the expressions of each module, one entry per distinct width-relevant parameter combination.

Stage 3e records, for every module definition, the combinations of width-affecting parameter values its instances take,
the width, sign and compile-time constant that each expression has under each combination (nested under the path of the
generate scope the expression is in), and which instances use which combination. A module whose widths depend on no
parameter has one combination however many instances it has. The record holds plain data only: reading it back needs
no compilation. `combos_digest` covers the combinations and never the instances, so adding or renaming an instance that
reuses a known combination does not change it."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json

from ..source_keys.keys import ModuleKey, SourceKey

ExpressionEntry = tuple[int, bool, int | None]  # width, signedness, the compile-time constant when it has one
ExpressionKey = tuple[SourceKey, bool]  # the key of the text, and whether the expression is a bare name: a name inside a member access or select has the range of the whole access


@dataclass
class Combination:
    """One distinct assignment of the width-affecting parameters of a module, and the expressions under it."""

    params: tuple[tuple[str, str], ...]
    scopes: dict[str, dict[ExpressionKey, ExpressionEntry | None]] = field(default_factory=dict)

    def add(self, scope: str, key: ExpressionKey, entry: ExpressionEntry | None) -> None:
        """Record what the expression at `key` is. Two answers for one key in one scope of one combination (a generate
        loop's control expression meets each value of its variable, text that means two things, a function body reached
        with two types) agree on the width and sign or they do not. If they agree, only the constant is dropped when it
        differs. If they do not, `None` is left: nothing is known."""
        entries = self.scopes.setdefault(scope, {})
        if key not in entries:
            entries[key] = entry
            return
        known = entries[key]
        if known is None or entry is None or known[:2] != entry[:2]:
            entries[key] = None
        elif known[2] != entry[2]:
            entries[key] = (known[0], known[1], None)


@dataclass
class ModuleCombinations:
    """The combinations of one module definition and the instances that use each."""

    combinations: list[Combination] = field(default_factory=list)
    instances: dict[str, int] = field(default_factory=dict)  # instance path -> index of its combination


class ModuleCombosRecord:
    """The combinations of every module definition of a compiled file set, by the key of the module."""

    def __init__(self) -> None:
        self.modules: dict[ModuleKey, ModuleCombinations] = {}

    def module(self, key: ModuleKey) -> ModuleCombinations:
        return self.modules.setdefault(key, ModuleCombinations())

    def to_payload(self) -> list[dict]:
        """Plain data in an order that does not depend on the walk."""
        return [_module_payload(key, found) for key, found in sorted(self.modules.items(), key=lambda item: _module_order(item[0]))]

    @classmethod
    def from_payload(cls, payload: list[dict]) -> "ModuleCombosRecord":
        record = cls()
        for item in payload:
            record.modules[_module_key_from_payload(item["module"])] = _module_from_payload(item)
        return record


def combos_digest(found: ModuleCombinations) -> str:
    """A digest of the combinations of one module, in an order that does not depend on the walk and without the instances."""
    payload = _combinations_payload(found.combinations)
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _key_order(key: SourceKey) -> tuple:
    return (key.path, key.start, key.end, key.call_site or ("", 0))


def _module_order(key: ModuleKey) -> tuple:
    return (*_key_order(key.key), key.name)


def _key_payload(key: SourceKey) -> list:
    return [key.path, key.start, key.end, None if key.call_site is None else list(key.call_site)]


def _key_from_payload(payload: list) -> SourceKey:
    path, start, end, call_site = payload
    return SourceKey(str(path), int(start), int(end), None if call_site is None else (str(call_site[0]), int(call_site[1])))


def _module_key_payload(key: ModuleKey) -> dict:
    return {"name": key.name, "key": _key_payload(key.key)}


def _module_key_from_payload(payload: dict) -> ModuleKey:
    return ModuleKey(str(payload["name"]), _key_from_payload(payload["key"]))


def _scope_payload(entries: dict[ExpressionKey, ExpressionEntry | None]) -> list:
    ordered = sorted(entries.items(), key=lambda item: (_key_order(item[0][0]), item[0][1]))
    return [[_key_payload(key), is_name, *([] if entry is None else entry)] for (key, is_name), entry in ordered]


def _combinations_payload(combinations: list[Combination]) -> list[dict]:
    ordered = sorted(combinations, key=lambda combination: combination.params)
    return [
        {
            "params": [list(pair) for pair in combination.params],
            "scopes": {scope: _scope_payload(entries) for scope, entries in sorted(combination.scopes.items())},
        }
        for combination in ordered
    ]


def _module_payload(key: ModuleKey, found: ModuleCombinations) -> dict:
    """Instances point at the combination by its parameters, so the indexes need not be stable between walks."""
    by_index = {index: combination.params for index, combination in enumerate(found.combinations)}
    return {
        "module": _module_key_payload(key),
        "combos": _combinations_payload(found.combinations),
        "instances": {path: [list(pair) for pair in by_index[index]] for path, index in sorted(found.instances.items())},
    }


def _module_from_payload(item: dict) -> ModuleCombinations:
    found = ModuleCombinations()
    index_of: dict[tuple, int] = {}
    for combo in item["combos"]:
        params = tuple((str(name), str(value)) for name, value in combo["params"])
        combination = Combination(params)
        for scope, entries in combo["scopes"].items():
            for key, is_name, *entry in entries:
                found_entry = (int(entry[0]), bool(entry[1]), entry[2]) if entry else None
                combination.scopes.setdefault(scope, {})[(_key_from_payload(key), bool(is_name))] = found_entry
        index_of[params] = len(found.combinations)
        found.combinations.append(combination)
    for path, params in item["instances"].items():
        found.instances[path] = index_of[tuple((str(name), str(value)) for name, value in params)]
    return found
