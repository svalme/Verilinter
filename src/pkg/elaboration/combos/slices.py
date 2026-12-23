"""The stored form of the per-module combinations: one slice for each file that declares modules.

A slice holds the modules declared in one file: their combinations (the widths of their expressions) and their
instances. Source paths are written once in a table of the slice and named by their index, because every key of every
expression holds one. `slice_hash` covers the combinations and never the instances, so adding or renaming an instance
that reuses a known combination does not change it, and a file that declares no module has no slice.

`wanted` names, for each module, the expressions a reader will look up (the leaves of the width sites Stage 1 recorded).
Only those are stored, so a slice does not grow with the number of expressions the compiler saw."""
from __future__ import annotations

import hashlib
import json

from ...source_keys.generate_arm import GenerateArm
from ...source_keys.keys import ModuleKey, SourceKey
from ...vocabulary.expressions.constant_unknown_reason import ConstantUnknownReason
from ...vocabulary.symbols.port_direction import PortDirection
from .model import ArgumentBinding, Combination, ExpressionEntry, ExpressionKey, ModuleCombinations, ModuleCombosRecord, PortBinding

Wanted = dict[ModuleKey, set[ExpressionKey]]


def declaring_file(module: ModuleKey) -> str:
    """The file a module is declared in as its author sees it: the file of the macro use for a module a macro wrote."""
    return module.key.call_site[0] if module.key.call_site is not None else module.key.path


def modules_by_file(record: ModuleCombosRecord) -> dict[str, dict[ModuleKey, ModuleCombinations]]:
    """The modules of `record` grouped by the file that declares them, in a fixed order."""
    grouped: dict[str, dict[ModuleKey, ModuleCombinations]] = {}
    for key in sorted(record.modules, key=_module_order):
        grouped.setdefault(declaring_file(key), {})[key] = record.modules[key]
    return grouped


def encode_slice(modules: dict[ModuleKey, ModuleCombinations], wanted: Wanted | None = None) -> tuple[dict, str]:
    """The stored form of one file's modules and its `slice_hash`. With `wanted` only the expressions it names are kept."""
    paths: dict[str, int] = {}
    encoded_modules = []
    for key in sorted(modules, key=_module_order):
        found = modules[key]
        keep = None if wanted is None else wanted.get(key, set())
        encoded_modules.append(
            {
                "module": [key.name, *_key_payload(key.key, paths)],
                "combos": [_combination_payload(combination, paths, keep) for combination in sorted(found.combinations, key=lambda item: item.params)],
            }
        )
        if found.limited:
            chosen = sorted((item for item in found.parameter_free if keep is None or item in keep), key=lambda item: (_key_order(item[0]), item[1]))
            encoded_modules[-1]["limited"] = True
            encoded_modules[-1]["free"] = [[*_key_payload(source, paths), is_name] for source, is_name in chosen]
        if found.capped_at is not None:
            encoded_modules[-1]["capped"] = [_index(paths, found.capped_at[0]), found.capped_at[1], found.capped_at[2]]
    hashed = json.dumps({"paths": sorted(paths, key=paths.get), "modules": encoded_modules}, separators=(",", ":"))
    slice_hash = hashlib.sha256(hashed.encode("utf-8")).hexdigest()
    for key, encoded in zip(sorted(modules, key=_module_order), encoded_modules):
        found = modules[key]
        by_index = {index: combination.params for index, combination in enumerate(found.combinations)}
        encoded["instances"] = {path: [list(pair) for pair in by_index[index]] for path, index in sorted(found.instances.items())}
    return {"paths": sorted(paths, key=paths.get), "modules": encoded_modules}, slice_hash


