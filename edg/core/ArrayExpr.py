from __future__ import annotations

from typing import Generic, Any, Type, Optional, Union, Iterable, Sequence, List

from typing_extensions import TypeVar, override

from .Binding import EqOp, ArrayBinding, UnarySetOpBinding, BinarySetOpBinding, BinaryOpBinding
from .ConstraintExpr import (
    ConstraintExpr,
    IntLike,
    FloatExpr,
    FloatLike,
    RangeExpr,
    RangeLike,
    BoolExpr,
    BoolLike,
    StringLike,
    NumericOp,
    BoolOp,
    RangeSetOp,
    Binding,
    StringExpr,
    IntExpr,
)
from .Core import Refable
from .Ports import BasePort
from .Range import Range
from .. import edgir


class SampleElementBinding(Binding):
    def __init__(self) -> None:
        super().__init__()

    @override
    def get_subexprs(
        self,
    ) -> Iterable[Union[ConstraintExpr, BasePort]]:  # element should be returned by the containing ConstraintExpr
        return []

    @override
    def populate_expr_proto(self, pb: edgir.ValueExpr, expr: ConstraintExpr, ref_map: Refable.RefMapType) -> None:
        raise ValueError  # can't be used directly


SelfType = TypeVar("SelfType", bound="ArrayExpr")
ArrayEltType = TypeVar("ArrayEltType", bound=ConstraintExpr, covariant=True, default=ConstraintExpr)
ArrayWrappedType = TypeVar("ArrayWrappedType", covariant=True, default=Any)
ArrayCastableType = TypeVar("ArrayCastableType", contravariant=True, default=Any)


class ArrayExpr(
    ConstraintExpr[ArrayWrappedType, ArrayCastableType], Generic[ArrayEltType, ArrayWrappedType, ArrayCastableType]
):
    """An Array-valued ConstraintExpr (a variable-sized list of ConstraintExpr).
    All the cases are explicitly expanded (eg, ArrayBoolExpr, ArrayIntExpr, ...) because ConstraintExpr requires the
    wrapped-type and castable-type (for example, used in Generator.generator(...) args), yet ArrayExpr also needs the
    element type, and there doesn't seem to be any way to express that these are related. So all three are provided,
    explicitly in the subclasses.
    """

    _elt_type: Type[ArrayEltType]  # TODO ClassVar[] but unsupported for TypeVars

    @classmethod
    @override
    def _from_lit(cls, pb: edgir.ValueLit) -> ArrayWrappedType:
        assert pb.HasField("array")
        return [cls._elt_type._from_lit(sub_pb) for sub_pb in pb.array.elts]  # type: ignore

    @classmethod
    @override
    def _to_expr_type(cls: Type[SelfType], input: ArrayCastableType) -> SelfType:
        if isinstance(input, cls):
            assert input._is_bound()
            return input
        elif isinstance(input, list):
            elts = [cls._elt_type._to_expr_type(elt) for elt in input]
            return cls()._bind(ArrayBinding(elts))
        else:
            raise TypeError(f"arg to {cls.__name__} must be ArrayCastableType, got {input} of type {type(input)}")

    @classmethod
    @override
    def _populate_decl_proto(cls, pb: edgir.ValInit) -> None:
        cls._elt_type._populate_decl_proto(pb.array)

    @staticmethod
    def array_of_elt(elt: ConstraintExpr) -> ArrayExpr:
        """Returns the ArrayExpr type that wraps some element expr."""
        if isinstance(elt, BoolExpr):
            return ArrayBoolExpr()
        elif isinstance(elt, IntExpr):
            return ArrayIntExpr()
        elif isinstance(elt, FloatExpr):
            return ArrayFloatExpr()
        elif isinstance(elt, RangeExpr):
            return ArrayRangeExpr()
        elif isinstance(elt, StringExpr):
            return ArrayStringExpr()
        else:
            raise TypeError(f"unknown ConstraintExpr type for wrapped param {elt}")

    def __init__(self: SelfType, initializer: Optional[Union[SelfType, ArrayCastableType]] = None) -> None:
        super().__init__(initializer)
        self._elt_sample: ArrayEltType = self._elt_type()._new_bind(SampleElementBinding())

    def all_unique(self) -> BoolExpr:
        return BoolExpr()._new_bind(UnarySetOpBinding(self, EqOp.all_unique, BoolExpr._to_expr_type(True)))

    def all_equal(self) -> BoolExpr:
        return BoolExpr()._new_bind(UnarySetOpBinding(self, EqOp.all_equal, BoolExpr._to_expr_type(True)))

    def concat(self: SelfType, other: ArrayCastableType) -> SelfType:
        return self._new_bind(BinaryOpBinding(self, self._to_expr_type(other), NumericOp.add))


