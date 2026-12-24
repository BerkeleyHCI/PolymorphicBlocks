import re
from typing import Optional, Dict, Any, List

from typing_extensions import override

from ...abstract_parts import *
from .JlcPart import DescriptionParser, JlcTableSelector


class JlcResistorArray(PartsTableSelectorFootprint, JlcTableSelector, TableResistorArray):
    SERIES_PACKAGE_FOOTPRINT_VOLTAGE_MAP = {
        ("4D03", "0603_x4"): ("Resistor_SMD:R_Array_Concave_4x0603", 50),  # 1206 overall size
        (
            "4D03",
            "RES-ARRAY-SMD",
        ): (
            "Resistor_SMD:R_Array_Concave_4x0603",
            50,
        ),  # same as above, but inconsistent footprint field
        ("4D02", "0402_x4"): ("Resistor_SMD:R_Array_Concave_4x0402", 50),  # 2x1mm overall size
        ("RC-M", "0402_x4"): ("Resistor_SMD:R_Array_Convex_4x0402", 50),  # 2x1mm overall size
    }

    DESCRIPTION_PARSERS: List[DescriptionParser] = [
        (
            re.compile(r"(\S+) (±\S+%) \S+ (\S+Ω) (\S+W) ±\S+ \S+ Resistor Networks & Arrays.*"),
            lambda match: {
                TableResistorArray.RESISTANCE: PartParserUtil.parse_abs_tolerance(
                    match.group(2), PartParserUtil.parse_value(match.group(3), "Ω"), "Ω"
                ),
                TableResistorArray.POWER_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(4), "W")),
                TableResistorArray.COUNT: int(match.group(1)),
            },
        ),
    ]

    @classmethod
    @override
    def _make_table(cls) -> PartsTable:
        def parse_row(row: PartsTableRow) -> Optional[Dict[PartsTableColumn, Any]]:
            if row["Second Category"] != "Resistor Networks & Arrays":
                return None

            footprint = None
            max_voltage = 0
            for (series, package), (map_footprint, map_max_voltage) in cls.SERIES_PACKAGE_FOOTPRINT_VOLTAGE_MAP.items():
                if row[cls.PART_NUMBER_COL].startswith(series) and row[cls._PACKAGE_HEADER] == package:
                    assert footprint is None, f"multiple footprint rules match {row[cls.PART_NUMBER_COL]}"
                    footprint = map_footprint
                    max_voltage = map_max_voltage
            if footprint is None:
                return None

            new_cols = cls.parse_full_description(row[cls.DESCRIPTION_COL], cls.DESCRIPTION_PARSERS)
            if new_cols is None:
                return None
            new_cols[cls.VOLTAGE_RATING] = Range(-max_voltage, max_voltage)

            new_cols[cls.KICAD_FOOTPRINT] = footprint
            new_cols.update(cls._parse_jlcpcb_common(row))
            return new_cols

        return cls._jlc_table().map_new_columns(parse_row)


lambda: JlcResistorArray()  # ensure class is instantiable (non-abstract)
