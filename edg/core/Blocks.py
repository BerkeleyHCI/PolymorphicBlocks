from __future__ import annotations

import inspect
import itertools
import warnings
from abc import abstractmethod
from enum import Enum
from typing import *

from typing_extensions import override

from .. import edgir
from .Array import BaseVector, Vector
from .Binding import AssignBinding, NameBinding, ExternallyAssignedParamBinding
from .ConstraintExpr import ConstraintExpr, BoolExpr, ParamBinding, AssignExpr, StringExpr, BoolLike
from .Builder import builder
from .Core import (
    Refable,
    HasMetadata,
    non_library,
    EltPropertiesBase,
    SourceLocator,
    NamingContainer,
)
from .HdlUserExceptions import *
from .IdentityDict import IdentityDict
from .IdentitySet import IdentitySet
from .Ports import BasePort, Port

if TYPE_CHECKING:
    from .Link import Link


class BaseBlockMeta(type):
    """Adds a hook to set the post-init elaboration state"""

    @override
    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        block_context = builder._current_block()
        obj = super().__call__(*args, **kwargs)
        if isinstance(obj, BaseBlock):  # ignore block prototypes
            obj._block_context = block_context
        return obj


class Connection:
    """An incremental connection builder, that validates additional ports as they are added so
    the stack trace can provide the problematic statement."""

    @staticmethod
    def _baseport_leaf_type(port: BasePort) -> Port:
        if isinstance(port, Port):
            return port
        elif isinstance(port, BaseVector):
            return Connection._baseport_leaf_type(port._get_elt_sample())
        else:
            raise ValueError(f"Unknown BasePort subtype {port}")

    class ConnectedLink(NamedTuple):  # link-mediated connection (including bridged ports and inner links)
        link_type: Type[Link]
        is_link_array: bool
        bridged_connects: List[
            Tuple[BasePort, edgir.LocalPath]
        ]  # external / boundary port <> link port, invalid in links
        link_connects: List[Tuple[BasePort, edgir.LocalPath]]  # internal block port <> link port

    class Export(NamedTuple):  # direct export (1:1, single or vector)
        is_array: bool
        external_port: BasePort
        internal_port: BasePort

    def __init__(self, parent: BaseBlock, flatten: bool) -> None:
        self.parent = parent
        self.flatten = flatten  # vectors are treated as connected to the same link (instead of a link array)

        self.ports: List[BasePort] = []  # all connected ports

        # mutable state for links, initialized when a link is first inferred
        self.link_instance: Optional[Link] = None  # link instance, if connects have built up to be a link
        self.is_link_array = False
        self.link_connected_ports: IdentityDict[BasePort, List[BasePort]] = (
            IdentityDict()
        )  # link port -> [connected ports]
        self.bridged_ports: IdentityDict[BasePort, BasePort] = (
            IdentityDict()
        )  # external port -> internal port on bridge
        self.available_link_ports_by_type: Dict[Type[Port], List[BasePort]] = {}  # sorted by port order

    def _is_export(self) -> Optional[Tuple[BasePort, BasePort]]:  # returns (external, internal) ports if export
        if len(self.ports) != 2:  # two ports, check if it's an export
            return None
        port0 = self.ports[0]
        port1 = self.ports[1]
        if port0._type_of() != port1._type_of():
            return None
        if port0._block_parent() is self.parent and not port1._block_parent() is self.parent:
            return (port0, port1)
        elif port1._block_parent() is self.parent and not port0._block_parent() is self.parent:
            return (port1, port0)
        else:
            return None

    def add_ports(self, ports: Iterable[BasePort]) -> None:
        from .HierarchyBlock import Block
        from .Link import Link

        self.ports.extend(ports)
        if len(self.ports) < 1:
            return  # empty connection, doesn't exist

        port0 = self.ports[0]  # first port is special, eg to determine link type
        if len(self.ports) == 1:
            if not (self.flatten and isinstance(port0, BaseVector)):  # flatten can result in multiple connections
                return  # single element connection, can be a naming operation
        elif len(self.ports) == 2:
            is_export = self._is_export()
            if is_export:
                ext_port, int_port = is_export
                initializers = ext_port._get_initializers([])
                if initializers:
                    raise UnconnectableError(
                        f"Connected boundary port {self.parent._path_name_of(ext_port, debug=True)} may not have initializers, "
                        f"got {', '.join(['.'.join(path) + '=' + str(value) for _, path, value in initializers])}"
                    )
                return  # is an export, not a connection

        # otherwise, is a link-mediated connection
        if self.link_instance is None:  # if link not yet defined, create using the first port as authoritative
            ports_to_connect: Iterable[BasePort] = self.ports  # new link, need to allocate all ports
            # initialize mutable state
            link_type = self._baseport_leaf_type(port0).link_type
            link = self.link_instance = link_type()
            self.is_link_array = isinstance(port0, BaseVector) and not self.flatten
            assert not self.link_connected_ports
            assert not self.bridged_ports
            assert not self.available_link_ports_by_type
            for port in link._ports:
                self.available_link_ports_by_type.setdefault(type(self._baseport_leaf_type(port)), []).append(port)
        else:
            link = self.link_instance
            ports_to_connect = ports  # other ports previously allocated, only allocate new port

        for port in ports_to_connect:
            if isinstance(self.parent, Block):  # check if bridge is needed
                if port._block_parent() is self.parent:
                    if port._get_initializers([]):
                        raise UnconnectableError(
                            f"Connected boundary port {self.parent._path_name_of(port, debug=True)} may not have initializers"
                        )
                    if not isinstance(port, Port):
                        raise UnconnectableError(
                            f"Can't generate bridge for non-Port {self.parent._path_name_of(port, debug=True)}"
                        )

                    bridge = port._bridge()
                    if bridge is None:
                        raise UnconnectableError(f"No bridge for {self.parent._path_name_of(port, debug=True)}")
                    link_facing_port = self.bridged_ports[port] = bridge.inner_link
                else:
                    link_facing_port = port
            elif isinstance(self.parent, Link):  # links don't bridge, all ports are treated as internal
                if port._block_parent() is not self.parent:
                    raise UnconnectableError(
                        f"Port {self.parent._path_name_of(port, debug=True)} not in containing link"
                    )
                link_facing_port = port
            else:
                raise ValueError(f"unknown parent {self.parent}")

            if isinstance(link_facing_port, BaseVector):
                if not self.is_link_array and not self.flatten:
                    raise UnconnectableError(f"Can't connect array and non-array ports without flattening")

            # allocate the connection
            if self._baseport_leaf_type(link_facing_port).link_type is not type(link):
                raise UnconnectableError(
                    f"Can't connect {self.parent._path_name_of(port, debug=True)} to link of type {type(link)}"
                )
            port_type = type(self._baseport_leaf_type(link_facing_port))
            allocatable_link_ports = self.available_link_ports_by_type.get(port_type, None)
            if allocatable_link_ports is None:
                raise UnconnectableError(
                    f"No link port for {self.parent._path_name_of(port, debug=True)} of type {port_type}"
                )
            if not allocatable_link_ports:
                raise UnconnectableError(f"No remaining link ports to {self.parent._path_name_of(port, debug=True)}")

            allocated_link_port = allocatable_link_ports[0]
            if isinstance(allocated_link_port, BaseVector):  # array on link side, can connected multiple ports
                pass
            else:  # single port on link side, consumed
                assert allocated_link_port not in self.link_connected_ports
                allocatable_link_ports.pop(0)

            self.link_connected_ports.setdefault(allocated_link_port, []).append(port)

    def make_connection(self) -> Optional[Union[ConnectedLink, Export]]:
        if len(self.ports) < 1:
            return None  # empty connection, doesn't exist

        port0 = self.ports[0]
        if len(self.ports) == 1:
            if not (self.flatten and isinstance(port0, BaseVector)):
                return None

        is_export = self._is_export()
        if is_export:
            ext_port, int_port = is_export
            return Connection.Export(isinstance(ext_port, BaseVector), ext_port, int_port)

        bridged_connects: List[Tuple[BasePort, edgir.LocalPath]] = []
        link_connects: List[Tuple[BasePort, edgir.LocalPath]] = []
        assert self.link_instance is not None
        link_ref_map = self.link_instance._create_ref_map()
        for link_port, connected_ports in self.link_connected_ports.items():
            link_ref = link_ref_map[link_port]
            if isinstance(link_port, BaseVector):
                allocate_path = edgir.LocalPath()
                allocate_path.CopyFrom(link_ref)
                allocate_path.steps.append(edgir.LocalStep(allocate=""))
                link_ref = allocate_path
            for connected_port in connected_ports:
                bridged_port = self.bridged_ports.get(connected_port, None)
                if bridged_port is None:  # direct connection, no bridge
                    link_connects.append((connected_port, link_ref))
                else:  # bridge
                    bridged_connects.append((connected_port, link_ref))

        return Connection.ConnectedLink(type(self.link_instance), self.is_link_array, bridged_connects, link_connects)


