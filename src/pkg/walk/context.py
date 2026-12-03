from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable
from ..parser._syntax_queries.node_cache import NodeCache, NodeCacheLike
from ..vnodes.base_vnode import BaseVNode
from ..semantic.scope import Scope

_UNSET: Any = object()


@dataclass(frozen=True)
class ModuleFrame:
    """Strongly typed contextual data for an enclosing module declaration."""
    module_raw: object
    async_reset_signals: frozenset[str] = frozenset()
    cache: NodeCacheLike = field(default_factory=NodeCache)


@dataclass(frozen=True)
class ProceduralBlockFrame:
    """Strongly typed contextual data for an enclosing procedural block."""
    block_raw: object
    missing_sensitivity: dict[object, object] = field(default_factory=dict)
    mix_trigger: object | None = None
    multiple_nonblocking_write_triggers: dict[object, object] = field(default_factory=dict)
    is_comb: bool = False
    async_reset_names: frozenset[str] = frozenset()
    reset: object | None = None  # the block's `ResetClassification`, computed once for its rules


@dataclass(frozen=True)
class CaseStatementFrame:
    """Strongly typed contextual data for an enclosing case statement."""
    case_raw: object
    fsm_model: object | None = None


class ContextFlag(Enum):

    # --- Timing / sensitivity ---
    HAS_EVENT_CONTROL = auto()
    POSEDGE = auto()
    NEGEDGE = auto()

    # --- Semantic classification ---
    ALWAYS = auto()        # always @(posedge/negedge ...)
    ALWAYS_FF = auto()
    ALWAYS_COMB = auto()      # always_comb / always @*
    ALWAYS_LATCH = auto()

    # --- Statement-level ---
    IN_EXPRESSION = auto()
    IN_ASSIGNMENT = auto()
    BLOCKING_ASSIGN = auto()
    NONBLOCKING_ASSIGN = auto()

    CASE_GENERATE = auto()
    DEFAULT = auto()


