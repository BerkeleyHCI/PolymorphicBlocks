import inspect
import os
from typing import Type
from edg import *


def run_test_board(design: Type[Block]) -> None:
    from edg import compile_board

    compile_board(design, prettify_compiled_json=False)  # prettification is expensive

    dirname = os.path.join(os.path.dirname(inspect.getfile(design)), design.__name__)
    ref_filenames = [f for f in os.listdir(dirname) if f.endswith(".ref")]

    net_filenames = [f for f in os.listdir(dirname) if f.startswith(design.__name__) and f.endswith(".net")]
    assert net_filenames, "no netlist files found"
    csv_filename = design.__name__ + ".csv"
    generated_filenames = net_filenames + [csv_filename]

    assert set(generated_filenames) == set(
        [f[:-4] for f in ref_filenames]
    ), f"reference files {ref_filenames} do not match generated files {generated_filenames}"

    for generated_filename in generated_filenames:
        with open(os.path.join(dirname, generated_filename), encoding="utf-8") as f:
            generated_netlist = f.read()

        with open(os.path.join(dirname, generated_filename + ".ref"), encoding="utf-8") as f:
            reference_netlist = f.read()

        assert generated_netlist == reference_netlist, (
            f"{generated_filename} differs from reference for {design.__name__}, "
            "if this is expected update the reference (examples/update_test_references.py)"
        )
