IR definition in protocol buffer format.

The proto build toolchain with pinned versions are specified in the `protobuild` optional dependency in the projectwide `pyproject.toml`.
Install with `pip install .[protobuild]`.

To rebuild protos, run in this directory:

```
python -m grpc_tools.protoc --proto_path=. --python_out=../edg --mypy_out=../edg edgir/*.proto edgrpc/*.proto
protol --in-place --python-out ../edg protoc --protoc-path "python -m grpc_tools.protoc" --proto-path=. edgir/*.proto edgrpc/*.proto
```
