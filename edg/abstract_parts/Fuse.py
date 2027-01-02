from typing import Any, Optional, Type, ClassVar
from typing_extensions import deprecated, override

from ..electronics_interfaces import *
from .PartsTable import PartsTableColumn, PartsTableRow
from .PartsTablePart import PartsTableSelector
from .StandardFootprint import StandardFootprint, HasStandardFootprint


@abstract_block
class Fuse(DiscreteComponent, HasStandardFootprint):
    _STANDARD_FOOTPRINT = lambda: FuseStandardFootprint

    def __init__(
        self, trip_current: RangeLike, *, hold_current: RangeLike = RangeExpr.ALL, voltage: RangeLike = RangeExpr.ZERO
    ) -> None:
        """Model-wise, equivalent to a VoltageSource|Sink passthrough, with a trip rating."""
        super().__init__()

        self.a = self.Port(Passive())
        self.b = self.Port(Passive())

        self.hold_current = self.ArgParameter(hold_current)  # current within which this will NOT trip
        self.actual_hold_current = self.Parameter(RangeExpr())
        self.trip_current = self.ArgParameter(trip_current)  # current within (and outside hold) which this will trip
        self.actual_trip_current = self.Parameter(RangeExpr())
        self.voltage = self.ArgParameter(voltage)  # operating voltage
        self.actual_voltage_rating = self.Parameter(RangeExpr())

    @override
    def contents(self) -> None:
        super().contents()

        self.description = DescriptionString(
            "<b>trip current:</b> ",
            DescriptionString.FormatUnits(self.actual_trip_current, "A"),
            " <b>of spec:</b> ",
            DescriptionString.FormatUnits(self.trip_current, "A"),
            "\n",
            "<b>hold current:</b> ",
            DescriptionString.FormatUnits(self.actual_hold_current, "A"),
            " <b>of spec:</b> ",
            DescriptionString.FormatUnits(self.hold_current, "A"),
            "\n",
            "<b>voltage rating:</b> ",
            DescriptionString.FormatUnits(self.actual_voltage_rating, "V"),
            " <b>of operating:</b> ",
            DescriptionString.FormatUnits(self.voltage, "V"),
        )

        self.require(self.actual_trip_current.within(self.trip_current), "trip current not within specified rating")
        self.require(self.actual_hold_current.within(self.hold_current), "hold current not within specified rating")
        self.require(self.voltage.within(self.actual_voltage_rating), "operating voltage not within rating")


class FuseStandardFootprint(StandardFootprint[Fuse]):
    REFDES_PREFIX = "F"

    FOOTPRINT_PINNING_MAP = {
        (
            "Resistor_SMD:R_0201_0603Metric",
            "Resistor_SMD:R_0402_1005Metric",
            "Resistor_SMD:R_0603_1608Metric",
            "Resistor_SMD:R_0805_2012Metric",
            "Resistor_SMD:R_1206_3216Metric",
            "Resistor_SMD:R_1210_3225Metric",
            "Resistor_SMD:R_1812_4532Metric",
            "Resistor_SMD:R_2010_5025Metric",
            "Resistor_SMD:R_2512_6332Metric",
        ): lambda block: {
            "1": block.a,
            "2": block.b,
        },
    }


class SeriesPowerFuse(Protection):
    """Series fuse for power applications.

    Defaults to a hold_current of the actual current draw, and standoff voltage of the actual rail voltage.
    Specify either to give wider ranges."""

    _FUSE_TYPE: ClassVar[Type[Fuse]] = Fuse

    def __init__(
        self,
        trip_current: RangeLike,
        *,
        hold_current: RangeLike = RangeExpr.EMPTY,
        voltage: RangeLike = RangeExpr.EMPTY,
    ) -> None:
        super().__init__()

        self.pwr_in = self.Port(
            VoltageSink(voltage_limits=RangeExpr(), current_draw=RangeExpr()),
            [Power, Input],
        )
        self.pwr_out = self.Port(
            VoltageSource(voltage=self.pwr_in.link().voltage, current_limits=RangeExpr()),  # ignore voltage drop
            [Output],
        )
        self.gnd = self.Port(Ground(), [Common])  # used as a voltage reference only, not connected

        self.fuse = self.Block(
            self._FUSE_TYPE(
                trip_current=trip_current,
                hold_current=(hold_current == RangeExpr.EMPTY).then_else(
                    self.pwr_out.link().current_draw, hold_current
                ),
                voltage=(voltage == RangeExpr.EMPTY).then_else(self.pwr_in.voltage_from(self.gnd), voltage),
            )
        )
        self.connect(self.pwr_in.net, self.fuse.a)
        self.connect(self.pwr_out.net, self.fuse.b)

        self.assign(self.pwr_in.voltage_limits, self.fuse.actual_voltage_rating + self.gnd.link().voltage)
        self.assign(self.pwr_in.current_draw, self.pwr_out.link().current_draw)
        self.assign(self.pwr_out.current_limits, (0, self.fuse.actual_hold_current.lower()))

    def connected(
        self, pwr_in: Optional[Port[VoltageLink]] = None, pwr_out: Optional[Port[VoltageLink]] = None
    ) -> "SeriesPowerFuse":
        """Convenience function to connect both ports, returning this object so it can still be given a name."""
        if pwr_in is not None:
            builder.block().connect(pwr_in, self.pwr_in)
        if pwr_out is not None:
            builder.block().connect(pwr_out, self.pwr_out)
        return self


@abstract_block
class PptcFuse(Fuse):
    """PPTC self-resetting fuse"""


@non_library
class TableFuse(PartsTableSelector, Fuse):
    TRIP_CURRENT = PartsTableColumn(Range)
    HOLD_CURRENT = PartsTableColumn(Range)
    VOLTAGE_RATING = PartsTableColumn(Range)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.generator_param(self.trip_current, self.hold_current, self.voltage)

    @override
    def _row_filter(self, row: PartsTableRow) -> bool:
        return (
            row[self.HOLD_CURRENT].fuzzy_in(self.get(self.hold_current))
            and row[self.TRIP_CURRENT].fuzzy_in(self.get(self.trip_current))
            and self.get(self.voltage).fuzzy_in(row[self.VOLTAGE_RATING])
            and super()._row_filter(row)
        )

    @override
    def _row_generate(self, row: PartsTableRow) -> None:
        super()._row_generate(row)
        self.assign(self.actual_trip_current, row[self.TRIP_CURRENT])
        self.assign(self.actual_hold_current, row[self.HOLD_CURRENT])
        self.assign(self.actual_voltage_rating, row[self.VOLTAGE_RATING])


@deprecated(
    "use SeriesPowerFuse and a top-level refinement to specify a PPTC fuse", stacklevel=2, category=FutureWarning
)
class SeriesPowerPptcFuse(SeriesPowerFuse):
    _FUSE_TYPE = PptcFuse
