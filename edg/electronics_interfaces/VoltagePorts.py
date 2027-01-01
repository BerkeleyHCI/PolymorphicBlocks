from __future__ import annotations

from typing import *
from typing_extensions import deprecated, override

from ..electronics_model import *
from .GroundPort import GroundLink, Ground, GroundReference
from ..util import deprecated_param_remap

if TYPE_CHECKING:
    from .DigitalPorts import DigitalSource
    from .AnalogPort import AnalogSource


class VoltageLink(Link):
    @classmethod
    def _voltage_range(cls, port: Port[VoltageLink]) -> RangeExpr:
        """Returns the voltage for a Voltage port, either sink or source"""
        if isinstance(port, VoltageSource):
            return port.voltage
        elif isinstance(port, VoltageSink):
            return port.link().voltage
        else:
            raise TypeError

    @classmethod
    def _supply_voltage_range(cls, neg: Port[GroundLink], pos: Port[VoltageLink]) -> RangeExpr:
        """For a negative and positive Voltage port (either sink or source), returns the voltage span."""
        return GroundLink._voltage_range(neg).hull(cls._voltage_range(pos))

    def __init__(self) -> None:
        super().__init__()

        self.source = self.Port(VoltageSource.empty())
        self.sinks = self.Port(Vector(VoltageSink.empty()))

        self.voltage = self.Parameter(RangeExpr())
        self.voltage_limits = self.Parameter(RangeExpr())
        self.current_draw = self.Parameter(RangeExpr())
        self.current_limits = self.Parameter(RangeExpr())

        self.reverse_voltage = self.Parameter(RangeExpr())
        self.reverse_voltage_limits = self.Parameter(RangeExpr())
        self.reverse_current_draw = self.Parameter(RangeExpr())
        self.reverse_current_limits = self.Parameter(RangeExpr())

    @override
    def contents(self) -> None:
        super().contents()

        self.description = DescriptionString(
            "<b>voltage</b>: ",
            DescriptionString.FormatUnits(self.voltage, "V"),
            " <b>of limits</b>: ",
            DescriptionString.FormatUnits(self.voltage_limits, "V"),
            "\n<b>current</b>: ",
            DescriptionString.FormatUnits(self.current_draw, "A"),
            " <b>of limits</b>: ",
            DescriptionString.FormatUnits(self.current_limits, "A"),
        )

        self.net = self.connect(self.source.net, self.sinks.map_extract(lambda x: x.net), flatten=True)

        self.assign(self.voltage, self.source.voltage)
        self.assign(self.voltage_limits, self.sinks.intersection(lambda x: x.voltage_limits))
        self.require(self.voltage_limits.contains(self.voltage), "voltage out of limits")
        self.assign(self.current_limits, self.source.current_limits)
        self.assign(self.current_draw, self.sinks.sum(lambda x: x.current_draw))
        self.require(self.current_limits.contains(self.current_draw), "current draw out of limits")

        has_reverse_voltage = self.reverse_voltage != RangeExpr.EMPTY
        self.assign(self.reverse_voltage, self.sinks.hull(lambda x: x.reverse_voltage))
        self.assign(self.reverse_voltage_limits, self.source.reverse_voltage_limits)
        # use implications to gate the reverse voltage requirements, since not all sources will support reverse voltage
        self.require(
            has_reverse_voltage.implies(self.reverse_voltage_limits != RangeExpr.EMPTY),
            "reverse voltage source must have reverse voltage sink",
        )
        self.require(
            (~(self.sinks.map_extract(lambda x: x.reverse_voltage).elts_equals(RangeExpr.EMPTY))).count() <= 1,
            "multiple reverse voltage sources not allowed",
        )

        self.require(
            has_reverse_voltage.implies(self.reverse_voltage_limits.contains(self.reverse_voltage)),
            "reverse voltage out of range",
        )
        self.require(
            has_reverse_voltage.implies(self.voltage_limits.contains(self.reverse_voltage)),
            "reverse voltage out of range of voltage limits",
        )
        self.require(
            has_reverse_voltage.implies(self.reverse_voltage_limits.contains(self.voltage)),
            "voltage out of range of reverse voltage limits",
        )

        self.assign(self.reverse_current_draw, self.source.reverse_current_draw)
        self.assign(self.reverse_current_limits, self.sinks.hull(lambda x: x.reverse_current_limits))
        self.require(
            has_reverse_voltage.implies(self.reverse_current_limits.contains(self.reverse_current_draw)),
            "reverse current out of limits",
        )

    @property
    @deprecated(f"renamed to current_draw", category=FutureWarning)
    def current_drawn(self) -> RangeExpr:
        return self.current_draw

    @property
    @deprecated(f"renamed to reverse_current_draw", category=FutureWarning)
    def reverse_current_drawn(self) -> RangeExpr:
        return self.reverse_current_draw


