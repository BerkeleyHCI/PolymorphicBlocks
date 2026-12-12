import warnings
from typing import Tuple, Iterable, TypeVar, Mapping, Union, Optional, Any

from typing_extensions import override

from ..abstract_parts import *

PassiveConnectorSelfType = TypeVar("PassiveConnectorSelfType", bound="PassiveConnector")


@abstract_block
class PassiveConnector(DiscreteComponent, Block):
    """A base Block that is an elastic n-ported connector with passive type.
    Interface only, no implementation.

    Intended as an infrastructural block where a particular connector series is not fixed,
    but can be selected through the refinements system.
    An optional length argument can be specified, which forces total number of pins. This must be larger
    than the maximum pin index (but can be smaller, unassigned pins are NC).
    The allocated pin names correlate with the footprint pin, 1-indexed (per electronics convention).
    It is up to the instantiating layer to set the pinmap (or allow the user to set it by refinements)."""

    def __init__(self, length: IntLike = 0):
        super().__init__()
        self.pins = self.Port(Vector(Passive.empty()))
        self.actual_length = self.Parameter(IntExpr())

        self.length = self.ArgParameter(length)

    def connected(
        self: PassiveConnectorSelfType,
        pins: Mapping[Union[Iterable[str], str], Union[Passive, HasPassivePort]],
    ) -> PassiveConnectorSelfType:
        """Connects the given pins to this connector, and returns self to allow chaining.
        Similar API to pinning in footprint."""
        for pin_name, pin_port in pins.items():
            if isinstance(pin_port, HasPassivePort):
                passive_port: Passive = pin_port.net
            else:
                assert isinstance(pin_port, Passive), "connected pin must be Passive or HasPassivePort"
                passive_port = pin_port

            if isinstance(pin_name, str):
                pin_tuples: Tuple[str, ...] = (pin_name,)
            else:
                pin_tuples = tuple(iter(pin_name))
            for pin_tuple_elt in pin_tuples:
                builder.block().connect(passive_port, self.pins.request(pin_tuple_elt))
        return self


@abstract_block
class FootprintPassiveConnector(PassiveConnector, GeneratorBlock, FootprintBlock):
    """PassiveConnector that is a footprint and provides some base functionality for generation."""

    @override
    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        allowed_pins_value = getattr(cls, "allowed_pins", None)
        if allowed_pins_value is not None and not callable(allowed_pins_value):

            def allowed_pins_wrapper(cls: Any) -> Iterable[int]:
                return allowed_pins_value  # type: ignore

            warnings.warn(
                f"FootprintPassiveConnector.allowed_pins replaced with classmethod", DeprecationWarning, stacklevel=3
            )
            cls.allowed_pins = classmethod(allowed_pins_wrapper)  # type: ignore

    @override
    def contents(self) -> None:
        super().contents()
        self.generator_param(self.length, self.pins.requested())

    @classmethod
    def allowed_pins(cls) -> Iterable[int]:
        """Returns the allowed number of pins for this connector."""
        raise NotImplementedError  # can't be @abstractmethod since abstract blocks must be instantiable

    def part_footprint_mfr_name(self, length: int) -> Tuple[str, str, str]:
        """Returns the part footprint, manufacturer, and name given the number of pins (length).
        Implementing classes must implement this method."""
        raise NotImplementedError  # can't be @abstractmethod since abstract blocks must be instantiable

    def part_footprint_pnp_rot(self, length: int) -> Optional[float]:
        """Returns the pick and place rotation, passed into footprint."""
        return None

    def part_footprint_pnp_offset(self, length: int) -> Optional[Tuple[float, float]]:
        """Returns the pick and place offset, passed into footprint."""
        return None

    @override
    def generate(self) -> None:
        super().generate()
        max_pin_index = 0
        for pin in self.get(self.pins.requested()):
            self.pins.append_elt(Passive(), pin)
            assert pin != "0", "cannot have zero pin, explicit pin numbers through suggested_name are required"
            max_pin_index = max(max_pin_index, int(pin))
        length = self.get(self.length)
        if length == 0:
            length = max_pin_index

        self.assign(self.actual_length, length)
        self.require(
            max_pin_index <= self.actual_length, f"maximum pin index {max_pin_index} over requested length {length}"
        )
        # TODO ideally this is require, but we don't support set ops in the IR
        assert length in self.allowed_pins(), f"requested length {length} outside allowed length {self.allowed_pins()}"

        footprint, mfr, part = self.part_footprint_mfr_name(length)
        self.footprint(
            "J",
            footprint,
            {pin_name: pin_port for (pin_name, pin_port) in self.pins.items()},
            mfr,
            part,
            pnp_rot=self.part_footprint_pnp_rot(length),
            pnp_offset=self.part_footprint_pnp_offset(length),
        )
