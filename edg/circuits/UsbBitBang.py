from typing_extensions import deprecated, override

from ..abstract_parts import *


class UsbBitBang(BitBangAdapter, Block):
    """Bit-bang circuit for USB, from the UPduino3.0 circuit and for 3.3v.
    Presumably generalizes to any digital pin that can be driven fast enough.

    TODO: a more formal analysis of tolerances"""

    @staticmethod
    @deprecated("replace with a DigitalBidirSeriesResistor instantiation", category=FutureWarning)
    def digital_external_from_link(link_port: DigitalBidir) -> DigitalBidir:
        """Creates a DigitalBidir model that is the external-facing port that exports from
        an internal-facing (link-side) port. The internal-facing port should be ideal.
        These are basically the semantics of a DigitalBidir bridge.
        TODO: unify code w/ DigitalBidir bridge?"""
        return DigitalBidir(
            voltage=link_port.link().voltage,
            current_draw=link_port.link().current_draw,
            voltage_limits=link_port.link().voltage_limits,
            current_limits=link_port.link().current_limits,
            output_thresholds=link_port.link().output_thresholds,
            input_thresholds=link_port.link().input_thresholds,
            pulldown_capable=link_port.link().pulldown_capable,
            pullup_capable=link_port.link().pullup_capable,
        )

    def __init__(self) -> None:
        super().__init__()
        self.usb = self.Port(UsbDevicePort(speed=(UsbLink.UsbLowSpeed, UsbLink.UsbFullSpeed)), [Output])

        # Internally, this behaves like a bridge, with defined 'external' (USB) and 'internal' (FPGA)
        # sides and propagating port data from internal to external as with bridge semantics.
        # Undirected / bidirectional propagation doesn't work with the current solver, since
        # we need the FPGA-side link voltage to propagate to the USB port, and the USB-side link voltage
        # to propagate to the FPGA port, and this causes both to deadlock (both link voltages depend on
        # the port voltages, and neither is available until the other link voltage is available).
        # Other ideas include moving to a fixed point solver, but that has other trade-offs.
        # TODO: need modeling against USB spec
        self.dp = self.Port(DigitalBidir())
        self.dm = self.Port(DigitalBidir())
        self.dp_pull = self.Port(DigitalSink())

    @override
    def contents(self) -> None:
        super().contents()

        self.dp_pull_res = self.Block(Resistor(1.5 * kOhm(tol=0.05)))
        self.connect(self.dp_pull_res.a, self.dp_pull.net)
        self.dp_res = self.Block(Resistor(68 * Ohm(tol=0.05)))
        self.connect(self.dp_res.b, self.dp.net)
        self.connect(self.dp_pull_res.b, self.dp_res.a, self.usb.dp)
        self.dm_res = self.Block(Resistor(68 * Ohm(tol=0.05)))
        self.connect(self.dm_res.b, self.dm.net)
        self.connect(self.dm_res.a, self.usb.dm)

    def connected_from(self, dp_pull: Port[DigitalLink], dp: Port[DigitalLink], dm: Port[DigitalLink]) -> "UsbBitBang":
        builder.block().connect(dp_pull, self.dp_pull)
        builder.block().connect(dp, self.dp)
        builder.block().connect(dm, self.dm)
        return self