class VoltageSinkBridge(PortBridge):
    def __init__(self) -> None:
        super().__init__()

        self.outer_port = self.Port(
            VoltageSink(
                current_draw=RangeExpr(),
                voltage_limits=RangeExpr(),
                reverse_voltage=RangeExpr(),
                reverse_current_limits=RangeExpr(),
            )
        )

        # Here we ignore the current_limits of the inner port, instead relying on the main link to handle it
        # The outer port's voltage_limits is untouched and should be defined in the port def.
        # TODO: it's a slightly optimization to handle them here. Should it be done?
        # TODO: or maybe current_limits / voltage_limits shouldn't be a port, but rather a block property?
        # However, reverse_voltage_limit is assigned explicitly since it determines reverse sink support
        self.inner_link = self.Port(
            VoltageSource(
                voltage=RangeExpr(),
                reverse_voltage_limits=RangeExpr(),
                reverse_current_draw=RangeExpr(),
            )
        )

    @override
    def contents(self) -> None:
        super().contents()

        self.connect(self.outer_port.net, self.inner_link.net)

        self.assign(self.outer_port.current_draw, self.inner_link.link().current_draw)
        self.assign(self.outer_port.voltage_limits, self.inner_link.link().voltage_limits)
        self.assign(self.outer_port.reverse_voltage, self.inner_link.link().reverse_voltage)
        self.assign(self.outer_port.reverse_current_limits, self.inner_link.link().reverse_current_limits)

        self.assign(self.inner_link.voltage, self.outer_port.link().voltage)
        self.assign(self.inner_link.reverse_voltage_limits, self.outer_port.link().reverse_voltage_limits)
        self.assign(self.inner_link.reverse_current_draw, self.outer_port.link().reverse_current_draw)


class VoltageSourceBridge(PortBridge):  # basic passthrough port, sources look the same inside and outside
    def __init__(self) -> None:
        super().__init__()

        self.outer_port = self.Port(
            VoltageSource(
                voltage=RangeExpr(),
                current_limits=RangeExpr(),
                reverse_voltage_limits=RangeExpr(),
                reverse_current_draw=RangeExpr(),
            )
        )

        # Here we ignore the voltage_limits of the inner port, instead relying on the main link to handle it
        # The outer port's current_limits is untouched and should be defined in tte port def.
        # TODO: it's a slightly optimization to handle them here. Should it be done?
        # TODO: or maybe current_limits / voltage_limits shouldn't be a port, but rather a block property?
        self.inner_link = self.Port(
            VoltageSink(
                current_draw=RangeExpr(),
                reverse_voltage=RangeExpr(),
                reverse_current_limits=RangeExpr.ALL,
            )
        )

    @override
    def contents(self) -> None:
        super().contents()

        self.connect(self.outer_port.net, self.inner_link.net)

        self.assign(self.outer_port.voltage, self.inner_link.link().voltage)
        self.assign(
            self.outer_port.current_limits, self.inner_link.link().current_limits
        )  # TODO adjust for inner current draw
        self.assign(self.outer_port.reverse_voltage_limits, self.inner_link.link().reverse_voltage_limits)
        self.assign(self.outer_port.reverse_current_draw, self.inner_link.link().reverse_current_draw)

        self.assign(self.inner_link.current_draw, self.outer_port.link().current_draw)
        self.assign(self.inner_link.reverse_voltage, self.outer_port.link().reverse_voltage)


class VoltageBase(Port[VoltageLink]):
    link_type = VoltageLink

    # these are here (instead of in VoltageSource) since the port may be on the other side of a bridge
    def as_ground(self, current_draw: RangeLike = RangeExpr.ZERO) -> GroundReference:
        """Adapts this port to a ground. Current draw is the current draw from this port, and is required
        since ground does not model current draw.
        """
        return self._convert(VoltageSinkAdapterGroundReference(current_draw))

    def as_digital_source(self) -> DigitalSource:
        return self._convert(VoltageSinkAdapterDigitalSource())

    def as_analog_source(self) -> AnalogSource:
        return self._convert(VoltageSinkAdapterAnalogSource())

    def voltage_from(self, gnd: Union[Ground, GroundReference]) -> RangeExpr:
        """Returns the expression for the bus voltage difference from a gnd port."""
        return self.link().voltage - gnd.link().voltage


