import warnings
from typing_extensions import deprecated, override

from ..circuits import *


@deprecated(
    "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
)
class Outline_Pn1332(Mechanical, FootprintBlock):
    @override
    def contents(self) -> None:
        super().contents()
        self.footprint(
            "",
            "calisco:Outline_150mm_70mm_PNX-91432",
            {},
            mfr="Bud Industries",
            part="PN-1332-CMB",
            datasheet="http://www.budind.com/pdf/hbpn1332.pdf",
        )


@abstract_block
@deprecated(
    "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
)
class MountingHole(Mechanical, FootprintBlock):
    FOOTPRINT: str = ""
    VALUE: str = ""

    def __init__(self) -> None:
        super().__init__()
        self.pad = self.Port(Passive(), optional=True)

    @override
    def contents(self) -> None:
        super().contents()
        self.footprint("H", self.FOOTPRINT, {}, value=self.VALUE)


with warnings.catch_warnings():
    # suppress subclass deprecation warnings purely within the library
    warnings.simplefilter("ignore", FutureWarning)

    @deprecated(
        "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
    )
    class MountingHole_NoPad_M2_5(MountingHole):
        FOOTPRINT = "MountingHole:MountingHole_2.5mm"
        VALUE = "M2.5"

    @deprecated(
        "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
    )
    class MountingHole_M2_5(MountingHole):
        FOOTPRINT = "MountingHole:MountingHole_2.7mm_M2.5_Pad_Via"
        VALUE = "M2.5"

    @deprecated(
        "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
    )
    class MountingHole_M3(MountingHole):
        FOOTPRINT = "MountingHole:MountingHole_3.2mm_M3_Pad_Via"
        VALUE = "M3"

    @deprecated(
        "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
    )
    class MountingHole_M4(MountingHole):
        FOOTPRINT = "MountingHole:MountingHole_4.3mm_M4_Pad_Via"
        VALUE = "M4"
