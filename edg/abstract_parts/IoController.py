from functools import cached_property
from itertools import chain
from typing import List, Dict, Tuple, Type, Optional, Any, Union, Callable, Mapping, Iterable
from typing_extensions import deprecated, override

from ..electronics_interfaces import *
from .PinMappable import AllocatedResource, PinMappable, PinMapUtil


@non_library
@abstract_block
class BaseIoController(PinMappable, Block):
    """An abstract IO controller block, that takes power input and provides a grab-bag of common IOs.
    A base interface for microcontrollers and microcontroller-like devices (eg, FPGAs).
    Pin assignments are handled via refinements and can be assigned to pins' allocated names.

    This should not be instantiated as a generic block."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

        self.gpio = self.Port(Vector(DigitalBidir.empty()), optional=True, doc="Microcontroller digital GPIO pins")
        self.adc = self.Port(Vector(AnalogSink.empty()), optional=True, doc="Microcontroller analog input pins")

        self.spi = self.Port(
            Vector(SpiController.empty()),
            optional=True,
            doc="Microcontroller SPI controllers, each element is an independent SPI controller",
        )
        self.i2c = self.Port(
            Vector(I2cController.empty()),
            optional=True,
            doc="Microcontroller I2C controllers, each element is an independent I2C controller",
        )
        self.uart = self.Port(Vector(UartPort.empty()), optional=True, doc="Microcontroller UARTs")

        # USB should be a mixin, but because it's probably common, it's in base until mixins have GUI support
        self.usb = self.Port(Vector(UsbDevicePort.empty()), optional=True, doc="Microcontroller USB device ports")

        self.io_current_draw = self.Parameter(RangeExpr())  # total current draw for all leaf-level IO sinks

        self._io_ports: List[BasePort] = [  # ordered by assignment order, most restrictive should be first
            self.adc,
            self.spi,
            self.i2c,
            self.uart,
            self.usb,
            self.gpio,
        ]

    @cached_property
    @deprecated(
        "can is now a mixin, use .with_mixin(IoControllerCan()).can instead", stacklevel=2, category=FutureWarning
    )
    def can(self) -> Vector[CanControllerPort]:
        # automatically materialize some mixins on abstract classes, only if this is IoController
        if self.__class__ is IoController:
            from .IoControllerInterfaceMixins import IoControllerCan

            return self.with_mixin(IoControllerCan()).can
        else:
            raise AttributeError("can")

    def _type_of_io(self, io_port: BasePort) -> Type[Port]:
        if isinstance(io_port, Vector):
            return io_port.elt_type()
        elif isinstance(io_port, Port):
            return type(io_port)
        else:
            raise NotImplementedError(f"unknown port type {io_port}")

    @deprecated("use _export_ios_inner", category=FutureWarning)
    def _export_ios_from(self, inner: "BaseIoController", excludes: List[BasePort] = []) -> None:
        """Exports all the IO ports from an inner BaseIoController to this block's IO ports.
        Optional exclude list, for example if a more complex connection is needed."""
        assert isinstance(inner, BaseIoController), "can only export from inner block of type BaseIoController"
        self_ios_by_type = {self._type_of_io(io_port): io_port for io_port in self._io_ports}
        exclude_set = IdentitySet(*excludes)
        for inner_io in inner._io_ports:
            if inner_io in exclude_set:
                continue
            inner_io_type = self._type_of_io(inner_io)
            assert inner_io_type in self_ios_by_type, f"outer missing IO of type {inner_io_type}"
            self.connect(self_ios_by_type[inner_io_type], inner_io)
        self.assign(self.io_current_draw, inner.io_current_draw)

    ExportPortTransform = Callable[[BasePort, Optional[str]], Optional[BasePort]]

    def _export_ios_inner(
        self, inner: "BaseIoController", transforms: Dict[Type[BasePort], ExportPortTransform] = {}
    ) -> ArrayStringExpr:
        """Exports all IOs from some inner BaseIoController.
        This must be called in contents() or generate(), after IOs have been defined.

        Optionally specify a transform function, by port type, on IOs.
        This function takes the outer IO port and assignment name (if specified) and returns the transformed IO port.
        For example, this can be used add resistors inline to USB ports.
        If returned (transformed) port is None, the connection is discarded (though connections can be made
        within the transform function as a side effect).
        Otherwise, the returned port is connected to the inner port.
        If this function is used, this must be a GeneratorBlock and the transformed port requested()s and
        device pin_assigns must be generator params.

        Returns the filtered pin assigns, to pass into the inner block's pin assign.

        In most cases, use _wrap_inner which provides all the wrapping functionality, though
        this may be useful where other logic needs to happen with parameters.
        """
        from ..core.Blocks import BlockElaborationState

        assert self._elaboration_state in (
            BlockElaborationState.contents,
            BlockElaborationState.generate,
        ), "can only run in contents() or generate()"

        if transforms:
            assert isinstance(self, GeneratorBlock), "transforms require a GeneratorBlock to work"
            assert self._elaboration_state in (BlockElaborationState.generate,), "transforms can only run in generate()"

            assigns_dict: Optional[Dict[str, str]] = {}
            assert assigns_dict is not None
            for assign in self.get(self.pin_assigns):
                key, value = assign.split("=")
                assigns_dict[key] = value
        else:
            assigns_dict = None

        def connect_port_transformed(self_io: BasePort, inner_io: Callable[[], BasePort], name: str) -> None:
            assert transform_fn is not None and assigns_dict is not None
            assign = assigns_dict.get(name, None)
            transform_result = transform_fn(self_io, assign)
            if transform_result is not None:
                self.connect(transform_result, inner_io())
            else:
                if assign is not None:
                    del assigns_dict[name]

        inner_ios_by_type = {self._type_of_io(io_port): io_port for io_port in inner._io_ports}
        for self_io in self._io_ports:
            self_io_type = self._type_of_io(self_io)
            assert self_io_type in inner_ios_by_type, f"inner missing IO of type {self_io_type}"
            inner_io = inner_ios_by_type[self_io_type]

            transform_fn = transforms.get(self_io_type, None)

            if isinstance(self_io, Vector):
                assert isinstance(inner_io, Vector)
                if transform_fn is None:
                    # TODO: this eats up the entire inner_io, requiring a hack to add additional items to inner_io
                    # using inner_io.request_vector is not yet supported
                    self.connect(self_io, inner_io)
                else:
                    assert isinstance(self, GeneratorBlock)
                    self_io.defined()
                    for io_requested in self.get(self_io.requested()):
                        self_io_elt = self_io.append_elt(self_io.elt_type().empty(), io_requested)
                        connect_port_transformed(self_io_elt, lambda: inner_io.request(io_requested), io_requested)
            elif isinstance(inner_io, Port):
                if transform_fn is None:
                    self.connect(self_io, inner_io)
                else:
                    connect_port_transformed(self_io, lambda: inner_io, self._path_name_of(self_io))
            else:
                raise NotImplementedError(f"unknown port type {self_io}")

        if assigns_dict is not None:
            filtered_assigns = [f"{key}={value}" for key, value in assigns_dict.items()]
            return ArrayStringExpr._to_expr_type(filtered_assigns)
        else:
            return self.pin_assigns

    def _wrap_inner(
        self, inner: "BaseIoController", transforms: Dict[Type[BasePort], ExportPortTransform] = {}
    ) -> None:
        """Wraps an inner BaseIoController, a wrapper around _export_ios_inner as well as any parameters
        that needs to be assigned inward or outward."""
        inner_pin_assigns = self._export_ios_inner(inner, transforms)
        self.assign(inner.pin_assigns, inner_pin_assigns)
        self.assign(self.actual_pin_assigns, inner.actual_pin_assigns)
        self.assign(self.io_current_draw, inner.io_current_draw)

    def _generator_param_all_ios(self) -> None:
        """Declares all BaseIoController IOs as generator params.
        This must be a GeneratorBlock."""
        assert isinstance(self, GeneratorBlock)
        for io_port in self._io_ports:
            if isinstance(io_port, Vector):
                self.generator_param(io_port.requested())
            elif isinstance(io_port, Port):
                self.generator_param(io_port.is_connected())
            else:
                raise NotImplementedError(f"unknown port type {io_port}")

    @staticmethod
    def _instantiate_from(
        ios: List[BasePort], allocations: List[AllocatedResource]
    ) -> Tuple[Dict[str, Union[Passive, HasPassivePort]], RangeExpr]:
        """Given a mapping of port types to IO ports and allocated resources from PinMapUtil,
        instantiate vector elements (if a vector) or init the port model (if a port)
        for the allocated resources using their data model and return the pin mapping."""
        ios_by_type = {io.elt_type() if isinstance(io, Vector) else type(io): io for io in ios}
        pinmap: Dict[str, Union[Passive, HasPassivePort]] = {}

        ports_assigned = IdentitySet[Port]()
        io_current_draw_builder = RangeExpr._to_expr_type(RangeExpr.ZERO)

        for io in ios:
            if isinstance(io, Vector):
                io.defined()  # mark all vectors as defined - even if they will be empty

        for allocation in allocations:
            io = ios_by_type[type(allocation.port_model)]

            if isinstance(io, Vector):
                io_port = io.append_elt(allocation.port_model, allocation.name)
            elif isinstance(io, Port):
                io_port = io
                assert io not in ports_assigned, f"double assignment to {io}"
                ports_assigned.add(io)
                io.init_from(allocation.port_model)
            else:
                raise NotImplementedError(f"unknown port type {io}")

            if isinstance(io_port, DigitalBidir):
                io_current_draw_builder = io_current_draw_builder + (
                    io_port.link().current_draw.lower().min(0),
                    io_port.link().current_draw.upper().max(0),
                )
            elif isinstance(io_port, AnalogSink):
                pass  # assumed no current draw into a sink
            elif isinstance(io_port, TouchDriver):
                pass  # assumed no current draw
            elif isinstance(io_port, AnalogSource):
                io_current_draw_builder = io_current_draw_builder + (
                    io_port.link().current_draw.lower().min(0),
                    io_port.link().current_draw.upper().max(0),
                )
            # TODO: recurse into bundles, really needs a more unified way of handling current draw

            if isinstance(allocation.pin, str):
                assert isinstance(io_port, (CircuitPort, Passive, HasPassivePort))
                pinmap[allocation.pin] = io_port  # type: ignore
            elif allocation.pin is None:
                assert isinstance(io_port, (CircuitPort, Passive, HasPassivePort))  # otherwise discarded
            elif isinstance(allocation.pin, dict):
                for subport_name, (pin_name, pin_resource) in allocation.pin.items():
                    subport = getattr(io_port, subport_name)
                    assert isinstance(
                        subport, (CircuitPort, Passive, HasPassivePort)
                    ), f"bad sub-port {pin_name} {subport}"
                    pinmap[pin_name] = subport  # type: ignore
            else:
                raise NotImplementedError(f"unknown allocation pin type {allocation.pin}")

        return (pinmap, io_current_draw_builder)


@non_library
class BaseIoControllerPinmapGenerator(BaseIoController, GeneratorBlock):
    """BaseIoController with generator code to set pin mappings"""

    @override
    def contents(self) -> None:
        super().contents()
        self.generator_param(self.pin_assigns)
        self._generator_param_all_ios()  # defined in contents() so subclass __init__ can define additional _io_ports

    def _system_pinmap(self) -> Mapping[Union[Iterable[str], str], Union[Passive, HasPassivePort]]:
        """Implement me. Defines the fixed pin mappings from pin number to port."""
        raise NotImplementedError

    def _io_pinmap(self) -> PinMapUtil:
        """Implement me. Defines the assignable IO pinmaps."""
        raise NotImplementedError

    def _make_pinning(self) -> Mapping[Union[Iterable[str], str], Union[Passive, HasPassivePort]]:
        allocation_list = []
        for io_port in self._io_ports:
            if isinstance(io_port, Vector):  # derive Vector connections from requested
                allocation_list.append((io_port.elt_type(), self.get(io_port.requested())))
            elif isinstance(io_port, Port):  # derive Port connections from is_connected
                if self.get(io_port.is_connected()):
                    requested = [self._name_of(io_port)]  # generate requested name from port name if connected
                else:
                    requested = []
                allocation_list.append((type(io_port), requested))
            else:
                raise NotImplementedError(f"unknown port type {io_port}")

        allocated = self._io_pinmap().allocate(allocation_list, self.get(self.pin_assigns))
        self.generator_set_allocation(allocated)
        io_pins, current_draw = self._instantiate_from(self._io_ports, allocated)
        self.assign(self.io_current_draw, current_draw)

        return dict(chain(self._system_pinmap().items(), io_pins.items()))


def makeIdealIoController() -> Type[Block]:  # needed to avoid circular import
    from .IdealIoController import IdealIoController

    return IdealIoController


@abstract_block_default(makeIdealIoController)
class IoController(ProgrammableController, BaseIoController):
    """Structural abstract base class for a programmable controller chip (including microcontrollers that take firmware,
    and FPGAs that take gateware).

    This provides the model of a grab bag of IOs on its structural interface, and supports common peripherals as
    Vectors of GPIO, ADC, I2C, and SPI. The pin_assigns argument can be used to specify how to map Vector elements
    to physical (by footprint pin number) or logical pins (by pin name).
    Less common peripheral types like CAN and DAC can be added with mixins.

    This defines a power input port that powers the device, though the IoControllerPowerOut mixin can be used
    for a controller that provides power (like USB-powered dev boards).

    This block typically generates a programming connector internally, specifics varying by device.
    This may be an abstract connector block, to allow refinements.
    The connector includes the most common connections supported by the connector, for example SWD also includes
    power, ground, and reset.

    Alternatively, connecting the programming port (`prog_*`), where supported, disables internal programming
    connector generation.
    This programming port is the minimal set needed to program the device, and commonly does not include reset,
    which may be connected separately with the Resettable mixin.
    This is for atypical programming connections, for example using additional pins of the programming connector,
    or omitting default connected pins.
    For typical connections, use the internally generated programming connector, optionally with refinements.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)

        self.gnd = self.Port(Ground.empty(), [Common], optional=True)
        self.pwr = self.Port(VoltageSink.empty(), [Power], optional=True)

    @override
    def contents(self) -> None:
        super().contents()
        # self-powered microcontrollers (like USB dev boards) can be used without GND
        # for instance with keyswitches connected to only GPIO
        self.require(
            self.pwr.is_connected().implies(self.gnd.is_connected()),
            "gnd must be connected if pwr connected",
        )


@non_library
class IoControllerPowerRequired(IoController):
    """IO controller with required power pins."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.require(self.gnd.is_connected())
        self.require(self.pwr.is_connected())
