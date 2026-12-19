import warnings
from typing import Type, Generic, ClassVar
from typing_extensions import TypeVar, deprecated, override

from ..electronics_model import *
from .VoltagePorts import VoltageSource, VoltageSink, VoltageLink
from .DigitalPorts import DigitalSource, DigitalSink, DigitalLink


@deprecated("use generators and self.get(_.is_connected()) instead", stacklevel=2, category=FutureWarning)
@abstract_block  # really this is just a category
class DefaultConnectionBlock(InternalBlock):
    """A utility block that takes in an input port that may be connected
    and an output port that is required, and if the input is not present, connects the
    output to a default port.
    If the input is present, the default port presents an 'ideal' port. - TODO can this be a true disconnect?
    If the input is not present, the default port is connected to the output.
    """

    pass


with warnings.catch_warnings():
    # suppress subclass deprecation warnings purely within the library
    warnings.simplefilter("ignore", FutureWarning)

    OutputType = TypeVar("OutputType", covariant=True, bound=Port, default=Port)
    InputsType = TypeVar("InputsType", covariant=True, bound=Port, default=Port)
    LinkType = TypeVar("LinkType", covariant=True, bound=Link, default=Link)
    SelfType = TypeVar("SelfType", bound="BaseConnectedGenerator")

    @non_library  # this can't be instantiated
    @deprecated("use generators and self.get(_.is_connected()) instead", stacklevel=2, category=FutureWarning)
    class BaseConnectedGenerator(DefaultConnectionBlock, GeneratorBlock, Generic[OutputType, InputsType, LinkType]):
        """The template actually lives here"""

        INPUTS_TYPE: ClassVar[Type[Port]]
        OUTPUT_TYPE: ClassVar[Type[Port]]

        def __init__(self, in_is_connected: BoolLike = BoolExpr()) -> None:
            """in_is_connected needs to be connected from above, since from the perspective
            of this block, the input is always (locally) connected"""
            super().__init__()
            self.out = self.Port(self.OUTPUT_TYPE.empty())
            self.in_connected = self.Port(self.INPUTS_TYPE.empty(), optional=True)
            self.in_default = self.Port(self.INPUTS_TYPE.empty())
            self.in_is_connected = self.ArgParameter(in_is_connected)
            self.generator_param(self.in_is_connected)

        @override
        def generate(self) -> None:
            super().generate()
            if self.get(self.in_is_connected):
                self.connect(self.out, self.in_connected)
                self.in_default.init_from(self.INPUTS_TYPE())  # create ideal port
            else:
                self.connect(self.out, self.in_default)
                # no ideal port needed, this should be invalid anyways

        def out_with_default(
            self: SelfType, out: Port[LinkType], in_connected: Port[LinkType], in_default: Port[LinkType]
        ) -> SelfType:
            # note this runs in parent scope, so in_is_connected is valid
            parent = builder.block()
            parent.connect(self.out, out)
            parent.connect(self.in_connected, in_connected)
            parent.connect(self.in_default, in_default)
            parent.assign(self.in_is_connected, in_connected.is_connected())
            return self

    @deprecated("use generators and self.get(_.is_connected()) instead", stacklevel=2, category=FutureWarning)
    class VoltageSourceConnected(BaseConnectedGenerator[VoltageSource, VoltageSink, VoltageLink]):
        OUTPUT_TYPE = VoltageSource
        INPUTS_TYPE = VoltageSink

    @deprecated("use generators and self.get(_.is_connected()) instead", stacklevel=2, category=FutureWarning)
    class DigitalSourceConnected(BaseConnectedGenerator[DigitalSource, DigitalSink, DigitalLink]):
        OUTPUT_TYPE = DigitalSource
        INPUTS_TYPE = DigitalSink