ArrayBoolLike = Union["ArrayBoolExpr", Sequence[BoolLike]]


class ArrayBoolExpr(ArrayExpr[BoolExpr, List[bool], ArrayBoolLike]):
    _elt_type = BoolExpr

    def __invert__(self) -> ArrayBoolExpr:
        return self._new_bind(UnarySetOpBinding(self, BoolOp.op_not, ArrayBoolExpr._to_expr_type([])))

    def any(self) -> BoolExpr:
        return BoolExpr()._new_bind(UnarySetOpBinding(self, BoolOp.op_or, BoolExpr._to_expr_type(False)))

    def all(self) -> BoolExpr:
        return BoolExpr()._new_bind(UnarySetOpBinding(self, BoolOp.op_and, BoolExpr._to_expr_type(True)))

    def count(self) -> IntExpr:
        return IntExpr()._new_bind(UnarySetOpBinding(self, NumericOp.sum, IntExpr._to_expr_type(0)))


ArrayIntLike = Union["ArrayIntExpr", Sequence[IntLike]]


class ArrayIntExpr(ArrayExpr[IntExpr, List[int], ArrayIntLike]):
    _elt_type = IntExpr

    def sum(self) -> IntExpr:
        return self._elt_type._new_bind(UnarySetOpBinding(self, NumericOp.sum, IntExpr._to_expr_type(0)))


ArrayFloatLike = Union["ArrayFloatExpr", Sequence[FloatLike]]


class ArrayFloatExpr(ArrayExpr[FloatExpr, List[float], ArrayFloatLike]):
    _elt_type = FloatExpr

    def sum(self) -> FloatExpr:
        return self._elt_type._new_bind(UnarySetOpBinding(self, NumericOp.sum, FloatExpr._to_expr_type(0)))

    def min(self) -> FloatExpr:
        return FloatExpr()._new_bind(UnarySetOpBinding(self, RangeSetOp.min, FloatExpr._to_expr_type(float("inf"))))

    def max(self) -> FloatExpr:
        return FloatExpr()._new_bind(UnarySetOpBinding(self, RangeSetOp.max, FloatExpr._to_expr_type(float("-inf"))))


ArrayRangeLike = Union["ArrayRangeExpr", Sequence[RangeLike]]


class ArrayRangeExpr(ArrayExpr[RangeExpr, List[Range], ArrayRangeLike]):
    _elt_type = RangeExpr

    def _create_binary_set_op(self, lhs: ConstraintExpr, rhs: ConstraintExpr, op: NumericOp) -> ArrayRangeExpr:
        """Creates a new expression that is the result of a binary operation on inputs, and returns my own type.
        Any operand can be of any type (eg, scalar-array, array-array, array-scalar), and it is up to the caller
        to ensure this makes sense. No type checking happens here."""
        assert lhs._is_bound() and rhs._is_bound()
        return self._new_bind(BinarySetOpBinding(lhs, rhs, op))

    # TODO support pointwise multiply in the future
    def __rtruediv__(self, other: Union[FloatLike, RangeLike]) -> ArrayRangeExpr:
        """Broadcast-pointwise invert-and-multiply (division with array as rhs)"""
        return self._create_binary_set_op(
            self._elt_type._new_bind(UnarySetOpBinding(self, NumericOp.invert, ArrayRangeExpr._to_expr_type([]))),
            RangeExpr._to_expr_type(other),
            NumericOp.mul,
        )

    def elts_equals(self, other: RangeLike) -> ArrayBoolExpr:
        """Returns an ArrayBoolExpr of equality between each element of this and single-element other.
        TODO: generalize to equality for other array types, needs some generic version of _to_expr_type"""
        return ArrayBoolExpr()._new_bind(BinarySetOpBinding(self, RangeExpr._to_expr_type(other), EqOp.all_equal))

    def intersection(self) -> RangeExpr:
        return self._elt_type._new_bind(
            UnarySetOpBinding(self, RangeSetOp.intersection, RangeExpr._to_expr_type(RangeExpr.ALL))
        )

    def hull(self) -> RangeExpr:
        return self._elt_type._new_bind(
            UnarySetOpBinding(self, RangeSetOp.hull, RangeExpr._to_expr_type(RangeExpr.EMPTY))
        )

    def sum(self) -> RangeExpr:
        return self._elt_type._new_bind(UnarySetOpBinding(self, NumericOp.sum, RangeExpr._to_expr_type((0, 0))))


ArrayStringLike = Union["ArrayStringExpr", Sequence[StringLike]]


class ArrayStringExpr(ArrayExpr[StringExpr, List[str], ArrayStringLike]):
    _elt_type = StringExpr
