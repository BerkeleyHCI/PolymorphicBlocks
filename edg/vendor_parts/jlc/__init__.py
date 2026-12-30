from .JlcPart import JlcPart
from .JlcBlackbox import KiCadJlcBlackbox

from .JlcResistor import JlcResistor
from .JlcResistorArray import JlcResistorArray
from .JlcCapacitor import JlcCapacitor
from .JlcElectrolyticCapacitor import JlcAluminumCapacitor
from .JlcInductor import JlcInductor
from .JlcFerriteBead import JlcFerriteBead

from .JlcLed import JlcLed
from .JlcDiode import JlcDiode, JlcZenerDiode, JlcTvsDiode
from .JlcBjt import JlcBjt
from .JlcFet import JlcFet, JlcSwitchFet

from .JlcCrystal import JlcCrystal
from .JlcSwitches import JlcSwitch, Skrtlae010
from .JlcPptcFuse import JlcPptcFuse
from .JlcAntenna import JlcAntenna

from .JlcOscillator import Sg8101

# compatibility shims
from typing_extensions import deprecated as __deprecated  # not to be exported
from ...abstract_parts import DeprecatedBlock


@__deprecated("renamed to Sg8101", stacklevel=2, category=FutureWarning)
class JlcOscillator(Sg8101, DeprecatedBlock):
    pass
