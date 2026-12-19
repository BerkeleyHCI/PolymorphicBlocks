from typing_extensions import deprecated, override

from ..circuits import *


@deprecated(
    "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
)
class LeadFreeIndicator(Label, FootprintBlock):
    @override
    def contents(self) -> None:
        super().contents()
        self.footprint("U", "edg:Indicator_LeadFree", {}, value="LeadFree")


@deprecated(
    "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
)
class IdDots4(Label, FootprintBlock):
    @override
    def contents(self) -> None:
        super().contents()
        self.footprint("U", "edg:Indicator_IdDots_4", {}, value="IdDots4")


@deprecated(
    "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
)
class DuckLogo(Label, FootprintBlock):
    @override
    def contents(self) -> None:
        super().contents()
        self.footprint("U", "edg:Symbol_Duckling", {}, value="Duck")


@deprecated(
    "non-circuit footprints should be added in layout as non-schematic items", stacklevel=2, category=FutureWarning
)
class LemurLogo(Label, FootprintBlock):
    @override
    def contents(self) -> None:
        super().contents()
        self.footprint("U", "edg:Symbol_LemurSmall", {}, value="Lemur")