class BlockElaborationState(Enum):
    pre_init = 1  # not sure if this is needed, doesn't actually get used
    init = 2
    contents = 4
    post_contents = 5
    generate = 6
    post_generate = 7


class DescriptionStringElts:
    @abstractmethod
    def set_elt_proto(self, pb: edgir.BlockLikeTypes, ref_map: Refable.RefMapType) -> None:
        raise NotImplementedError


class DescriptionString:
    def __init__(self, *elts: Union[str, DescriptionStringElts]):
        self.elts = elts

    def add_to_proto(self, pb: edgir.BlockLikeTypes, ref_map: Refable.RefMapType) -> None:
        for elt in self.elts:
            if isinstance(elt, DescriptionStringElts):
                elt.set_elt_proto(pb, ref_map)
            elif isinstance(elt, str):
                new_phrase = pb.description.add()
                new_phrase.text = elt

    class FormatUnits(DescriptionStringElts):
        ref: ConstraintExpr
        units: str

        def __init__(self, ref: ConstraintExpr, units: str):
            self.ref = ref
            self.units = units

        @override
        def set_elt_proto(self, pb: edgir.BlockLikeTypes, ref_map: Refable.RefMapType) -> None:
            new_phrase = pb.description.add()
            new_phrase.param.path.CopyFrom(ref_map[self.ref])
            new_phrase.param.unit = self.units


