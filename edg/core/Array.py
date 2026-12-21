from __future__ import annotations

import itertools
from abc import abstractmethod
from functools import cached_property
from typing import (
    Generic,
    Any,
    Tuple,
    Type,
    Optional,
    Union,
    Iterable,
    overload,
    Hashable,
    List,
    ItemsView,
    Callable,
    Dict,
)

from typing_extensions import deprecated, TypeVar, override

from .ArrayExpr import ArrayExpr, ArrayRangeExpr, ArrayStringExpr, ArrayBoolExpr, ArrayFloatExpr, ArrayIntExpr
from .Binding import LengthBinding, AllocatedBinding
from .Builder import builder
from .ConstraintExpr import BoolExpr, ConstraintExpr, FloatExpr, RangeExpr, StringExpr, IntExpr, Binding
from .Core import Refable, non_library
from .HdlUserExceptions import EdgTypeError
from .Ports import BasePort, Port
from .. import edgir


class MapExtractBinding(Binding):
    def __init__(self, container: BaseVector, elt: ConstraintExpr):
        super().__init__()
        self.container = container
        self.elt = elt

    @override
    def get_subexprs(self) -> Iterable[Union[ConstraintExpr, BasePort]]:
        return [self.container]

    @override
    def populate_expr_proto(self, pb: edgir.ValueExpr, expr: ConstraintExpr, ref_map: Refable.RefMapType) -> None:
        contained_map = self.container._get_elt_sample()._create_ref_map(edgir.LocalPath())
        pb.map_extract.container.ref.CopyFrom(ref_map[self.container])  # TODO support arbitrary refs
        pb.map_extract.path.CopyFrom(contained_map[self.elt])


class FlattenBinding(Binding):
    def __init__(self, elts: ConstraintExpr):
        super().__init__()
        self.elts = elts

    @override
    def get_subexprs(self) -> Iterable[Union[ConstraintExpr, BasePort]]:
        return [self.elts]

    @override
    def populate_expr_proto(self, pb: edgir.ValueExpr, expr: ConstraintExpr, ref_map: Refable.RefMapType) -> None:
        pb.unary_set.op = edgir.UnarySetExpr.Op.FLATTEN
        self.elts._populate_expr_proto(pb.unary_set.vals, ref_map)
        pb.unary_set.empty_value.literal.array.SetInParent()  # mark as empty array


@non_library
class BaseVector(BasePort):
    @abstractmethod
    def _get_elt_sample(self) -> BasePort: ...


# A 'fake'/'intermediate'/'view' vector object used as a return in map_extract operations.
VectorType = TypeVar("VectorType", bound=Port, default=Port)


@non_library
class DerivedVector(BaseVector, Generic[VectorType]):
    # TODO: Library types need to be removed from the type hierarchy, because this does not generate into a library elt
    def __init__(self, base: BaseVector, target: VectorType) -> None:
        if not isinstance(base, BaseVector):
            raise TypeError(f"base of DerivedVector(...) must be BaseVector, got {base} of type {type(base)}")
        if not isinstance(target, BasePort):
            raise TypeError(f"target of DerivedVector(...) must be BasePort, got {target} of type {type(target)}")

        super().__init__()

        assert base._is_bound()
        assert target._is_bound()  # TODO check target in base, TODO check is elt sample type
        self.base = base
        self.target = target
        assert base._parent is not None  # to satisfy type checker, though kind of duplicates _is_bound
        self._bind_in_place(base._parent)

    @override
    def _type_of(self) -> Hashable:
        return (self.target._type_of(),)

    @override
    def _get_elt_sample(self) -> BasePort:
        return self.target

    @override
    def _populate_portlike_proto(self, pb: edgir.PortLike) -> None:
        raise RuntimeError()  # this can't be a block's port

    @override
    def _def_to_proto(self) -> edgir.PortTypes:
        raise RuntimeError()  # this doesn't generate into a library element

    @override
    def _get_initializers(self, path_prefix: List[str]) -> List[Tuple[ConstraintExpr, List[str], ConstraintExpr]]:
        raise RuntimeError()  # should never happen

    @override
    def _recursive_parameters(self) -> List[ConstraintExpr]:
        raise RuntimeError()  # should never happen


