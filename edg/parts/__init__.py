from ..circuits import *

# A library of parts and application circuits around them,
# distinct from circuits composed of abstract parts and vendor parts libraries.
from .analog import *
from .connector import *
from .debug import *
from .display import *
from .human_interface import *
from .interface import *
from .logic import *
from .microcontroller import *
from .power import *
from .sensor import *

from .Labels import DuckLogo, LeadFreeIndicator, IdDots4, LemurLogo
from .TouchPad import FootprintTouchPad
from .Mechanicals import Outline_Pn1332
from .Mechanicals import MountingHole, MountingHole_M2_5, MountingHole_M3, MountingHole_M4, MountingHole_NoPad_M2_5

from .Jacdac import JacdacDataPort, JacdacPassivePort
from .Jacdac import JacdacEdgeConnector, JacdacDataInterface, JacdacRclamp0521p
from .Jacdac import JacdacMountingData1, JacdacMountingGnd2, JacdacMountingGnd4, JacdacMountingPwr3
from .Jacdac import JacdacDeviceTop

# compatibility shims
from typing_extensions import deprecated as __deprecated  # not to be exported
from ..abstract_parts import DeprecatedBlock


@__deprecated("renamed to JacdacRclamp0521p as a fudged model", stacklevel=2, category=FutureWarning)
class Rclamp0521p(JacdacRclamp0521p, DeprecatedBlock):
    pass