AbstractBlockProperty = EltPropertiesBase()


@non_library
class BaseBlock(HasMetadata, NamingContainer, metaclass=BaseBlockMeta):
    """Base block that has ports (IOs), parameters, and constraints between them."""

    @classmethod
    def is_abstract(cls) -> bool:
        return (cls, AbstractBlockProperty) in cls._elt_properties

    # __init__ should initialize the object with structural information (parameters, fields)
    # as well as optionally initialization (parameter defaults)
    def __init__(self) -> None:
        self._block_context: Optional["Refable"]  # set by metaclass, as lexical scope available pre-binding
        self._parent: Optional[Union[BaseBlock, Port]]  # refined from Optional[Refable] in base LibraryElement

        super().__init__()

        self._elaboration_state = BlockElaborationState.init

        self.description: Optional[DescriptionString] = (
            None  # additional string field to be displayed as part of the tooltip for blocks
        )

        self._parameters: List[ConstraintExpr] = []
        self._param_docs = IdentityDict[ConstraintExpr, str]()

        self._ports: List[BasePort] = []
        self._required_ports = IdentityDict[BasePort, Optional[BoolExpr]]()  # port -> precondition for required
        self._port_docs = IdentityDict[BasePort, str]()

        self._connects: List[Connection] = []
        self._connects_by_port = IdentityDict[BasePort, Connection]()  # port -> connection
        self._connect_delegateds = IdentityDict[
            Connection, List[Connection]
        ]()  # for net joins, joined connect -> prior connects
        self._constraints: List[ConstraintExpr] = []
        self._assigns = IdentityDict[ConstraintExpr, ConstraintExpr]()  # target -> assign constraint

        self._name = StringExpr()._bind(NameBinding(self))

    def _all_delegated_connects(self) -> IdentitySet[Connection]:
        """Returns all the prior connects that have been superseded by a joined connect"""
        return IdentitySet(*itertools.chain(*self._connect_delegateds.values()))

    def _all_connects_of(self, base: Connection) -> IdentitySet[Connection]:
        """Returns all connects (including prior / superseded connects) for a joined connect"""
        frontier = [base]
        delegated_connects = IdentitySet[Connection]()
        while frontier:
            cur = frontier.pop()
            if cur in delegated_connects:
                continue
            delegated_connects.add(cur)
            frontier.extend(self._connect_delegateds.get(cur, []))

        return delegated_connects

    def name(self) -> StringExpr:
        return self._name

    """Overload this method to define the contents of this block"""

    def contents(self) -> None:
        pass

    @override
    def _def_to_proto(self) -> edgir.BlockLikeTypes:
        raise NotImplementedError

    def _elaborated_def_to_proto(self) -> edgir.BlockLikeTypes:
        prev_element = builder.push_element(self)
        assert prev_element is None
        try:
            assert self._elaboration_state == BlockElaborationState.init
            self._elaboration_state = BlockElaborationState.contents
            self.contents()
            self._elaboration_state = BlockElaborationState.post_contents
        finally:
            builder.pop_to(prev_element)

        return self._def_to_proto()

    def _add_doc_metadata(self) -> None:
        """Adds docstrings to metadata"""
        metadata_dict: Dict[str, str] = {}
        if self.__doc__:
            metadata_dict[""] = inspect.cleandoc(self.__doc__)
        for param in self._parameters:
            if param in self._param_docs:
                metadata_dict[self._name_of(param)] = self._param_docs[param]
        for port in self._ports:
            if port in self._port_docs:
                metadata_dict[self._name_of(port)] = self._port_docs[port]
        self._docs = self.Metadata(metadata_dict)

    def _populate_def_proto_block_base(self, pb: edgir.BlockLikeTypes) -> None:
        """Populates the structural parts of a block proto: parameters, ports, superclasses"""
        assert (
            self._elaboration_state == BlockElaborationState.post_contents
            or self._elaboration_state == BlockElaborationState.post_generate
        )

        if self.is_abstract():
            assert isinstance(pb, edgir.HierarchyBlock)
            pb.is_abstract = True
            pb.is_mixin = False
            default_refinement_fn = self._elt_properties[(self.__class__, AbstractBlockProperty)]
            if default_refinement_fn is not None:
                default_refinement = default_refinement_fn()
                assert inspect.isclass(default_refinement), "default refinement must be a type"
                assert issubclass(default_refinement, self.__class__), "default refinement must be a subclass"
                pb.default_refinement.target.name = default_refinement._static_def_name()

        pb.self_class.target.name = self._get_def_name()

        direct_bases, indirect_bases = self._get_bases_of(BaseBlock)
        for cls in direct_bases:
            pb.superclasses.add().target.name = cls._static_def_name()
        for cls in indirect_bases:
            pb.super_superclasses.add().target.name = cls._static_def_name()

        for param in self._parameters:
            assert isinstance(param.binding, ParamBinding)
            param._populate_decl_proto(edgir.add_pair(pb.params, self._name_of(param)))

        for port in self._ports:
            port._populate_portlike_proto(edgir.add_pair(pb.ports, self._name_of(port)))

        ref_map = self._create_ref_map()
        for port in self._ports:
            if port in self._required_ports:
                if isinstance(port, Port):
                    connected_condition = port.is_connected()
                elif isinstance(port, Vector):
                    connected_condition = port.length() > 0
                else:
                    raise ValueError(f"unknown non-optional port type {port}")

                precondition = self._required_ports[port]
                if precondition is not None:
                    self._check_constraint(precondition)
                    connected_condition = precondition.implies(connected_condition)

                # add required constraints first
                # TODO move to port declaration time
                connected_condition._populate_expr_proto(
                    edgir.add_pair(pb.constraints, f"(reqd){self._name_of(port)}"), ref_map
                )

        self._add_doc_metadata()
        named_metadata = {self._name_of(metadata): metadata for metadata in self._metadata}
        self._populate_metadata(pb.meta, named_metadata, ref_map)

    def _collect_unassigned_params(self) -> List[List[str]]:
        """Walks through all params and checks that they have been assigned.
        TODO: return List[ConstraintExpr] when param names can be resolved."""
        if (self.__class__, AbstractBlockProperty) in self._elt_properties:
            return []  # abstract blocks do not need assigned parameters

        unassigned: List[List[str]] = []

        # TODO instead of filtering by binding, init should have assign record
        for param in self._parameters:
            if (
                param not in self._assigns
                and param.initializer is None
                and not isinstance(param.binding, ExternallyAssignedParamBinding)
            ):
                unassigned.append([self._name_of(param)])

        for port in self._ports:
            unassigned.extend(self._collect_unassigned_port_params(port, [self._name_of(port)]))

        return unassigned

    def _collect_unassigned_port_params(self, container_port: BasePort, path: List[str]) -> List[List[str]]:
        # collect unassigned port params, which are invalid for most blocks
        if container_port in self._connects_by_port:
            # TODO check for absence of assignments
            return []  # connected boundary ports inherit parameters

        unassigned: List[List[str]] = []

        if isinstance(container_port, Port):
            for port in container_port._ports:
                unassigned.extend(self._collect_unassigned_port_params(port, path + [container_port._name_of(port)]))

            for param in container_port._parameters:
                if param not in self._assigns and param.initializer is None:
                    unassigned.append(path + [container_port._name_of(param)])
        elif isinstance(container_port, Vector):
            if container_port._elts is not None:
                for name, elt in container_port._elts.items():
                    unassigned.extend(self._collect_unassigned_port_params(elt, path + [name]))
        else:
            raise ValueError(f"unsupported port type {container_port}")

        return unassigned

    def _check_params_assigned(self) -> None:
        unassigned = self._collect_unassigned_params()
        if unassigned:
            warnings.warn(
                f"{self.__class__.__name__} has unassigned params: {', '.join(['.'.join(path) for path in unassigned])}, "
                "this will become an error.",
                FutureWarning,
            )

    def _populate_def_proto_block_contents(self, pb: edgir.BlockLikeTypes, ref_map: Refable.RefMapType) -> None:
        """Populates the contents of a block proto: constraints"""
        assert (
            self._elaboration_state == BlockElaborationState.post_contents
            or self._elaboration_state == BlockElaborationState.post_generate
        )

        self._check_params_assigned()

        for i, constraint in enumerate(self._constraints):
            name = self._name_of(constraint)
            constraint._populate_expr_proto(edgir.add_pair(pb.constraints, name), ref_map)

    def _populate_def_proto_description(self, pb: edgir.BlockLikeTypes, ref_map: Refable.RefMapType) -> None:
        description = self.description
        assert description is None or isinstance(description, DescriptionString)
        if isinstance(description, DescriptionString):
            description.add_to_proto(pb, ref_map)

    @override
    def _build_ref_map(self, ref_map: Refable.RefMapType, prefix: edgir.LocalPath) -> None:
        super()._build_ref_map(ref_map, prefix)
        ref_map[self.name()] = edgir.localpath_concat(prefix, edgir.NAME)
        for param in self._parameters:
            param._build_ref_map(ref_map, edgir.localpath_concat(prefix, self._name_of(param)))
        for port in self._ports:
            port._build_ref_map(ref_map, edgir.localpath_concat(prefix, self._name_of(port)))

    def _bind_in_place(self, parent: Union[BaseBlock, Port]) -> None:
        self._parent = parent

    def _check_constraint(self, constraint: ConstraintExpr) -> None:
        from .Link import Link

        def check_subexpr(expr: Union[ConstraintExpr, BasePort]) -> None:  # TODO rewrite this whole method
            if isinstance(expr, ConstraintExpr) and isinstance(expr.binding, ParamBinding):
                expr_parent = expr.binding.parent
                expr_parent_parent = expr_parent._parent  # may be None for top-level
                if expr_parent is self or expr_parent_parent is self:
                    return  # ok, references own parameter or subblock's parameter

                if isinstance(expr_parent, BasePort):
                    expr_block_parent = expr_parent._block_parent()
                    assert expr_block_parent is not None
                    if expr_block_parent is self:
                        return  # ok, references own port's parameter
                    expr_block_parent_parent = expr_block_parent._parent
                    if expr_block_parent_parent is self:
                        return  # allow references to subblocks' ports' parameters
                elif isinstance(expr_parent, Link):
                    assert isinstance(expr_parent_parent, BasePort)
                    expr_port_parent = expr_parent_parent._block_parent()  # resolve to port's parent block
                    assert expr_port_parent is not None
                    if expr_port_parent is self:
                        return  # ok, references own port's link's parameter
                    expr_port_parent_parent = expr_port_parent._parent
                    if expr_port_parent_parent is self:
                        # TODO: deprecate this
                        return  # for now, allow subblocks port link parameter, until we can reference connection links

                raise UnreachableParameterError(
                    f"In {self}, constraint references unreachable parameter {expr}. "
                    "Only own parameters, or immediate contained blocks' parameters can be accessed."
                )
            elif isinstance(expr, BasePort):
                block_parent = cast(BaseBlock, expr._block_parent())
                assert block_parent is not None
                if not block_parent is self or block_parent._parent is self:
                    raise UnreachableParameterError(
                        f"In {self}, constraint references unreachable port {expr}. "
                        "Only own ports, or immediate contained blocks' ports can be accessed."
                    )

        for subexpr in constraint._get_exprs():
            check_subexpr(subexpr)

    def require(self, constraint: BoolLike, name: Optional[str] = None, *, _unchecked: bool = False) -> BoolExpr:
        constraint_typed = BoolExpr._to_expr_type(constraint)
        if isinstance(constraint_typed.binding, ParamBinding):
            # if this otherwise would return the raw parameter, wrap in an expression
            # otherwise, this may redefine the name of the parameter
            constraint_typed = constraint_typed == True

        if not isinstance(name, (str, type(None))):
            raise EdgTypeError(f"require(...) name", name, (str, None))

        if not _unchecked:  # allow breaking structural / abstraction rules, used in some unit tests
            self._check_constraint(constraint_typed)

        self._constraints.append(constraint_typed)
        self._namer.add_expected(constraint_typed, SourceLocator.from_caller(), default_prefix="anon_constr")

        if name:  # TODO unify naming API with everything else?
            self._namer.add_name(constraint_typed, name)

        return constraint_typed

    ConstrType = TypeVar("ConstrType")

    def assign(
        self,
        target: ConstraintExpr[ConstrType, Any],
        value: Union[ConstraintExpr[ConstrType, Any], ConstrType],
        name: Optional[str] = None,
    ) -> AssignExpr:
        if not isinstance(target, ConstraintExpr):
            raise EdgTypeError(f"assign(...) target", target, ConstraintExpr)
        if not isinstance(name, (str, type(None))):
            raise EdgTypeError(f"assign(...) name", name, (str, None))

        self._check_constraint(target)
        expr_value = target._to_expr_type(value)
        self._check_constraint(expr_value)

        constraint = AssignExpr()._bind(AssignBinding(target, expr_value))
        self._constraints.append(constraint)
        self._namer.add_expected(constraint, SourceLocator.from_caller(), default_prefix="anon_constr")

        if target in self._assigns:
            raise OverassignParameterError(self, target)
        self._assigns[target] = constraint

        if name:  # TODO unify naming API with everything else?
            self._namer.add_name(constraint, name)

        return constraint

    def _assign_initializer(
        self,
        target: ConstraintExpr[ConstrType, Any],
        value: Union[ConstraintExpr[ConstrType, Any], ConstrType],
        naming_elt: Union[BaseBlock, BasePort, ConstraintExpr],
        naming_postfix: List[str],
    ) -> None:
        """Adds an initializer assignment statement for the target parameter.
        Generates lazy naming from elt and postfix."""
        assign = self.assign(target, value)
        self._namer.add_name(assign, lambda: f"(init){'.'.join(self._path_of(naming_elt) + naming_postfix)}")

    T = TypeVar("T", bound=BasePort)

    def Port(self, tpe: T, *, optional: BoolLike = False, doc: Optional[str] = None) -> T:
        """Registers a port for this Block"""
        if self._elaboration_state != BlockElaborationState.init:
            raise BlockDefinitionError(
                type(self),
                "can't call Port(...) outside __init__",
                "call Port(...) inside __init__ only, and remember to call super().__init__()",
            )
        if not isinstance(tpe, BasePort):
            raise EdgTypeError(f"param to Port(...)", tpe, BasePort)

        elt = tpe._bind(self)
        self._ports.append(elt)
        self._namer.add_expected(elt, SourceLocator.from_caller())

        if isinstance(optional, bool):
            if not optional:
                self._required_ports[elt] = None
        elif isinstance(optional, BoolExpr):
            self._required_ports[elt] = ~optional
        else:
            raise EdgTypeError(f"optional flag to Port(...)", optional, (bool, BoolExpr))

        if doc is not None:
            self._port_docs[elt] = doc

        for param in elt._recursive_parameters():
            if param.initializer is not None:
                self._assign_initializer(param, param.initializer, param, [])

        return elt

    ConstraintType = TypeVar("ConstraintType", bound=ConstraintExpr)

    def Parameter(self, tpe: ConstraintType, *, doc: Optional[str] = None) -> ConstraintType:
        """Registers a parameter for this Block"""
        if self._elaboration_state != BlockElaborationState.init:
            raise BlockDefinitionError(
                type(self),
                "can't call Parameter(...) outside __init__",
                "call Parameter(...) inside __init__ only, and remember to call super().__init__()",
            )
        if not isinstance(tpe, ConstraintExpr):
            raise EdgTypeError(f"param to Parameter(...)", tpe, ConstraintExpr)

        elt = tpe._bind(ParamBinding(self))
        self._parameters.append(elt)
        self._namer.add_expected(elt, SourceLocator.from_caller())
        if elt.initializer is not None:
            self._assign_initializer(elt, elt.initializer, elt, [])

        if doc is not None:
            self._param_docs[elt] = doc

        return elt

    def connect(self, *connects: Union[BasePort, Connection], flatten: bool = False) -> Connection:
        for connect in connects:
            if not isinstance(connect, (BasePort, Connection)):
                raise EdgTypeError(f"param to connect(...)", connect, (BasePort, Connection))

        connects_ports = [connect for connect in connects if isinstance(connect, BasePort)]
        connects_connects = [connect for connect in connects if isinstance(connect, Connection)]

        connects_ports_new = []
        connects_ports_connects = []
        for port in connects_ports:
            port_connect = self._connects_by_port.get(port, None)
            if port_connect is None:
                connects_ports_new.append(port)
            else:
                connects_ports_connects.append(port_connect)

        existing_connects = connects_connects + connects_ports_connects
        if not existing_connects:
            connect = Connection(self, flatten)
            self._connects.append(connect)
            self._namer.add_expected(connect, SourceLocator.from_caller(), default_prefix="anon_link")
        else:  # append to (potentially multiple) existing connect
            connect = existing_connects[0]  # first one is authoritative
            connect_flattens = set([connect.flatten for connect in existing_connects])
            assert len(connect_flattens) == 1, "all existing connects must have same flatten"
            assert connect_flattens.pop() == flatten, "flatten must be equivalent to existing connect"

            for merge_connect in reversed(existing_connects[1:]):  # preserve order
                connect.add_ports(merge_connect.ports)
                for port in merge_connect.ports:
                    self._connects_by_port.update(port, connect)
                self._connect_delegateds.setdefault(connect, []).append(merge_connect)

        for port in connects_ports_new:
            if port._block_parent() is not self:
                enclosing_block = port._block_parent()
                assert enclosing_block is not None
                if enclosing_block._parent is not self:
                    raise UnconnectableError("Inaccessible port: must be own port or inner block port")
                if not (
                    port._parent is enclosing_block
                    or (isinstance(port._parent, Vector) and port._parent._parent is enclosing_block)
                ):
                    raise UnconnectableError("Inaccessible port: cannot connect inner ports on inner blocks")
            self._connects_by_port[port] = connect
        connect.add_ports(connects_ports_new)

        return connect

    def ref_to_proto(self) -> str:
        return self.__class__.__module__ + "." + self.__class__.__name__


