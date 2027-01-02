from typing import *
import re

from typing_extensions import override

from ...abstract_parts import *

from .JlcPart import DescriptionParser, JlcTableSelector


class JlcPptcFuse(PartsTableSelectorFootprint, JlcTableSelector, TableFuse, PptcFuse):
    PACKAGE_FOOTPRINT_MAP = {
        "0402": "Resistor_SMD:R_0402_1005Metric",
        "0603": "Resistor_SMD:R_0603_1608Metric",
        "0805": "Resistor_SMD:R_0805_2012Metric",
        "1206": "Resistor_SMD:R_1206_3216Metric",
        "1210": "Resistor_SMD:R_1210_3225Metric",
        "1812": "Resistor_SMD:R_1812_4532Metric",
        "F0402": "Resistor_SMD:R_0402_1005Metric",
        "F0603": "Resistor_SMD:R_0603_1608Metric",
        "F0805": "Resistor_SMD:R_0805_2012Metric",
        "F1206": "Resistor_SMD:R_1206_3216Metric",
        "F1210": "Resistor_SMD:R_1210_3225Metric",
        "F1812": "Resistor_SMD:R_1812_4532Metric",
    }

    DESCRIPTION_PARSERS: List[DescriptionParser] = [
        (
            re.compile(r"(\S+V) (\S+A) \S+A (?:\S+℃ )?(\S+A) .* Resettable Fuses.*"),
            lambda match: {
                TableFuse.VOLTAGE_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "V")),
                TableFuse.HOLD_CURRENT: Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "A")),
                TableFuse.TRIP_CURRENT: Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "A")),
            },
        ),
    ]

    @classmethod
    @override
    def _make_table(cls) -> PartsTable:
        def parse_row(row: PartsTableRow) -> Optional[Dict[PartsTableColumn, Any]]:
            if not row["Second Category"] == "Resettable Fuses":
                return None
            footprint = cls.PACKAGE_FOOTPRINT_MAP.get(row[cls._PACKAGE_HEADER])
            if footprint is None:
                return None

            new_cols = cls.parse_full_description(row[cls.DESCRIPTION_COL], cls.DESCRIPTION_PARSERS)
            if new_cols is None:
                return None

            new_cols[cls.KICAD_FOOTPRINT] = footprint
            new_cols.update(cls._parse_jlcpcb_common(row))
            return new_cols

        return cls._jlc_table().map_new_columns(parse_row)


lambda: JlcPptcFuse()  # ensure class is instantiable (non-abstract)
