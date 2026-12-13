from __future__ import annotations

import functools
from typing import *

from typing_extensions import override

from .. import edgir
from .Array import BaseVector, DerivedVector, Vector
from .Blocks import BaseBlock, Connection, BaseBlockMeta
from .Builder import builder
from .Core import non_library
from .HdlUserExceptions import UnconnectableError
from .Ports import Port, BasePort


class LinkMeta(BaseBlockMeta):
    def __new__(cls, *args: Any, **kwargs: Any) -> Any:
        new_cls = super().__new__(cls, *args, **kwargs)

        if "__init__" in new_cls.__dict__:
            orig_init = new_cls.__dict__["__init__"]

            def wrapped_init(self: Any, *args: Any, **kwargs: Any) -> None:
                builder_prev = builder.push_element(self)
                try:
                    orig_init(self, *args, **kwargs)
                finally:
                    builder.pop_to(builder_prev)

            new_cls.__init__ = functools.update_wrapper(wrapped_init, orig_init)

        return new_cls


@non_library
class Link(BaseBlock, metaclass=LinkMeta):
    def __init__(self) -> None:
        super().__init__()
        self.parent: Optional[Port] = None

    @override
    def _def_to_proto(self) -> edgir.Link:
        self._namer.resolve_names()
        ref_map = self._create_ref_map()

        pb = edgir.Link()
        self._populate_def_proto_block_base(pb)
        self._populate_def_proto_block_contents(pb, ref_map)
        self._populate_def_proto_description(pb, ref_map)
        # specifically ignore the port initializers

        # actually generate the links and connects
        delegated_connects = self._all_delegated_connects()
        for i, connect in enumerate(self._connects):
            if connect in delegated_connects:
                continue
            connect_names_opt = [self._namer.name(c) for c in self._all_connects_of(connect)]
            connect_names = [c for c in connect_names_opt if c is not None and not c.startswith("anon_")]
            if len(connect_names) > 1:
                raise UnconnectableError(f"Multiple names {connect_names} for connect")
            elif len(connect_names) == 1:
                name = connect_names[0]
            else:
                name = connect_names_opt[0]

            connect_elts = connect.make_connection()
            assert isinstance(connect_elts, Connection.ConnectedLink)

            link_path = edgir.localpath_concat(edgir.LocalPath(), name)
            edgir.add_pair(pb.links, name).lib_elem.target.name = connect_elts.link_type._static_def_name()

            assert not connect_elts.is_link_array
            assert not connect_elts.bridged_connects
            for idx, (self_port, link_port_path) in enumerate(connect_elts.link_connects):
                constraint_pb = edgir.add_pair(pb.constraints, f"(export){name}_{idx}")
                if isinstance(self_port, BaseVector):
                    assert isinstance(self_port, DerivedVector)
                    constraint_pb.exportedArray.exterior_port.map_extract.container.ref.CopyFrom(
                        ref_map[self_port.base]
                    )
                    constraint_pb.exportedArray.exterior_port.map_extract.path.steps.add().name = (
                        self_port.base._get_elt_sample()._name_of(self_port.target)
                    )
                    constraint_pb.exportedArray.internal_block_port.ref.CopyFrom(
                        edgir.localpath_concat(link_path, link_port_path)
                    )
                else:
                    constraint_pb.exported.exterior_port.ref.CopyFrom(ref_map[self_port])
                    constraint_pb.exported.internal_block_port.ref.CopyFrom(
                        edgir.localpath_concat(link_path, link_port_path)
                    )

        return pb

    @override
    def _elaborated_def_to_proto(self) -> edgir.Link:
        return cast(edgir.Link, super()._elaborated_def_to_proto())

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