@non_library
class BaseBlockDisallowedPortParamAssigns(BaseBlock):
    """Functional mixin that disallows port param assigns as a elaboration-time check."""

    @override
    def _collect_unassigned_port_params(self, container_port: BasePort, path: List[str]) -> List[List[str]]:
        return []

    @override
    def _populate_def_proto_block_contents(self, pb: edgir.BlockLikeTypes, ref_map: Refable.RefMapType) -> None:
        """Populates the contents of a block proto: constraints"""
        super()._populate_def_proto_block_contents(pb, ref_map)

        assigned: List[List[str]] = []
        for port in self._ports:
            assigned.extend(self._collect_assigned_port_params(port, [self._name_of(port)]))

        if assigned:
            warnings.warn(
                f"{self.__class__.__name__} has assigned port params (disallowed on Links and ExportTappable): {', '.join(['.'.join(path) for path in assigned])}, "
                "this will become an error.",
                FutureWarning,
            )

    def _collect_assigned_port_params(self, container_port: BasePort, path: List[str]) -> List[List[str]]:
        # unlike the base Block one, this checks that all port params are unassigned to be export-tappable
        assigned: List[List[str]] = []

        if isinstance(container_port, Port):
            for port in container_port._ports:
                assigned.extend(self._collect_assigned_port_params(port, path + [container_port._name_of(port)]))

            for param in container_port._parameters:
                if param in self._assigns or param.initializer is not None:
                    assigned.append(path + [container_port._name_of(param)])
        elif isinstance(container_port, Vector):
            if container_port._elts is not None:
                for name, elt in container_port._elts.items():
                    assigned.extend(self._collect_assigned_port_params(elt, path + [name]))
        else:
            raise ValueError(f"unsupported port type {container_port}")

        return assigned
