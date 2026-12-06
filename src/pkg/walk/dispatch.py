# src/pkg/walk/dispatch.py
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Callable, Protocol, TypeVar

from ..vnodes.base_vnode import BaseVNode


class Handler(Protocol):
    """Minimal walk-handler contract used by `Dispatch` and `Walker`."""

    def children(self, vnode: Any) -> Iterable[BaseVNode]: ...

    def update_context(self, ctx: Any, vnode: Any, symbol_table: Any) -> Any: ...

    def on_exit(self, ctx: Any, vnode: Any, symbol_table: Any) -> None: ...


_HandlerT = TypeVar("_HandlerT", bound=Handler)


class Dispatch:
    def __init__(
        self,
        default_handler: Handler | None = None,
        registry: Mapping[type[Any], Handler] | None = None,
    ) -> None:
        self._default: Handler | None = default_handler
        self._registry: dict[type[Any], Handler] = dict(registry) if registry is not None else {}
        self._resolved: dict[type[Any], Handler] = {}

    def set_default(self, handler: Handler) -> None:
        self._default = handler
        self._resolved.clear()

    def register(self, raw_cls: type[Any]) -> Callable[[type[_HandlerT]], type[_HandlerT]]:
        def decorator(handler_cls: type[_HandlerT]) -> type[_HandlerT]:
            self._registry[raw_cls] = handler_cls()
            self._resolved.clear()
            return handler_cls

        return decorator

    def get(self, vnode: BaseVNode) -> Handler:
        raw_cls = type(vnode.raw)
        handler = self._resolved.get(raw_cls)
        if handler is not None:
            return handler

        for cls in raw_cls.__mro__:
            if cls in self._registry:
                handler = self._registry[cls]
                break
        else:
            if self._default is None:
                raise RuntimeError(
                    "Dispatch has no default handler configured; pass default_handler or use build_dispatch()."
                )
            handler = self._default

        self._resolved[raw_cls] = handler
        return handler


dispatch = Dispatch()
