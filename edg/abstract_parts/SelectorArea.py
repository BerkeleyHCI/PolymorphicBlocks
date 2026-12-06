import warnings
from functools import cached_property
from typing import Any

from typing_extensions import override

from ..electronics_model import *
from .PartsTable import PartsTableRow
from .PartsTablePart import PartsTableFootprintFilter, PartsTablePart


@abstract_block
class SelectorArea(PartsTablePart):
    """A base mixin that defines a filter_area range specification for blocks that automatically select parts.
    Provides no implementation, only defines the specification parameter.

    Some common areas for SMD parts:
    01005   R=0.72    C=0.72    D=0.72
    0201    R=0.98    C=0.98    D=0.98
    0402    R=1.7484  C=1.6744  D=1.7484
    0603    R=4.3216  C=4.3216  D=4.3216
    0805    R=6.384   C=6.664   D=6.384
    1206    R=10.2144 C=10.58   D=10.2144
    1812    R=23.01   C=23.4    D=23.01
    2512    R=29.3376           D=29.3376
    """

    def __init__(
        self,
        *args: Any,
        filter_area: RangeLike = RangeExpr.ALL,
        footprint_area: RangeLike = RangeExpr.ALL,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.filter_area = self.ArgParameter(filter_area)
        self.footprint_area = self.ArgParameter(footprint_area)  # deprecated

    @classmethod
    def _footprint_area(cls, footprint_name: str) -> float:
        return FootprintDataTable.area_of(footprint_name)


@non_library
class PartsTableAreaSelector(PartsTableFootprintFilter, SelectorArea):
    """Defines an implementation for the area selector using parts tables and KICAD_FOOTPRINT."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.generator_param(self.filter_area, self.footprint_area)

    @override
    def generate(self) -> None:
        super().generate()
        if self.get(self.footprint_area) != Range.all():
            warnings.warn(f"footprint_area replaced with filter_area", DeprecationWarning)

    @cached_property  # avoid recomputing for every row
    def _row_filter_area(self) -> Range:
        return self.get(self.filter_area).intersect(self.get(self.footprint_area))

    @override
    def _row_filter(self, row: PartsTableRow) -> bool:
        area = self._row_filter_area
        return super()._row_filter(row) and (FootprintDataTable.area_of(row[self.KICAD_FOOTPRINT]) in area)

    @classmethod
    def _row_area(cls, row: PartsTableRow) -> float:
        """Returns the area of the part in the row, for use in sorting."""
        return FootprintDataTable.area_of(row[cls.KICAD_FOOTPRINT])