class VoltageSink(HasPassivePort, VoltageBase):
    bridge_type = VoltageSinkBridge

    @staticmethod
    def from_gnd(
        gnd: Port[GroundLink], voltage_limits: RangeLike = RangeExpr.ALL, current_draw: RangeLike = RangeExpr.ZERO
    ) -> "VoltageSink":
        return VoltageSink(voltage_limits=gnd.link().voltage + voltage_limits, current_draw=current_draw)

    def __init__(
        self,
        voltage_limits: RangeLike = RangeExpr.ALL,
        current_draw: RangeLike = RangeExpr.ZERO,
        reverse_voltage: RangeLike = RangeExpr.EMPTY,
        reverse_current_limits: RangeLike = RangeExpr.EMPTY,
    ) -> None:
        super().__init__()

        self.net = self.Port(Passive())

        self.voltage_limits: RangeExpr = self.Parameter(RangeExpr(voltage_limits))
        self.current_draw: RangeExpr = self.Parameter(RangeExpr(current_draw))

        self.reverse_voltage: RangeExpr = self.Parameter(RangeExpr(reverse_voltage))
        self.reverse_current_limits: RangeExpr = self.Parameter(RangeExpr(reverse_current_limits))

    @property
    @deprecated(f"renamed to reverse_voltage", category=FutureWarning)
    def reverse_voltage_out(self) -> RangeExpr:
        return self.reverse_voltage


class VoltageSinkAdapterGroundReference(PortAdapter["GroundReference"]):
    def __init__(self, current_draw: RangeLike):
        super().__init__()
        from .GroundPort import GroundReference

        self.src = self.Port(VoltageSink(current_draw=current_draw))
        self.dst = self.Port(GroundReference(voltage=self.src.link().voltage))
        self.connect(self.src.net, self.dst.net)


class VoltageSinkAdapterDigitalSource(PortAdapter["DigitalSource"]):
    def __init__(self) -> None:
        from .DigitalPorts import DigitalSource

        super().__init__()
        self.src = self.Port(VoltageSink(current_draw=RangeExpr()))
        self.dst = self.Port(
            DigitalSource(
                voltage=self.src.link().voltage,
                output_thresholds=(FloatExpr._to_expr_type(-float("inf")), self.src.link().voltage.upper()),
            )
        )
        self.assign(self.src.current_draw, self.dst.link().current_draw)  # TODO might be an overestimate

        self.connect(self.dst.net, self.src.net)


class VoltageSinkAdapterAnalogSource(KicadImportablePortAdapter["AnalogSource"]):
    def __init__(self) -> None:
        from .AnalogPort import AnalogSource

        super().__init__()
        self.src = self.Port(VoltageSink(current_draw=RangeExpr()))
        self.dst = self.Port(
            AnalogSource(
                voltage=self.src.link().voltage,
                signal=self.src.link().voltage,
                impedance=(0, 0) * Ohm,  # TODO not actually true, but pretty darn low?
            )
        )
        self.assign(self.src.current_draw, self.dst.link().current_draw)
        self.connect(self.dst.net, self.src.net)


class VoltageSource(HasPassivePort, VoltageBase):
    bridge_type = VoltageSourceBridge

    @deprecated_param_remap(("voltage_out", "voltage"))
    def __init__(
        self,
        voltage: RangeLike = RangeExpr.ZERO,
        current_limits: RangeLike = RangeExpr.ALL,
        reverse_voltage_limits: RangeLike = RangeExpr.EMPTY,
        reverse_current_draw: RangeLike = RangeExpr.EMPTY,
    ) -> None:
        super().__init__()

        self.net = self.Port(Passive())

        self.voltage: RangeExpr = self.Parameter(RangeExpr(voltage))
        self.current_limits: RangeExpr = self.Parameter(RangeExpr(current_limits))

        self.reverse_voltage_limits: RangeExpr = self.Parameter(RangeExpr(reverse_voltage_limits))
        self.reverse_current_draw: RangeExpr = self.Parameter(RangeExpr(reverse_current_draw))

    @property
    @deprecated(f"renamed to voltage", category=FutureWarning)
    def voltage_out(self) -> RangeExpr:
        return self.voltage


Power = PortTag(VoltageSink)  # General positive voltage port, should only be mutually exclusive with the below
