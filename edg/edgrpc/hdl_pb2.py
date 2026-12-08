"""Generated protocol buffer code."""

from google.protobuf import descriptor as _descriptor
from google.protobuf import descriptor_pool as _descriptor_pool
from google.protobuf import runtime_version as _runtime_version
from google.protobuf import symbol_database as _symbol_database
from google.protobuf.internal import builder as _builder

_runtime_version.ValidateProtobufRuntimeVersion(_runtime_version.Domain.PUBLIC, 5, 29, 0, "", "edgrpc/hdl.proto")
_sym_db = _symbol_database.Default()
from ..edgir import schema_pb2 as edgir_dot_schema__pb2
from ..edgir import ref_pb2 as edgir_dot_ref__pb2
from ..edgir import elem_pb2 as edgir_dot_elem__pb2
from ..edgir import lit_pb2 as edgir_dot_lit__pb2

DESCRIPTOR = _descriptor_pool.Default().AddSerializedFile(
    b'\n\x10edgrpc/hdl.proto\x12\nedgrpc.hdl\x1a\x12edgir/schema.proto\x1a\x0fedgir/ref.proto\x1a\x10edgir/elem.proto\x1a\x0fedgir/lit.proto"\xd1\x05\n\x0bRefinements\x124\n\nsubclasses\x18\x01 \x03(\x0b2 .edgrpc.hdl.Refinements.Subclass\x12-\n\x06values\x18\x02 \x03(\x0b2\x1d.edgrpc.hdl.Refinements.Value\x12A\n\x14packed_block_targets\x18\x03 \x03(\x0b2#.edgrpc.hdl.Refinements.PackedBlock\x1a\x8e\x01\n\x08Subclass\x12$\n\x04path\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPathH\x00\x12%\n\x03cls\x18\x02 \x01(\x0b2\x16.edgir.ref.LibraryPathH\x00\x12+\n\x0breplacement\x18\x03 \x01(\x0b2\x16.edgir.ref.LibraryPathB\x08\n\x06source\x1a\xb0\x02\n\x05Value\x12$\n\x04path\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPathH\x00\x12A\n\tcls_param\x18\x02 \x01(\x0b2,.edgrpc.hdl.Refinements.Value.ClassParamPathH\x00\x12#\n\x04expr\x18\x03 \x01(\x0b2\x13.edgir.lit.ValueLitH\x01\x12%\n\x05param\x18\x04 \x01(\x0b2\x14.edgir.ref.LocalPathH\x01\x1a_\n\x0eClassParamPath\x12#\n\x03cls\x18\x01 \x01(\x0b2\x16.edgir.ref.LibraryPath\x12(\n\nparam_path\x18\x02 \x01(\x0b2\x14.edgir.ref.LocalPathB\x08\n\x06sourceB\x07\n\x05value\x1aV\n\x0bPackedBlock\x12"\n\x04path\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPath\x12#\n\x03cls\x18\x02 \x01(\x0b2\x16.edgir.ref.LibraryPath"\x1a\n\nModuleName\x12\x0c\n\x04name\x18\x01 \x01(\t"8\n\rIndexResponse\x12\'\n\x07indexed\x18\x01 \x03(\x0b2\x16.edgir.ref.LibraryPath"9\n\x0eLibraryRequest\x12\'\n\x07element\x18\x02 \x01(\x0b2\x16.edgir.ref.LibraryPath"n\n\x0fLibraryResponse\x12-\n\x07element\x18\x01 \x01(\x0b2\x1c.edgir.schema.Library.NS.Val\x12,\n\x0brefinements\x18\x03 \x01(\x0b2\x17.edgrpc.hdl.Refinements"S\n\tExprValue\x12"\n\x04path\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPath\x12"\n\x05value\x18\x02 \x01(\x0b2\x13.edgir.lit.ValueLit"b\n\x10GeneratorRequest\x12\'\n\x07element\x18\x02 \x01(\x0b2\x16.edgir.ref.LibraryPath\x12%\n\x06values\x18\x04 \x03(\x0b2\x15.edgrpc.hdl.ExprValue"B\n\x11GeneratorResponse\x12-\n\tgenerated\x18\x01 \x01(\x0b2\x1a.edgir.elem.HierarchyBlock"\x97\x01\n\x11RefinementRequest\x12/\n\x0frefinement_pass\x18\x01 \x01(\x0b2\x16.edgir.ref.LibraryPath\x12$\n\x06design\x18\x02 \x01(\x0b2\x14.edgir.schema.Design\x12+\n\x0csolvedValues\x18\x03 \x03(\x0b2\x15.edgrpc.hdl.ExprValue">\n\x12RefinementResponse\x12(\n\tnewValues\x18\x01 \x03(\x0b2\x15.edgrpc.hdl.ExprValue"\xfc\x01\n\x0eBackendRequest\x12\'\n\x07backend\x18\x01 \x01(\x0b2\x16.edgir.ref.LibraryPath\x12$\n\x06design\x18\x02 \x01(\x0b2\x14.edgir.schema.Design\x12+\n\x0csolvedValues\x18\x03 \x03(\x0b2\x15.edgrpc.hdl.ExprValue\x12<\n\targuments\x18\x04 \x03(\x0b2).edgrpc.hdl.BackendRequest.ArgumentsEntry\x1a0\n\x0eArgumentsEntry\x12\x0b\n\x03key\x18\x01 \x01(\t\x12\r\n\x05value\x18\x02 \x01(\t:\x028\x01"\x8e\x01\n\x0fBackendResponse\x123\n\x07results\x18\x01 \x03(\x0b2".edgrpc.hdl.BackendResponse.Result\x1aF\n\x06Result\x12"\n\x04path\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPath\x12\x0e\n\x04text\x18\x02 \x01(\tH\x00B\x08\n\x06result"1\n\rErrorResponse\x12\r\n\x05error\x18\x01 \x01(\t\x12\x11\n\ttraceback\x18\x02 \x01(\t"\xc8\x02\n\nHdlRequest\x12.\n\x0cindex_module\x18\x01 \x01(\x0b2\x16.edgrpc.hdl.ModuleNameH\x00\x129\n\x13get_library_element\x18\x02 \x01(\x0b2\x1a.edgrpc.hdl.LibraryRequestH\x00\x12;\n\x13elaborate_generator\x18\x03 \x01(\x0b2\x1c.edgrpc.hdl.GeneratorRequestH\x00\x127\n\x0erun_refinement\x18\x05 \x01(\x0b2\x1d.edgrpc.hdl.RefinementRequestH\x00\x121\n\x0brun_backend\x18\x04 \x01(\x0b2\x1a.edgrpc.hdl.BackendRequestH\x00\x12\x1b\n\x11get_proto_version\x18Z \x01(\rH\x00B\t\n\x07request"\xfd\x02\n\x0bHdlResponse\x121\n\x0cindex_module\x18\x01 \x01(\x0b2\x19.edgrpc.hdl.IndexResponseH\x00\x12:\n\x13get_library_element\x18\x02 \x01(\x0b2\x1b.edgrpc.hdl.LibraryResponseH\x00\x12<\n\x13elaborate_generator\x18\x03 \x01(\x0b2\x1d.edgrpc.hdl.GeneratorResponseH\x00\x128\n\x0erun_refinement\x18\x05 \x01(\x0b2\x1e.edgrpc.hdl.RefinementResponseH\x00\x122\n\x0brun_backend\x18\x04 \x01(\x0b2\x1b.edgrpc.hdl.BackendResponseH\x00\x12\x1b\n\x11get_proto_version\x18Z \x01(\rH\x00\x12*\n\x05error\x18c \x01(\x0b2\x19.edgrpc.hdl.ErrorResponseH\x00B\n\n\x08responseb\x06proto3'
)
_globals = globals()
_builder.BuildMessageAndEnumDescriptors(DESCRIPTOR, _globals)
_builder.BuildTopDescriptorsAndMessages(DESCRIPTOR, "edgrpc.hdl_pb2", _globals)
if not _descriptor._USE_C_DESCRIPTORS:
    DESCRIPTOR._loaded_options = None
    _globals["_BACKENDREQUEST_ARGUMENTSENTRY"]._loaded_options = None
    _globals["_BACKENDREQUEST_ARGUMENTSENTRY"]._serialized_options = b"8\x01"
    _globals["_REFINEMENTS"]._serialized_start = 105
    _globals["_REFINEMENTS"]._serialized_end = 826
    _globals["_REFINEMENTS_SUBCLASS"]._serialized_start = 289
    _globals["_REFINEMENTS_SUBCLASS"]._serialized_end = 431
    _globals["_REFINEMENTS_VALUE"]._serialized_start = 434
    _globals["_REFINEMENTS_VALUE"]._serialized_end = 738
    _globals["_REFINEMENTS_VALUE_CLASSPARAMPATH"]._serialized_start = 624
    _globals["_REFINEMENTS_VALUE_CLASSPARAMPATH"]._serialized_end = 719
    _globals["_REFINEMENTS_PACKEDBLOCK"]._serialized_start = 740
    _globals["_REFINEMENTS_PACKEDBLOCK"]._serialized_end = 826
    _globals["_MODULENAME"]._serialized_start = 828
    _globals["_MODULENAME"]._serialized_end = 854
    _globals["_INDEXRESPONSE"]._serialized_start = 856
    _globals["_INDEXRESPONSE"]._serialized_end = 912
    _globals["_LIBRARYREQUEST"]._serialized_start = 914
    _globals["_LIBRARYREQUEST"]._serialized_end = 971
    _globals["_LIBRARYRESPONSE"]._serialized_start = 973
    _globals["_LIBRARYRESPONSE"]._serialized_end = 1083
    _globals["_EXPRVALUE"]._serialized_start = 1085
    _globals["_EXPRVALUE"]._serialized_end = 1168
    _globals["_GENERATORREQUEST"]._serialized_start = 1170
    _globals["_GENERATORREQUEST"]._serialized_end = 1268
    _globals["_GENERATORRESPONSE"]._serialized_start = 1270
    _globals["_GENERATORRESPONSE"]._serialized_end = 1336
    _globals["_REFINEMENTREQUEST"]._serialized_start = 1339
    _globals["_REFINEMENTREQUEST"]._serialized_end = 1490
    _globals["_REFINEMENTRESPONSE"]._serialized_start = 1492
    _globals["_REFINEMENTRESPONSE"]._serialized_end = 1554
    _globals["_BACKENDREQUEST"]._serialized_start = 1557
    _globals["_BACKENDREQUEST"]._serialized_end = 1809
    _globals["_BACKENDREQUEST_ARGUMENTSENTRY"]._serialized_start = 1761
    _globals["_BACKENDREQUEST_ARGUMENTSENTRY"]._serialized_end = 1809
    _globals["_BACKENDRESPONSE"]._serialized_start = 1812
    _globals["_BACKENDRESPONSE"]._serialized_end = 1954
    _globals["_BACKENDRESPONSE_RESULT"]._serialized_start = 1884
    _globals["_BACKENDRESPONSE_RESULT"]._serialized_end = 1954
    _globals["_ERRORRESPONSE"]._serialized_start = 1956
    _globals["_ERRORRESPONSE"]._serialized_end = 2005
    _globals["_HDLREQUEST"]._serialized_start = 2008
    _globals["_HDLREQUEST"]._serialized_end = 2336
    _globals["_HDLRESPONSE"]._serialized_start = 2339
    _globals["_HDLRESPONSE"]._serialized_end = 2720
