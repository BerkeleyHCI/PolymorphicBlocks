import unittest

from .JlcPart import JlcTableBase
from .JlcPptcFuse import JlcPptcFuse
from ...abstract_parts import TableFuse
from ...core import Range


class JlcPptcFuseTestCase(unittest.TestCase):
    def test_pptc_table(self) -> None:
        table = JlcPptcFuse._make_table()

        # first format
        elt = table.filter(lambda row: row[JlcTableBase.PART_NUMBER_COL] == "MF-MSMF110/16-2").first()
        self.assertEqual(elt[TableFuse.VOLTAGE_RATING], Range(0, 16))
        self.assertEqual(elt[TableFuse.TRIP_CURRENT], Range.exact(2.2))
        self.assertEqual(elt[TableFuse.HOLD_CURRENT], Range.exact(1.1))

        # second format
        elt = table.filter(lambda row: row[JlcTableBase.PART_NUMBER_COL] == "1206L110THYR").first()
        self.assertEqual(elt[TableFuse.VOLTAGE_RATING], Range(0, 8))
        self.assertEqual(elt[TableFuse.TRIP_CURRENT], Range.exact(2.2))
        self.assertEqual(elt[TableFuse.HOLD_CURRENT], Range.exact(1.1))