def decode_slice(payload: dict) -> dict[ModuleKey, ModuleCombinations]:
    """The modules a stored slice holds. Raises ValueError for a payload that is not one."""
    try:
        paths = [str(path) for path in payload["paths"]]
        modules: dict[ModuleKey, ModuleCombinations] = {}
        for item in payload["modules"]:
            name, *key = item["module"]
            found = ModuleCombinations()
            index_of: dict[tuple, int] = {}
            for combo in item["combos"]:
                params = tuple((str(n), str(v)) for n, v in combo["params"])
                combination = Combination(params)
                for scope, entries in combo["scopes"].items():
                    for *key_parts, is_name, width, signed, constant, from_value, missing, ranges in entries:
                        combination.scopes.setdefault(scope, {})[(_key_from_payload(key_parts, paths), bool(is_name))] = (
                            None
                            if width is None
                            else ExpressionEntry(int(width), bool(signed), constant, bool(from_value), None if missing is None else ConstantUnknownReason(missing), tuple((int(left), int(right)) for left, right in ranges))
                        )
                for path, line, column, sizes in combo.get("arrays", []):
                    combination.arrays[(paths[int(path)], int(line), int(column))] = None if sizes is None else tuple(int(size) for size in sizes)
                for scope, instances in combo.get("ports", {}).items():
                    for *key_parts, is_name, bindings in instances:
                        combination.ports.setdefault(scope, {})[(_key_from_payload(key_parts, paths), bool(is_name))] = (
                            None if bindings is None else tuple(_binding_from_payload(item, paths) for item in bindings)
                        )
                for scope, actuals in combo.get("arguments", {}).items():
                    for *key_parts, is_name, binding in actuals:
                        combination.arguments.setdefault(scope, {})[(_key_from_payload(key_parts, paths), bool(is_name))] = (
                            None if binding is None else _argument_from_payload(binding)
                        )
                for *key_parts, arm, elaborated in combo.get("arms", []):
                    combination.arms[GenerateArm(_key_from_payload(key_parts, paths), int(arm))] = bool(elaborated)
                for parts in combo.get("rejected", []):
                    combination.rejected_widths.add(_key_from_payload(parts, paths))
                index_of[params] = len(found.combinations)
                found.combinations.append(combination)
            for path, params in item["instances"].items():
                found.instances[str(path)] = index_of[tuple((str(n), str(v)) for n, v in params)]
            found.limited = bool(item.get("limited", False))
            if "capped" in item:
                capped_path, capped_line, capped_column = item["capped"]
                found.capped_at = (paths[int(capped_path)], int(capped_line), int(capped_column))
            for *free_parts, is_name in item.get("free", []):
                found.parameter_free.add((_key_from_payload(free_parts, paths), bool(is_name)))
            modules[ModuleKey(str(name), _key_from_payload(key, paths))] = found
        return modules
    except (KeyError, TypeError, ValueError, IndexError) as error:
        raise ValueError(f"not a stored slice: {error}") from error


def _index(paths: dict[str, int], path: str) -> int:
    return paths.setdefault(path, len(paths))


def _key_payload(key: SourceKey, paths: dict[str, int]) -> list:
    call_path, call_offset = (-1, 0) if key.call_site is None else (_index(paths, key.call_site[0]), key.call_site[1])
    return [_index(paths, key.path), key.start, key.end, call_path, call_offset]


def _key_from_payload(parts: list, paths: list[str]) -> SourceKey:
    path, start, end, call_path, call_offset = parts
    call_site = None if int(call_path) < 0 else (paths[int(call_path)], int(call_offset))
    return SourceKey(paths[int(path)], int(start), int(end), call_site)


def _key_order(key: SourceKey) -> tuple:
    return (key.path, key.start, key.end, key.call_site or ("", 0))


def _module_order(key: ModuleKey) -> tuple:
    return (*_key_order(key.key), key.name)


def _combination_payload(combination: Combination, paths: dict[str, int], keep: set[ExpressionKey] | None) -> dict:
    scopes = {}
    for scope, entries in sorted(combination.scopes.items()):
        chosen = [(key, entry) for key, entry in entries.items() if keep is None or key in keep]
        if not chosen:
            continue
        chosen.sort(key=lambda item: (_key_order(item[0][0]), item[0][1]))
        scopes[scope] = [_entry_payload(key, entry, paths) for key, entry in chosen]
    arrays = [[_index(paths, path), line, column, None if sizes is None else list(sizes)] for (path, line, column), sizes in sorted(combination.arrays.items())]
    payload = {"params": [list(pair) for pair in combination.params], "scopes": scopes, "arrays": arrays}
    ports = _ports_payload(combination, paths, keep)
    if ports:
        payload["ports"] = ports
    arguments = _arguments_payload(combination, paths, keep)
    if arguments:
        payload["arguments"] = arguments
    if combination.arms:
        payload["arms"] = [[*_key_payload(arm.construct, paths), arm.arm, elaborated] for arm, elaborated in sorted(combination.arms.items(), key=lambda item: (_key_order(item[0].construct), item[0].arm))]
    if combination.rejected_widths:
        payload["rejected"] = [_key_payload(key, paths) for key in sorted(combination.rejected_widths, key=_key_order)]
    return payload


