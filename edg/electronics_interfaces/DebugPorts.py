from typing import *
from typing_extensions import override

from ..electronics_model import *
from .DigitalPorts import DigitalSink, DigitalSource, DigitalBidir, DigitalBidirBridge, DigitalSinkBridge


class SwdLink(Link):
    def __init__(self) -> None:
        super().__init__()

        self.host = self.Port(SwdHostPort.empty())
        self.device = self.Port(SwdTargetPort.empty())
        self.pull = self.Port(Vector(SwdPullPort.empty()), optional=True)

    @override
    def contents(self) -> None:
        super().contents()

        self.swdio = self.connect(
            self.host.swdio, self.device.swdio, self.pull.map_extract(lambda port: port.swdio), flatten=True
        )
        self.swclk = self.connect(
            self.host.swclk, self.device.swclk, self.pull.map_extract(lambda port: port.swclk), flatten=True
        )


class SwdHostPort(Port[SwdLink]):
    link_type = SwdLink

    def __init__(self, model: Optional[DigitalBidir] = None) -> None:
        super().__init__()
        if model is None:
            model = DigitalBidir()  # ideal by default
        self.swdio = self.Port(model)
        self.swclk = self.Port(DigitalSource.from_bidir(model))


class SwdTargetBridge(PortBridge):
    def __init__(self) -> None:
        super().__init__()

        self.outer_port = self.Port(SwdTargetPort.empty())
        self.inner_link = self.Port(SwdHostPort(DigitalBidir.empty()))

    @override
    def contents(self) -> None:
        super().contents()

        self.swdio_bridge = self.Block(DigitalBidirBridge())
        self.connect(self.outer_port.swdio, self.swdio_bridge.outer_port)
        self.connect(self.swdio_bridge.inner_link, self.inner_link.swdio)

        self.swclk_bridge = self.Block(DigitalSinkBridge())
        self.connect(self.outer_port.swclk, self.swclk_bridge.outer_port)
        self.connect(self.swclk_bridge.inner_link, self.inner_link.swclk)


class SwdTargetPort(Port[SwdLink]):
    link_type = SwdLink
    bridge_type = SwdTargetBridge

    def __init__(self, model: Optional[DigitalBidir] = None) -> None:
        super().__init__()
        if model is None:
            model = DigitalBidir()  # ideal by default
        self.swdio = self.Port(model)
        self.swclk = self.Port(DigitalSink.from_bidir(model))


class SwdPullPort(Port[SwdLink]):
    link_type = SwdLink

    def __init__(self, model: Optional[DigitalSource] = None) -> None:
        super().__init__()
        if model is None:
            model = DigitalSource()  # ideal by default
        self.swdio = self.Port(model)
        self.swclk = self.Port(model)