class Context:

    def __init__(
        self,
        flags: set[ContextFlag] | None = None,
        scope: Scope | None = None,
        *,
        _parent: "Context | None" = None,
        _vnode: BaseVNode | None = None,
        data: dict[str, Any] | None = None,
        module_frame: ModuleFrame | None = None,
        block_frame: ProceduralBlockFrame | None = None,
        case_frame: CaseStatementFrame | None = None,
        node_cache: NodeCacheLike | None = _UNSET,
    ):
        self._parent = _parent
        self._vnode = _vnode
        self._memo: dict[str, object] | None = None  # answers of `nearest` and `collect`, by key
        self.flags = flags if flags is not None else set()
        self._scope = scope
        self.data = data if data is not None else {}
        self.module_frame = (
            module_frame
            if module_frame is not None
            else (_parent.module_frame if _parent is not None else None)
        )
        self.block_frame = (
            block_frame
            if block_frame is not None
            else (_parent.block_frame if _parent is not None else None)
        )
        self.case_frame = (
            case_frame
            if case_frame is not None
            else (_parent.case_frame if _parent is not None else None)
        )
        if node_cache is not _UNSET:
            self.node_cache: NodeCacheLike | None = node_cache
        elif module_frame is not None:
            self.node_cache = module_frame.cache
        elif _parent is not None:
            self.node_cache = _parent.node_cache
        else:
            self.node_cache = None

    def iter_ancestors(self, include_self: bool = True) -> Iterator[BaseVNode]:
        """Iterate vnodes from current node up through ancestors towards the root."""
        node: "Context | None" = self
        seen: dict[int, "Context"] = {}  # holds each context so its address cannot be reused while listed
        if not include_self and node is not None:
            seen[id(node)] = node
            node = node._parent
        while node is not None and node._vnode is not None and id(node) not in seen:
            seen[id(node)] = node
            yield node._vnode
            node = node._parent

    def nearest(self, key: str, predicate: Callable[[BaseVNode], bool]) -> BaseVNode | None:
        """The nearest vnode from this context upward, this one included, that satisfies `predicate`.

        The answer is kept in the context for `key`, so a use under a long chain of branches reads the answer of the
        context above it instead of walking to the root: each step up is taken once for the whole descent. `key` names
        the question and `predicate` depends on the vnode alone."""
        walked: list[Context] = []
        seen: dict[int, Context] = {}  # holds each context so its address cannot be reused while listed
        node: Context | None = self
        result: BaseVNode | None = None
        while node is not None and node._vnode is not None and id(node) not in seen:
            if node._memo is not None and key in node._memo:
                result = node._memo[key]  # type: ignore[assignment]
                break
            seen[id(node)] = node
            walked.append(node)
            if predicate(node._vnode):
                result = node._vnode
                break
            node = node._parent
        for context in walked:
            if context._memo is None:
                context._memo = {}
            context._memo[key] = result
        return result

    def collect(self, key: str, value_of: Callable[[BaseVNode], object | None]) -> tuple[object, ...]:
        """The values `value_of` gives for the vnodes from this context upward, this one included, innermost first,
        leaving out the vnodes that give None. Kept per context for `key` like `nearest`: a context adds its own value
        to the tuple of the context above it."""
        walked: list[Context] = []
        seen: dict[int, Context] = {}
        node: Context | None = self
        values: tuple[object, ...] = ()
        while node is not None and node._vnode is not None and id(node) not in seen:
            if node._memo is not None and key in node._memo:
                values = node._memo[key]  # type: ignore[assignment]
                break
            seen[id(node)] = node
            walked.append(node)
            node = node._parent
        for context in reversed(walked):
            value = value_of(context._vnode)
            if value is not None:
                values = (value,) + values
            if context._memo is None:
                context._memo = {}
            context._memo[key] = values
        return values

    def fold(
        self,
        key: str,
        step: Callable[[BaseVNode, Any], Any],
        initial: Any = 0,
        include_self: bool = True,
    ) -> Any:
        """A value built from the vnodes from the root down to this context: the root's step is given `initial`, and
        each vnode's step is given the value of the context above it (`step(vnode, value_above)`). With
        `include_self=False` the value is that of the context above this one, which is `initial` for a context with
        none. Each context keeps its value for `key`, so a question about the depth of a statement under a long chain
        is answered from the context above it, one step for each context for the whole descent. `step` depends on its
        two arguments alone."""
        if not include_self:
            above = self._parent
            return above.fold(key, step, initial) if above is not None and above._vnode is not None else initial
        walked: list[Context] = []
        seen: dict[int, Context] = {}
        node: Context | None = self
        value = initial
        while node is not None and node._vnode is not None and id(node) not in seen:
            if node._memo is not None and key in node._memo:
                value = node._memo[key]
                break
            seen[id(node)] = node
            walked.append(node)
            node = node._parent
        for context in reversed(walked):
            value = step(context._vnode, value)
            if context._memo is None:
                context._memo = {}
            context._memo[key] = value
        return value

    def collect_above(self, key: str, value_of: Callable[[BaseVNode, BaseVNode], object | None]) -> tuple[object, ...]:
        """The values `value_of(ancestor, child)` gives for the vnodes above this context (this one left out), innermost
        first, leaving out the None ones; `child` is the vnode of the context just below the ancestor on the way down to
        this one. What lies above a context is fixed by the chain above it, so each context keeps its tuple for `key` and
        the context below it adds the value of its parent in front."""
        walked: list[Context] = []
        seen: dict[int, Context] = {}
        node: Context | None = self
        top: Context | None = None  # the first context on the way up that already has its answer
        above_top: tuple[object, ...] = ()
        while node is not None and node._vnode is not None and id(node) not in seen:
            if node._memo is not None and key in node._memo:
                top = node
                above_top = node._memo[key]  # type: ignore[assignment]
                break
            seen[id(node)] = node
            walked.append(node)
            node = node._parent
        parent, above_parent = top, above_top
        for context in reversed(walked):  # from the outermost context without an answer inward
            if parent is not None and parent._vnode is not None:
                value = value_of(parent._vnode, context._vnode)
                current = above_parent if value is None else (value,) + above_parent
            else:
                current = ()
            if context._memo is None:
                context._memo = {}
            context._memo[key] = current
            parent, above_parent = context, current
        return above_parent if walked else above_top

    def enclosing(
        self,
        predicate: Callable[[BaseVNode], bool],
        include_self: bool = False,
    ) -> BaseVNode | None:
        """Return the nearest enclosing ancestor vnode satisfying `predicate`."""
        for vnode in self.iter_ancestors(include_self=include_self):
            if predicate(vnode):
                return vnode
        return None

    @property
    def stack(self) -> list[BaseVNode]:
        """Ancestor chain from root to current node, rebuilt on demand from parent pointers."""
        nodes = list(self.iter_ancestors(include_self=True))
        nodes.reverse()
        return nodes

    def push(self, vnode: BaseVNode) -> "Context":
        return Context(
            flags=self.flags,
            scope=self._scope,
            data=self.data,
            _parent=self,
            _vnode=vnode,
            module_frame=self.module_frame,
            block_frame=self.block_frame,
            case_frame=self.case_frame,
            node_cache=self.node_cache,
        )

    def with_flag(self, flag: ContextFlag) -> "Context":
        return Context(
            flags=self.flags | {flag},
            scope=self._scope,
            data=self.data,
            _parent=self._parent,
            _vnode=self._vnode,
            module_frame=self.module_frame,
            block_frame=self.block_frame,
            case_frame=self.case_frame,
            node_cache=self.node_cache,
        )

    def has(self, flag: ContextFlag) -> bool:
        return flag in self.flags

    def with_scope(self, scope: Scope) -> "Context":
        return Context(
            flags=self.flags,
            scope=scope,
            data=self.data,
            _parent=self._parent,
            _vnode=self._vnode,
            module_frame=self.module_frame,
            block_frame=self.block_frame,
            case_frame=self.case_frame,
            node_cache=self.node_cache,
        )

    def with_data(self, key: str, value: Any) -> "Context":
        return Context(
            flags=self.flags,
            scope=self._scope,
            data={**self.data, key: value},
            _parent=self._parent,
            _vnode=self._vnode,
            module_frame=self.module_frame,
            block_frame=self.block_frame,
            case_frame=self.case_frame,
            node_cache=self.node_cache,
        )

    def with_node_cache(self, cache: NodeCacheLike | None) -> "Context":
        if cache is not None:
            new_data = {**self.data, "module_cache": cache}
        else:
            new_data = {k: v for k, v in self.data.items() if k != "module_cache"}
        return Context(
            flags=self.flags,
            scope=self._scope,
            data=new_data,
            _parent=self._parent,
            _vnode=self._vnode,
            module_frame=self.module_frame,
            block_frame=self.block_frame,
            case_frame=self.case_frame,
            node_cache=cache,
        )

    def with_module_frame(self, frame: ModuleFrame | None) -> "Context":
        cache: NodeCacheLike | None = frame.cache if frame else None
        new_data = {
            **self.data,
            "module_async_resets": set(frame.async_reset_signals) if frame else set(),
            "module_cache": frame.cache if frame else {},
        }
        return Context(
            flags=self.flags,
            scope=self._scope,
            data=new_data,
            _parent=self._parent,
            _vnode=self._vnode,
            module_frame=frame,
            block_frame=self.block_frame,
            case_frame=self.case_frame,
            node_cache=cache,
        )

    def with_block_frame(self, frame: ProceduralBlockFrame | None) -> "Context":
        new_data = {
            **self.data,
            "missing_sensitivity": frame.missing_sensitivity if frame else {},
            "mix_trigger": frame.mix_trigger if frame else None,
            "multiple_nonblocking_write_triggers": frame.multiple_nonblocking_write_triggers if frame else {},
            "comb_always_block": (frame.block_raw, frame.is_comb) if frame else None,
            "block_async_reset_names": (frame.block_raw, set(frame.async_reset_names)) if frame else None,
        }
        return Context(
            flags=self.flags,
            scope=self._scope,
            data=new_data,
            _parent=self._parent,
            _vnode=self._vnode,
            module_frame=self.module_frame,
            block_frame=frame,
            case_frame=self.case_frame,
            node_cache=self.node_cache,
        )

    def with_case_frame(self, frame: CaseStatementFrame | None) -> "Context":
        new_data = {
            **self.data,
            "fsm_model": (frame.case_raw, frame.fsm_model) if frame else None,
        }
        return Context(
            flags=self.flags,
            scope=self._scope,
            data=new_data,
            _parent=self._parent,
            _vnode=self._vnode,
            module_frame=self.module_frame,
            block_frame=self.block_frame,
            case_frame=frame,
            node_cache=self.node_cache,
        )

    def scope(self) -> Scope:
        if self._scope is None:
            raise RuntimeError("Context has no scope")
        return self._scope

    def __repr__(self) -> str:
        return f"stack: {self.stack} \nflags: {self.flags} \nscope: {self._scope}"
