import warnings
from typing import Any
from typing_extensions import override

from ..electronics_model import *
from .SwdCortexConnectors import (
    SwdCortexTargetConnector,
    SwdCortexTargetConnectorReset,
    SwdCortexTargetConnectorSwo,
    SwdCortexTargetConnectorTdi,
)
from ..electronics_interfaces.DebugPorts import SwdTargetPort
from .IoController import BaseIoController, IoController


class IoControllerProgrammingSwd(BlockInterfaceMixin[BaseIoController]):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

        self.prog_swd = self.Port(
            SwdTargetPort.empty(),
            optional=True,
            doc="SWD programming port, will not generate a connector if connected. "
            "Does not include reset, which may be connected separately.",
        )


@non_library
class IoControllerWithSwdTargetConnector(IoControllerProgrammingSwd, IoController, GeneratorBlock):
    """Functional mixin for an IoController that can be programmed by SWD.
    This generates a SWD connector with ground, power, SWD, and reset, if explicit SWD is not connected.
    For nonstandard connections (eg, using additional pins on the connector or omitting reset),
    instantiate a SWD connector at the top level and make connections explicitly.

    Subclasses must connect the swd_node and reset_node to the microcontroller.
    Subclasses must also ensure the internal GPIO vector is left open (not direct vector-connected).
    """

    def __init__(
        self,
        swd_connect_swo: BoolLike = False,
        swd_connect_tdi: BoolLike = False,
        swd_connect_reset: BoolLike = True,
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self.swd_connect_swo = self.ArgParameter(swd_connect_swo)
        self.swd_connect_tdi = self.ArgParameter(swd_connect_tdi)
        self.swd_connect_reset = self.ArgParameter(swd_connect_reset)
        self.generator_param(self.swd_connect_swo, self.swd_connect_tdi, self.swd_connect_reset)
        self.generator_param(self.prog_swd.is_connected())
        self.swd_node = self.connect()  # connect this internal node to the microcontroller
        self.reset_node = self.connect()  # connect this internal node to the microcontroller

    @override
    def generate(self) -> None:
        super().generate()

        if self.get(self.prog_swd.is_connected()):
            self.connect(self.prog_swd, self.swd_node)
            assert not self.get(self.swd_connect_swo), "can't use both swd_connect_swo and explicit swd connection"
            assert not self.get(self.swd_connect_tdi), "can't use both swd_connect_tdi and explicit swd connection"
        else:
            self.swd = self.Block(SwdCortexTargetConnector())
            self.connect(self.swd.gnd, self.gnd)
            self.connect(self.swd.pwr, self.pwr)
            self.connect(self.swd_node, self.swd.swd)

            if self.get(self.swd_connect_swo):
                self.connect(self.ic.gpio.request("swd_swo"), self.swd.with_mixin(SwdCortexTargetConnectorSwo()).swo)  # type: ignore
                warnings.warn(
                    "instantiate and connect a programming port at the top-level instead of using swd_connect_swo",
                    FutureWarning,
                )
            if self.get(self.swd_connect_tdi):
                self.connect(self.ic.gpio.request("swd_tdi"), self.swd.with_mixin(SwdCortexTargetConnectorTdi()).tdi)  # type: ignore
                warnings.warn(
                    "instantiate and connect a programming port at the top-level instead of using swd_connect_tdi",
                    FutureWarning,
                )
            if self.get(self.swd_connect_reset):  # reset commonly connected but not required by SWD
                self.connect(self.reset_node, self.swd.with_mixin(SwdCortexTargetConnectorReset()).reset)
            else:
                warnings.warn(
                    "instantiate and connect a programming port at the top-level instead of using !swd_connect_reset",
                    FutureWarning,
                )
