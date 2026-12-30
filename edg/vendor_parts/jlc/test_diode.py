import unittest

from .JlcPart import JlcTableBase
from .JlcDiode import JlcTvsDiode
from ...abstract_parts import TableTvsDiode
from ...core import Range


class JlcTvsTestCase(unittest.TestCase):
    def test_tvs_table(self) -> None:
        table = JlcTvsDiode._make_table()
        # bidirectional, first format
        elt = table.filter(lambda row: row[JlcTableBase.PART_NUMBER_COL] == "SMBJ6.5CA").first()
        self.assertEqual(elt[TableTvsDiode.WORKING_VOLTAGE], Range(-6.5, 6.5))
        self.assertEqual(elt[TableTvsDiode.CLAMPING_VOLTAGE], Range(-11.2, 11.2))
        self.assertEqual(elt[TableTvsDiode.CURRENT_RATING], Range(0, 53.6))
        self.assertEqual(elt[TableTvsDiode.CAPACITANCE], Range.all())

        # bidirectional, second format
        elt = table.filter(lambda row: row[JlcTableBase.PART_NUMBER_COL] == "SMBJ16CA").first()
        self.assertEqual(elt[TableTvsDiode.WORKING_VOLTAGE], Range(-16, 16))
        self.assertEqual(elt[TableTvsDiode.CLAMPING_VOLTAGE], Range(-26, 26))
        self.assertEqual(elt[TableTvsDiode.CURRENT_RATING], Range(0, 23.1))
        self.assertEqual(elt[TableTvsDiode.CAPACITANCE], Range.all())

        # bidirectional, third format
        elt = table.filter(lambda row: row[JlcTableBase.PART_NUMBER_COL] == "SMBJ6.8CA").first()
        self.assertEqual(elt[TableTvsDiode.WORKING_VOLTAGE], Range(-5.8, 5.8))
        self.assertEqual(elt[TableTvsDiode.CLAMPING_VOLTAGE], Range(-10.5, 10.5))
        self.assertEqual(elt[TableTvsDiode.CURRENT_RATING], Range(0, 58.1))
        self.assertEqual(elt[TableTvsDiode.CAPACITANCE], Range.all())

        # unidirectional, first format
        elt = table.filter(lambda row: row[JlcTableBase.PART_NUMBER_COL] == "SMAJ45A").first()
        self.assertEqual(elt[TableTvsDiode.WORKING_VOLTAGE], Range(0, 45))
        self.assertEqual(elt[TableTvsDiode.CLAMPING_VOLTAGE], Range(0, 72.7))
        self.assertEqual(elt[TableTvsDiode.CURRENT_RATING], Range(0, 5.5))
        self.assertEqual(elt[TableTvsDiode.CAPACITANCE], Range.all())

        self.assertEqual(len(table.filter(lambda row: row[JlcTableBase.LCSC_PART_HEADER] == "C2904854")), 0)
