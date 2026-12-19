import os
import inspect
import warnings
from contextlib import suppress
from typing import Type, Optional
from typing_extensions import deprecated

from . import edgir
from .core import Block, ScalaCompiler, CompiledDesign, CompiledDesignExportTransform
from .electronics_model.NetlistBackend import NetlistBackend  # imported separately b/c mypy confuses with the modules
from .electronics_model.SvgPcbBackend import SvgPcbBackend
from .electronics_model.RefdesRefinementPass import RefdesRefinementPass
from .electronics_model.BomBackend import GenerateBom


def compile_board(
    design: Type[Block],
    target_dir: Optional[str] = None,
    *,
    generate: bool = True,
    prettify_compiled_json: bool = True,
) -> CompiledDesign:
    """Compiles a board and writes the results into the target directory and purges old compiled artifacts.
    If target_dir is not specified, defaults to (design file dir)/(design class name).
    If generate is false, results are not written out.
    """
    if generate:
        if target_dir is None:
            designfile = inspect.getfile(design)
            target_dir = os.path.join(os.path.dirname(designfile), design.__name__)
        elif isinstance(target_dir, tuple):
            warnings.warn(
                "(target_dir, target_name) tuple is deprecated, use direct target path",
                FutureWarning,
                stacklevel=2,
            )
            target_dir = target_dir[0]
    else:
        if target_dir is not None:
            raise ValueError("target_dir cannot be specified if generate is False")

    if target_dir is not None:
        target_name = design.__name__
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
        assert os.path.isdir(target_dir), f"target_dir {target_dir} to compile_board must be directory"

        design_filename = os.path.join(target_dir, f"{target_name}.edg")
        netlist_filename_prefix = os.path.join(target_dir, f"{target_name}")
        bom_filename = os.path.join(target_dir, f"{target_name}.csv")
        svgpcb_filename = os.path.join(target_dir, f"{target_name}.svgpcb.js")
        compiled_json_filename = os.path.join(target_dir, f"{target_name}.compiled.json")

        with suppress(FileNotFoundError):
            os.remove(design_filename)
        for filename in os.listdir(target_dir):
            if filename.startswith(target_name) and filename.endswith(".net"):
                os.remove(os.path.join(target_dir, filename))
        with suppress(FileNotFoundError):
            os.remove(bom_filename)
        with suppress(FileNotFoundError):
            os.remove(svgpcb_filename)
        with suppress(FileNotFoundError):
            os.remove(compiled_json_filename)

    compiled = ScalaCompiler.compile(design, ignore_errors=True)
    compiled.append_values(RefdesRefinementPass().run(compiled))

    if target_dir is not None:  # always dump the proto even if there is an error
        with open(design_filename, "wb") as raw_file:
            raw_file.write(compiled.design.SerializeToString())

    if compiled.errors:
        from . import core

        raise core.ScalaCompilerInterface.CompilerCheckError(f"error during compilation:\n{compiled.errors_str()}")

    netlist_all = NetlistBackend().run(compiled)
    bom_all = GenerateBom().run(compiled)
    assert len(bom_all) == 1
    svgpcb_all = SvgPcbBackend().run(compiled)
    assert len(svgpcb_all) == 1
    compiled_json = CompiledDesignExportTransform(compiled).transform()

    if target_dir is not None:
        for path, netlist in netlist_all:
            path_str = edgir.local_path_to_str_list(path)
            if not path_str:
                net_filename = netlist_filename_prefix + ".net"
            else:
                net_filename = netlist_filename_prefix + "_" + "_".join(path_str) + ".net"

            with open(net_filename, "w", encoding="utf-8") as net_file:
                net_file.write(netlist)

        with open(bom_filename, "w", encoding="utf-8") as bom_file:
            bom_file.write(bom_all[0][1])

        if svgpcb_all:
            with open(svgpcb_filename, "w", encoding="utf-8") as svgpcb_file:
                svgpcb_file.write(svgpcb_all[0][1])

        with open(compiled_json_filename, "w", encoding="utf-8") as compiled_json_file:
            compiled_json_str = compiled_json.model_dump_json(indent=2, exclude_none=True)
            if prettify_compiled_json:
                compiled_json_str = CompiledDesignExportTransform.prettify_serialized_json(compiled_json_str)
            compiled_json_file.write(compiled_json_str)

    return compiled


@deprecated("use compile_board with no target_dir, defaults to design file directory", category=FutureWarning)
def compile_board_inplace(design: Type[Block], generate: bool = True) -> CompiledDesign:
    """Compiles a board and writes the results in a sub-directory
    where the module containing the top-level is located"""
    return compile_board(design, generate=generate)
