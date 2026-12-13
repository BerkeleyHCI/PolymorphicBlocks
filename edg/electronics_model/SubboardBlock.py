import warnings
from typing import List, Tuple, Any
from typing_extensions import TypeVar, override

from ..core import *
from ..core.Core import Refable
from ..core.HdlUserExceptions import UnconnectableError
from .. import edgir
from .Categories import DiscreteComponent


@non_library
class HasSubboardBlockApi(Block):
    """Base class that provides the subboard construction API."""

    def __init__(self) -> None:
        super().__init__()
        self._external_blocks: List[Block] = []
        self._export_taps: List[Tuple[BasePort, BasePort]] = []
        self.fp_external_blocks = self.Parameter(ArrayStringExpr())  # names of all external blocks

    BlockType = TypeVar("BlockType", bound=Block)

    @override
    def Block(self, tpe: BlockType, *args: Any, external: bool = False, **kwargs: Any) -> BlockType:
        """Creates an internal Block.
        By default, these are internal (part of the sub-board), unless marked external (in which case
        it is placed in the containing board, eg for connectors).
        Connector-pairs should be marked external, but will resolve to an external-internal pair."""
        ret = super().Block(tpe, *args, **kwargs)
        if external:
            self._external_blocks.append(ret)
        return ret

    def export_tap(self, exterior_port: BasePort, internal_port: BasePort) -> None:
        """Connects an exterior port (on self) to an interior port (on an internal block)
        as a non-propagating connection which may coexist with other connections on the exterior port
        (but not the interior port).
        The interior port may not have parameters defined.
        This is used to tack a connector onto a port that already has electrical modeling from the internal blocks."""
        if exterior_port._block_parent() is not self:
            raise UnconnectableError("Exterior port must be on the block")
        internal_port_parent = internal_port._block_parent()
        if internal_port_parent is None or internal_port_parent._parent is not self:
            raise UnconnectableError("Internal port must be a block within this block")
        if exterior_port._type_of() != internal_port._type_of():
            raise UnconnectableError("Exported ports must be the same type")
        if not isinstance(internal_port_parent, ExportTappableBlock):
            warnings.warn(
                f"export_tap internal_port should be a port of an ExportTappableBlock, "
                "refactor the containing Block to inherit and conform to ExportTappableBlock",
                DeprecationWarning,
                stacklevel=2,
            )
        self._export_taps.append((exterior_port, internal_port))

    @override
    def _def_to_proto(self) -> edgir.HierarchyBlock:
        # create this assign after the block definition has run
        self.assign(self.fp_external_blocks, [self._name_of(block) for block in self._external_blocks])
        return super()._def_to_proto()

    @override
    def _populate_def_proto_hierarchy(self, pb: edgir.HierarchyBlock, ref_map: Refable.RefMapType) -> None:
        super()._populate_def_proto_hierarchy(pb, ref_map)

        for exterior_port, internal_port in self._export_taps:
            internal_port_name = "_".join(self._path_of(internal_port))
            constraint_pb = edgir.add_pair(pb.constraints, f"(export_tap){internal_port_name}")
            if isinstance(exterior_port, Vector):
                constraint_pb.exportedArray.exterior_port.ref.CopyFrom(ref_map[exterior_port])
                constraint_pb.exportedArray.internal_block_port.ref.CopyFrom(ref_map[internal_port])
                constraint_pb.exportedArray.tap = True
            else:
                constraint_pb.exported.exterior_port.ref.CopyFrom(ref_map[exterior_port])
                constraint_pb.exported.internal_block_port.ref.CopyFrom(ref_map[internal_port])
                constraint_pb.exported.tap = True


@non_library
class ExportTappableBlock(Block):
    """A Block that allows its ports to be used in export_tap(...) internal connections in containing Blocks.
    Its ports may also be used in connect(...) connections, if they are (structurally) parameter-less.
    This currently requires its ports to not have any assigned parameters.
    All export_tap(...) internal connections must be to ports on Blocks with this class."""

    @override
    def _collect_unassigned_port_params(self, container_port: BasePort, path: List[str]) -> List[List[str]]:
        # unlike the base Block one, this checks that all port params are unassigned to be export-tappable
        assigned: List[List[str]] = []

        if isinstance(container_port, Port):
            for port in container_port._ports:
                assigned.extend(self._collect_unassigned_port_params(port, path + [container_port._name_of(port)]))

            for param in container_port._parameters:
                if param in self._assigns or param.initializer is not None:
                    assigned.append(path + [container_port._name_of(param)])
        elif isinstance(container_port, Vector):
            if container_port._elts is not None:
                for name, elt in container_port._elts.items():
                    assigned.extend(self._collect_unassigned_port_params(elt, path + [name]))
        else:
            raise ValueError(f"unsupported port type {container_port}")

        return assigned


@non_library
class SubboardBlock(HasSubboardBlockApi, Block):
    """A block that is a sub-board, where all its blocks not marked external are part of a different board.
    Provides the export_tap construct to tack connectors onto ports without breaking modeling.

    IMPORTANT: pseudo-blocks like bridges and adapters are considered internal blocks and do not affect
    netlisting in the exterior board. In general, external blocks should only be connected via export-tap
    and not direct connections where they may generate pseudo-blocks that end up in the wrong board."""

    def __init__(self) -> None:
        super().__init__()
        self.fp_subboard = self.Metadata("A")  # dummy distinct value


@non_library
class WrapperSubboardBlock(SubboardBlock):
    """A wrapper block where the internal blocks are skipped for netlisting and used for modeling only.
    Useful for eg, dev boards that only generate a connector or socket but re-use modeling from the raw subcircuit."""

    def __init__(self) -> None:
        super().__init__()
        self.fp_subblocks_ignored = self.Metadata("B")  # dummy distinct value


@abstract_block
class SubboardConnectorPair(DiscreteComponent, HasSubboardBlockApi, Block):
    """A block meant for a connector pair, one in the exterior and one in the interior, of a SubboardBlock.
    When in a SubboardBlock scope and marked external, this inherits the parent and self board scope of its container,
    so inner Blocks marked external are part of the SubboardBlock's parent scope, while internal Blocks
    are part of the SubboardBlock's inner scope.

    Inner SubboardConnectorPairs marked external similarly inherit board scopes of its containing
    SubboardConnectorPair.

    Recommended convention, similar to SubboardBlock, is to directly export ports from the internal Block
    while export-tapping ports from the external Block. The external Block should be generated first
    for refdes ordering. This block's pin numbering should correspond to the external Block.

    These should not be instantiated outside a SubboardBlock or SubboardConnectorPair. Bad things can happen.
    """

    def __init__(self) -> None:
        super().__init__()
        self.fp_subboard_connector_pair = self.Metadata("C")  # dummy distinct value