def _entry_payload(key: ExpressionKey, entry: ExpressionEntry | None, paths: dict[str, int]) -> list:
    source, is_name = key
    width, signed, constant, from_value, missing, ranges = (None, False, None, False, None, ()) if entry is None else entry
    return [*_key_payload(source, paths), is_name, width, signed, constant, from_value, None if missing is None else str(missing), [list(pair) for pair in ranges]]


def _entry_fields(entry: ExpressionEntry) -> list:
    return [entry.width, entry.signed, entry.constant, entry.from_value, None if entry.missing is None else str(entry.missing), [list(pair) for pair in entry.ranges]]


def _entry_from_fields(fields: list) -> ExpressionEntry:
    width, signed, constant, from_value, missing, ranges = fields
    return ExpressionEntry(int(width), bool(signed), constant, bool(from_value), None if missing is None else ConstantUnknownReason(missing), tuple((int(left), int(right)) for left, right in ranges))


def _binding_payload(binding: PortBinding, paths: dict[str, int]) -> list:
    child = None if binding.child is None else [binding.child.name, *_key_payload(binding.child.key, paths)]
    return [
        binding.port_name,
        None if binding.direction is None else str(binding.direction),
        binding.width,
        binding.signed,
        binding.is_type_parameter,
        binding.is_interface,
        child,
        None if binding.operand is None else _entry_fields(binding.operand),
        binding.uses_default,
        binding.array_size,
        binding.four_state,
        binding.operand_four_state,
        binding.is_integral,
    ]


def _binding_from_payload(item: list, paths: list[str]) -> PortBinding:
    name, direction, width, signed, is_type_parameter, is_interface, child, operand, uses_default, array_size, four_state, operand_four_state, is_integral = item
    return PortBinding(
        str(name),
        None if direction is None else PortDirection(direction),
        None if width is None else int(width),
        None if signed is None else bool(signed),
        bool(is_type_parameter),
        bool(is_interface),
        None if child is None else ModuleKey(str(child[0]), _key_from_payload(child[1:], paths)),
        None if operand is None else _entry_from_fields(operand),
        bool(uses_default),
        int(array_size),
        None if four_state is None else bool(four_state),
        None if operand_four_state is None else bool(operand_four_state),
        bool(is_integral),
    )


def _argument_payload(binding: ArgumentBinding) -> list:
    return [binding.formal_name, str(binding.direction), binding.width, binding.signed, binding.is_integral]


def _argument_from_payload(item: list) -> ArgumentBinding:
    name, direction, width, signed, is_integral = item
    return ArgumentBinding(str(name), PortDirection(direction), None if width is None else int(width), None if signed is None else bool(signed), bool(is_integral))


def _arguments_payload(combination: Combination, paths: dict[str, int], keep: set[ExpressionKey] | None) -> dict:
    arguments = {}
    for scope, actuals in sorted(combination.arguments.items()):
        chosen = [(key, binding) for key, binding in actuals.items() if keep is None or key in keep]
        if not chosen:
            continue
        chosen.sort(key=lambda item: (_key_order(item[0][0]), item[0][1]))
        arguments[scope] = [[*_key_payload(key[0], paths), key[1], None if binding is None else _argument_payload(binding)] for key, binding in chosen]
    return arguments


def _ports_payload(combination: Combination, paths: dict[str, int], keep: set[ExpressionKey] | None) -> dict:
    ports = {}
    for scope, instances in sorted(combination.ports.items()):
        chosen = [(key, bindings) for key, bindings in instances.items() if keep is None or key in keep]
        if not chosen:
            continue
        chosen.sort(key=lambda item: (_key_order(item[0][0]), item[0][1]))
        ports[scope] = [
            [*_key_payload(key[0], paths), key[1], None if bindings is None else [_binding_payload(binding, paths) for binding in bindings]]
            for key, bindings in chosen
        ]
    return ports
