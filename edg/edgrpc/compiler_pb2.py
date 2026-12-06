"""Generated protocol buffer code."""

from google.protobuf import descriptor as _descriptor
from google.protobuf import descriptor_pool as _descriptor_pool
from google.protobuf import runtime_version as _runtime_version
from google.protobuf import symbol_database as _symbol_database
from google.protobuf.internal import builder as _builder

_runtime_version.ValidateProtobufRuntimeVersion(_runtime_version.Domain.PUBLIC, 5, 29, 0, "", "edgrpc/compiler.proto")
_sym_db = _symbol_database.Default()
from ..edgir import schema_pb2 as edgir_dot_schema__pb2
from ..edgir import ref_pb2 as edgir_dot_ref__pb2
from ..edgir import lit_pb2 as edgir_dot_lit__pb2
from ..edgrpc import hdl_pb2 as edgrpc_dot_hdl__pb2

DESCRIPTOR = _descriptor_pool.Default().AddSerializedFile(
    b'\n\x15edgrpc/compiler.proto\x12\x0fedgrpc.compiler\x1a\x12edgir/schema.proto\x1a\x0fedgir/ref.proto\x1a\x0fedgir/lit.proto\x1a\x10edgrpc/hdl.proto"^\n\x0bErrorRecord\x12"\n\x04path\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPath\x12\x0c\n\x04kind\x18\x02 \x01(\t\x12\x0c\n\x04name\x18\x03 \x01(\t\x12\x0f\n\x07details\x18\x04 \x01(\t"e\n\x0fCompilerRequest\x12$\n\x06design\x18\x02 \x01(\x0b2\x14.edgir.schema.Design\x12,\n\x0brefinements\x18\x03 \x01(\x0b2\x17.edgrpc.hdl.Refinements"\x94\x03\n\x0eCompilerResult\x12$\n\x06design\x18\x01 \x01(\x0b2\x14.edgir.schema.Design\x12,\n\x06errors\x18\x04 \x03(\x0b2\x1c.edgrpc.compiler.ErrorRecord\x12;\n\x0csolvedValues\x18\x02 \x03(\x0b2%.edgrpc.compiler.CompilerResult.Value\x12?\n\x0bconnections\x18\x03 \x03(\x0b2*.edgrpc.compiler.CompilerResult.Connection\x1aO\n\x05Value\x12"\n\x04path\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPath\x12"\n\x05value\x18\x02 \x01(\x0b2\x13.edgir.lit.ValueLit\x1a_\n\nConnection\x12(\n\nblock_port\x18\x01 \x01(\x0b2\x14.edgir.ref.LocalPath\x12\'\n\tlink_port\x18\x02 \x01(\x0b2\x14.edgir.ref.LocalPathb\x06proto3'
)
_globals = globals()
_builder.BuildMessageAndEnumDescriptors(DESCRIPTOR, _globals)
_builder.BuildTopDescriptorsAndMessages(DESCRIPTOR, "edgrpc.compiler_pb2", _globals)
if not _descriptor._USE_C_DESCRIPTORS:
    DESCRIPTOR._loaded_options = None
    _globals["_ERRORRECORD"]._serialized_start = 114
    _globals["_ERRORRECORD"]._serialized_end = 208
    _globals["_COMPILERREQUEST"]._serialized_start = 210
    _globals["_COMPILERREQUEST"]._serialized_end = 311
    _globals["_COMPILERRESULT"]._serialized_start = 314
    _globals["_COMPILERRESULT"]._serialized_end = 718
    _globals["_COMPILERRESULT_VALUE"]._serialized_start = 542
    _globals["_COMPILERRESULT_VALUE"]._serialized_end = 621
    _globals["_COMPILERRESULT_CONNECTION"]._serialized_start = 623
    _globals["_COMPILERRESULT_CONNECTION"]._serialized_end = 718
