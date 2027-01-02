import warnings
from typing import Any
from typing_extensions import override

from ..electronics_interfaces import *
from .Diode import BaseDiode
from .PartsTable import PartsTableColumn, PartsTableRow
from .PartsTablePart import PartsTableSelector


@abstract_block
class TvsDiode(BaseDiode):
    """Base class for TVS diodes with TVS specific parameters
    Cathode should be connected to the signal, and anode to ground.

    Working voltage is the voltage within which negligible conduction occurs.
    Working voltage specified as -V to +V requires a bidirectional diode, while 0 to +V may generate either.
    Typically, this is set beyond the normal operating range of the line.
    Clamping voltage is the voltage the diode clamps to (technically at some specified current).
    Clamping voltage specified as 0 to +V requires a unidirectional diode, while -V to V may generate either.
    Typically, this is specified low enough to protect components during a transient.

    Current is the operating clamping current range and is checked against the maximum current rating.
    This should always be a positive range.

    This app note lists capacitances for common data buses:
    https://fscdn.rohm.com/en/products/databook/applinote/discrete/diodes/selection_method_and_usage_of_tvs_diodes_an-e.pdf
    """

    def __init__(
        self,
        working_voltage: RangeLike,
        clamping_voltage: RangeLike,
        *,
        current: RangeLike = RangeExpr.ZERO,
        capacitance: RangeLike = Range.all(),
    ) -> None:
        super().__init__()

        self.working_voltage = self.ArgParameter(working_voltage)
        self.clamping_voltage = self.ArgParameter(clamping_voltage)
        self.current = self.ArgParameter(current)
        self.capacitance = self.ArgParameter(capacitance)

        self.actual_working_voltage = self.Parameter(RangeExpr())
        self.actual_breakdown_voltage = self.Parameter(RangeExpr())  # deprecated
        self.actual_clamping_voltage = self.Parameter(RangeExpr())
        self.actual_current_rating = self.Parameter(RangeExpr())  # clamping current rating
        self.actual_capacitance = self.Parameter(RangeExpr())


@non_library
class TableTvsDiode(PartsTableSelector, TvsDiode):
    WORKING_VOLTAGE = PartsTableColumn(Range)
    CLAMPING_VOLTAGE = PartsTableColumn(Range)
    CURRENT_RATING = PartsTableColumn(Range)
    CAPACITANCE = PartsTableColumn(Range)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.generator_param(self.working_voltage, self.clamping_voltage, self.current, self.capacitance)

    @override
    def _row_filter(self, row: PartsTableRow) -> bool:
        return (
            self.get(self.working_voltage).fuzzy_in(row[self.WORKING_VOLTAGE])
            and row[self.CLAMPING_VOLTAGE].fuzzy_in(self.get(self.clamping_voltage))
            and self.get(self.current).fuzzy_in(row[self.CURRENT_RATING])
            and row[self.CAPACITANCE].fuzzy_in(self.get(self.capacitance))
            and super()._row_filter(row)
        )

    @override
    def _row_generate(self, row: PartsTableRow) -> None:
        super()._row_generate(row)
        self.assign(self.actual_working_voltage, row[self.WORKING_VOLTAGE])
        self.assign(self.actual_clamping_voltage, row[self.CLAMPING_VOLTAGE])
        self.assign(self.actual_breakdown_voltage, row[self.WORKING_VOLTAGE])  # deprecated, uses a stricter limit
        self.assign(self.actual_current_rating, row[self.CURRENT_RATING])
        self.assign(self.actual_capacitance, row[self.CAPACITANCE])


class ProtectionTvsDiode(Protection):
    """TVS diode across a power rail. See TvsDiode for parameter descriptions.

    By default, this specifies a TVS diode with working voltage spec as the bus voltage.
    Clamping voltage must be specified, clamping current is unspecified (unrestricted) by default."""

    def __init__(
        self,
        working_voltage: RangeLike = RangeExpr.EMPTY,
        *,
        clamping_voltage: RangeLike = RangeExpr.ALL,  # compatibility behavior only
        current: RangeLike = RangeExpr.ZERO,
    ):
        super().__init__()

        self.pwr = self.Port(VoltageSink(voltage_limits=RangeExpr()), [Power, InOut])
        self.gnd = self.Port(Ground(), [Common])

        if clamping_voltage is RangeExpr.ALL:
            warnings.warn(
                "clamping_voltage is now required, working_voltage is (optionally) auto-derived",
                FutureWarning,
                stacklevel=2,
            )

        self.working_voltage = self.ArgParameter(working_voltage)
        self.clamping_voltage = self.ArgParameter(clamping_voltage)
        self.current = self.ArgParameter(current)

    @override
    def contents(self) -> None:
        super().contents()
        self.diode = self.Block(
            TvsDiode(
                working_voltage=(self.working_voltage == RangeExpr.EMPTY).then_else(
                    self.pwr.voltage_from(self.gnd), self.working_voltage
                ),
                clamping_voltage=self.clamping_voltage,
                current=self.current,
            )
        )
        self.connect(self.pwr.net, self.diode.cathode)
        self.connect(self.gnd.net, self.diode.anode)
        self.require(
            self.pwr.link().voltage.within(self.working_voltage) | (self.working_voltage == RangeExpr.EMPTY),
            "line voltage should be within working voltage",
        )
        self.assign(self.pwr.voltage_limits, self.diode.actual_working_voltage)


class DigitalTvsDiode(Protection):
    """TVS diode protecting a signal line. See TvsDiode for parameter descriptions.

    By default, this specifies a TVS diode with working voltage spec as the bus voltage.
    Clamping voltage must be specified, clamping current is unspecified (unrestricted) by default."""

    def __init__(
        self,
        working_voltage: RangeLike = RangeExpr.EMPTY,
        *,
        clamping_voltage: RangeLike = RangeExpr.ALL,  # compatibility behavior only
        current: RangeLike = RangeExpr.ZERO,
        capacitance: RangeLike = Range.all(),
    ):
        super().__init__()

        self.gnd = self.Port(Ground(), [Common])
        self.io = self.Port(DigitalSink(voltage_limits=RangeExpr()), [InOut])

        self.working_voltage = self.ArgParameter(working_voltage)
        self.clamping_voltage = self.ArgParameter(clamping_voltage)
        self.current = self.ArgParameter(current)
        self.capacitance = self.ArgParameter(capacitance)

        if clamping_voltage is RangeExpr.ALL:
            warnings.warn(
                "clamping_voltage is now required, working_voltage is (optionally) auto-derived",
                FutureWarning,
                stacklevel=2,
            )

    @override
    def contents(self) -> None:
        super().contents()
        self.diode = self.Block(
            TvsDiode(
                working_voltage=(self.working_voltage == RangeExpr.EMPTY).then_else(
                    self.io.link().voltage - self.gnd.link().voltage, self.working_voltage
                ),
                clamping_voltage=self.clamping_voltage,
                current=self.current,
                capacitance=self.capacitance,
            )
        )
        self.connect(self.io.net, self.diode.cathode)
        self.connect(self.gnd.net, self.diode.anode)
        self.require(
            self.io.link().voltage.within(self.working_voltage) | (self.working_voltage == RangeExpr.EMPTY),
            "signal voltage should be within working voltage",
        )
        self.assign(self.io.voltage_limits, self.diode.actual_working_voltage)