# An 'elastic' array of ports type, with unspecified length at declaration time, and length
# determined by connections in the parent block.
@non_library
class Vector(BaseVector, Generic[VectorType]):
    # TODO: Library types need to be removed from the type hierarchy, because this does not generate into a library elt
    def __init__(self, tpe: VectorType) -> None:
        if not isinstance(tpe, BasePort):
            raise EdgTypeError(f"arg to Vector(...)", tpe, BasePort)

        super().__init__()

        assert not tpe._is_bound()
        self._tpe = tpe
        self._elt_sample = tpe._bind(self)
        self._elts: Optional[Dict[str, VectorType]] = None  # concrete elements, for boundary ports
        self._elt_next_index = 0
        self._requests: List[Tuple[Optional[str], BasePort]] = []  # used to track request / request_vector for ref_map

    @override
    def __repr__(self) -> str:
        # TODO dedup w/ Core.__repr__
        # but this can't depend on get_def_name since that crashes
        return "Array[%s]@%02x" % (self._elt_sample, (id(self) // 4) & 0xFF)

    def __getitem__(self, item: str) -> VectorType:
        """Returns a port previously defined by append_elt, indexed by (required) suggested_name.
        Can only be called from the block defining this port (where this is a boundary port),
        and this port must be bound."""
        assert self._is_bound(), "not bound, can't create array elements"
        assert builder.block() is self._block_parent(), "can only create elts in block parent of array"
        assert self._elts is not None, "no elts defined"
        return self._elts[item]

    def items(self) -> ItemsView[str, VectorType]:
        assert self._elts is not None, "no elts defined"
        return self._elts.items()

    # unlike most other LibraryElement types, the names are stored in _elts and _allocates
    @override
    def _name_of(self, subelt: Any, *, debug: bool = False) -> str:
        if self._elts is not None:
            for name, elt in self._elts.items():
                if subelt is elt:
                    return name

        for i, (suggested_name, allocate_elt) in enumerate(self._requests):
            if subelt is allocate_elt:
                if suggested_name is not None:
                    return suggested_name
                else:
                    return f"_allocate_{i}"

        raise ValueError(f"{subelt} not in Vector")

    @override
    def _get_elt_sample(self) -> BasePort:
        return self._elt_sample

    @override
    def _get_def_name(self) -> str:
        raise RuntimeError()  # this doesn't generate into a library element

    @override
    def _populate_portlike_proto(self, pb: edgir.PortLike) -> None:
        pb.array.self_class.target.name = self._elt_sample._get_def_name()
        if self._elts is not None:
            pb.array.ports.SetInParent()  # mark as defined, even if empty
            for name, elt in self._elts.items():
                elt._populate_portlike_proto(edgir.add_pair(pb.array.ports.ports, name))

    @override
    def _def_to_proto(self) -> edgir.PortTypes:
        raise RuntimeError()  # this doesn't generate into a library element

    @override
    def _build_ref_map(self, ref_map: Refable.RefMapType, prefix: edgir.LocalPath) -> None:
        super()._build_ref_map(ref_map, prefix)
        ref_map[self._length] = edgir.localpath_concat(prefix, edgir.LENGTH)
        ref_map[self._requested] = edgir.localpath_concat(prefix, edgir.ALLOCATED)
        elts_items = self._elts.items() if self._elts is not None else []
        for index, elt in elts_items:
            elt._build_ref_map(ref_map, edgir.localpath_concat(prefix, index))
        for suggested_name, request in self._requests:
            request._build_ref_map(ref_map, edgir.localpath_concat(prefix, edgir.Allocate(suggested_name)))

    @override
    def _get_initializers(self, path_prefix: List[str]) -> List[Tuple[ConstraintExpr, List[str], ConstraintExpr]]:
        if self._elts is not None:
            return list(
                itertools.chain(*[elt._get_initializers(path_prefix + [name]) for (name, elt) in self._elts.items()])
            )
        else:
            return []

    @override
    def _recursive_parameters(self) -> List[ConstraintExpr]:
        if self._elts is not None:
            return list(itertools.chain(*[elt._recursive_parameters() for (_, elt) in self._elts.items()]))
        else:
            return []

    def defined(self) -> None:
        """Marks this vector as defined, even if it is empty. Can be called multiple times, and append_elt can continue
        to be used.
        Can only be called from the block defining this port (where this is a boundary port),
        and this port must be bound."""
        assert self._is_bound(), "not bound, can't create array elements"
        assert builder.block() is self._block_parent(), "can only create elts in block parent of array"

        if self._elts is None:
            self._elts = {}

    def append_elt(self, tpe: VectorType, suggested_name: Optional[str] = None) -> VectorType:
        """Appends a new element of this array (if this is not to be a dynamically-sized array - including
        when subclassing a base class with a dynamically-sized array) with either the number of elements
        or with specific names of elements.
        Argument is the port model (optionally with initializers) and an optional suggested name.
        Can only be called from the block defining this port (where this is a boundary port),
        and this port must be bound."""
        assert self._is_bound(), "not bound, can't create array elements"
        block_parent = self._block_parent()
        assert builder.block() is block_parent, "can only create elts in block parent of array"
        assert type(tpe) is type(
            self._tpe
        ), f"created elts {type(tpe)} must be same type as array type {type(self._tpe)}"

        if self._elts is None:
            self._elts = {}
        if suggested_name is None:
            suggested_name = str(self._elt_next_index)
            self._elt_next_index += 1
        assert suggested_name not in self._elts, f"duplicate Port Vector element name {suggested_name}"

        self._elts[suggested_name] = elt = tpe._bind(self)

        # generate initializers as assigns
        for param, path, initializer in elt._get_initializers([]):
            block_parent._assign_initializer(param, initializer, self, [suggested_name] + path)

        return self._elts[suggested_name]

    @deprecated("renamed to request", category=FutureWarning)
    def allocate(self, suggested_name: Optional[str] = None) -> VectorType:
        return self.request(suggested_name)

    def request(self, suggested_name: Optional[str] = None) -> VectorType:
        """Returns a new port of this Vector.
        Can only be called from the block containing the block containing this as a port (used to allocate a
        port of an internal block).
        To create elements where this is the boundary block, use init_elts(...).
        """
        from .HierarchyBlock import Block

        assert self._is_bound(), "not bound, can't allocate array elements"
        block_parent = self._block_parent()
        assert isinstance(block_parent, Block), "can only allocate from ports of a Block"
        assert (
            block_parent._parent is None or builder.block() is block_parent._parent
        ), "can only allocate ports of internal blocks"  # None case is to allow elaborating in unit tests
        # self._elts is ignored, since that defines the inner-facing behavior, which this is outer-facing behavior
        allocated = type(self._tpe).empty()._bind(self)
        self._requests.append((suggested_name, allocated))
        return allocated

    @deprecated("renamed to request_vector", category=FutureWarning)
    def allocate_vector(self, suggested_name: Optional[str] = None) -> Vector[VectorType]:
        return self.request_vector(suggested_name)

    def request_vector(self, suggested_name: Optional[str] = None) -> Vector[VectorType]:
        """Returns a new dynamic-length, array-port slice of this Vector.
        Can only be called from the block containing the block containing this as a port (used to allocate a
        port of an internal block).
        Can only be used as an array elements sink.
        """
        from .HierarchyBlock import Block

        assert self._is_bound(), "not bound, can't allocate array elements"
        block_parent = self._block_parent()
        assert isinstance(block_parent, Block), "can only allocate from ports of a Block"
        assert (
            block_parent._parent is None or builder.block() is block_parent._parent
        ), "can only allocate ports of internal blocks"  # None case is to allow elaborating in unit tests
        # self._elts is ignored, since that defines the inner-facing behavior, which this is outer-facing behavior
        allocated = Vector(type(self._tpe).empty())._bind(self)
        self._requests.append((suggested_name, allocated))
        return allocated

    @cached_property  # required to be identity equal for ref_map
    def _length(self) -> IntExpr:
        return IntExpr()._bind(LengthBinding(self))

    def length(self) -> IntExpr:
        return self._length

    @deprecated("renamed to requested", category=FutureWarning)
    def allocated(self) -> ArrayStringExpr:
        return self.requested()

    @cached_property  # required to be identity equal for ref_map
    def _requested(self) -> ArrayStringExpr:
        return ArrayStringExpr()._bind(AllocatedBinding(self))

    def requested(self) -> ArrayStringExpr:
        return self._requested

    @override
    def _type_of(self) -> Hashable:
        return (self._elt_sample._type_of(),)

    def elt_type(self) -> Type[VectorType]:
        """Returns the type of the element."""
        return type(self._elt_sample)

    SelectorType = TypeVar("SelectorType", bound=ConstraintExpr)

    @staticmethod
    def validate_selector(expected: Type[SelectorType], result: ConstraintExpr) -> SelectorType:
        # TODO check returned type is child
        if not isinstance(result, expected):
            raise EdgTypeError(f"selector return", result, expected)
        return result

    ExtractPortType = TypeVar("ExtractPortType", bound=Port)

    # See the note in ArrayExpr for why this is expanded.
    @overload
    def map_extract(self, selector: Callable[[VectorType], BoolExpr]) -> ArrayBoolExpr: ...

    @overload
    def map_extract(self, selector: Callable[[VectorType], IntExpr]) -> ArrayIntExpr: ...

    @overload
    def map_extract(self, selector: Callable[[VectorType], FloatExpr]) -> ArrayFloatExpr: ...

    @overload
    def map_extract(self, selector: Callable[[VectorType], RangeExpr]) -> ArrayRangeExpr: ...

    @overload
    def map_extract(self, selector: Callable[[VectorType], StringExpr]) -> ArrayStringExpr: ...

    @overload
    def map_extract(self, selector: Callable[[VectorType], ExtractPortType]) -> DerivedVector[ExtractPortType]: ...

    def map_extract(
        self, selector: Callable[[VectorType], Union[ConstraintExpr, ExtractPortType]]
    ) -> Union[ArrayExpr, DerivedVector[ExtractPortType]]:
        param = selector(self._elt_sample)
        if isinstance(param, ConstraintExpr):  # TODO check that returned type is child
            return ArrayExpr.array_of_elt(param)._bind(MapExtractBinding(self, param))
        elif isinstance(param, Port):
            return DerivedVector(self, param)
        else:
            raise EdgTypeError(f"selector return", param, (ConstraintExpr, Port))

    def any_connected(self) -> BoolExpr:
        return self.any(lambda port: port.is_connected())

    def any(self, selector: Callable[[VectorType], BoolExpr]) -> BoolExpr:
        param = self.validate_selector(BoolExpr, selector(self._elt_sample))
        return ArrayBoolExpr()._bind(MapExtractBinding(self, param)).any()

    def all(self, selector: Callable[[VectorType], BoolExpr]) -> BoolExpr:
        param = self.validate_selector(BoolExpr, selector(self._elt_sample))
        return ArrayBoolExpr()._bind(MapExtractBinding(self, param)).all()

    def count(self, selector: Callable[[VectorType], BoolExpr]) -> IntExpr:
        param = self.validate_selector(BoolExpr, selector(self._elt_sample))
        return ArrayBoolExpr()._bind(MapExtractBinding(self, param)).count()

    @overload
    def sum(self, selector: Callable[[VectorType], RangeExpr]) -> RangeExpr: ...

    @overload
    def sum(self, selector: Callable[[VectorType], FloatExpr]) -> FloatExpr: ...

    def sum(self, selector: Callable[[VectorType], Union[RangeExpr, FloatExpr]]) -> Union[RangeExpr, FloatExpr]:
        param = selector(self._elt_sample)
        if isinstance(param, FloatExpr):
            return ArrayFloatExpr()._bind(MapExtractBinding(self, param)).sum()
        elif isinstance(param, RangeExpr):
            return ArrayRangeExpr()._bind(MapExtractBinding(self, param)).sum()
        else:  # TODO check that returned type is child
            raise EdgTypeError(f"selector return", param, (FloatExpr, RangeExpr))

    def min(self, selector: Callable[[VectorType], FloatExpr]) -> FloatExpr:
        param = self.validate_selector(FloatExpr, selector(self._elt_sample))
        return ArrayFloatExpr()._bind(MapExtractBinding(self, param)).min()

    def max(self, selector: Callable[[VectorType], FloatExpr]) -> FloatExpr:
        param = self.validate_selector(FloatExpr, selector(self._elt_sample))
        return ArrayFloatExpr()._bind(MapExtractBinding(self, param)).max()

    def intersection(self, selector: Callable[[VectorType], RangeExpr]) -> RangeExpr:
        param = self.validate_selector(RangeExpr, selector(self._elt_sample))
        return ArrayRangeExpr()._bind(MapExtractBinding(self, param)).intersection()

    def hull(self, selector: Callable[[VectorType], RangeExpr]) -> RangeExpr:
        param = self.validate_selector(RangeExpr, selector(self._elt_sample))
        return ArrayRangeExpr()._bind(MapExtractBinding(self, param)).hull()

    ArrayType = TypeVar("ArrayType", bound=ArrayExpr)

    def flatten(self, selector: Callable[[VectorType], ArrayType]) -> ArrayType:
        param = self.validate_selector(ArrayExpr, selector(self._elt_sample))
        array_of_arrays = ArrayExpr.array_of_elt(param._elt_sample)._bind(MapExtractBinding(self, param))
        return ArrayExpr.array_of_elt(param._elt_sample)._bind(FlattenBinding(array_of_arrays))  # type: ignore
