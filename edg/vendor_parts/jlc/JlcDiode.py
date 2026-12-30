from typing import *
import re

from typing_extensions import override

from ...abstract_parts import *

from .JlcPart import DescriptionParser, JlcTableSelector


class JlcBaseDiode:
    PACKAGE_FOOTPRINT_MAP = {
        "LL-34": "Diode_SMD:D_MiniMELF",
        "SOD-123": "Diode_SMD:D_SOD-123",
        "SOD-123F": "Diode_SMD:D_SOD-123",
        "SOD-323": "Diode_SMD:D_SOD-323",
        "DO-214AC(SMA)": "Diode_SMD:D_SMA",
        "SMA,DO-214AC": "Diode_SMD:D_SMA",
        "SMA(DO-214AC)": "Diode_SMD:D_SMA",
        "SMA": "Diode_SMD:D_SMA",
        "SMAF": "Diode_SMD:D_SMA",  # footprint compatible even if not the same package
        "SMB,DO-214AA": "Diode_SMD:D_SMB",
        "SMB": "Diode_SMD:D_SMB",
        "SMC,DO-214AB": "Diode_SMD:D_SMC",
        "SMC": "Diode_SMD:D_SMC",
    }


class JlcDiode(PartsTableSelectorFootprint, JlcTableSelector, JlcBaseDiode, TableDiode):
    DESCRIPTION_PARSERS: List[DescriptionParser] = [
        (
            re.compile(r"(\S+V) (\S+V)@\S+A (\S+A) .* Schottky Barrier Diodes \(SBD\).*"),
            lambda match: {
                TableDiode.VOLTAGE_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "V")),
                TableDiode.CURRENT_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "A")),
                TableDiode.FORWARD_VOLTAGE: Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "V")),
                TableDiode.REVERSE_RECOVERY: Range.zero_to_upper(500e-9),  # arbitrary <500ns
            },
        ),
        (
            re.compile(r"(\S+A) (?:Single )?\S+A@\S+V (\S+?V) (\S+V)@\S+A .* General Purpose.*"),
            lambda match: {
                TableDiode.VOLTAGE_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "V")),
                TableDiode.CURRENT_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "A")),
                TableDiode.FORWARD_VOLTAGE: Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "V")),
                TableDiode.REVERSE_RECOVERY: Range.all(),
            },
        ),
        (
            re.compile(
                r"(\S+V)@\S+A \S+A@\S+V (\S+s) (?:Single )?(\S+A) \S+ (\S+V) .* Diodes - Fast Recovery Rectifiers.*"
            ),
            lambda match: {
                TableDiode.VOLTAGE_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(4), "V")),
                TableDiode.CURRENT_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "A")),
                TableDiode.FORWARD_VOLTAGE: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "V")),
                TableDiode.REVERSE_RECOVERY: Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "s")),
            },
        ),
        (
            re.compile(r"(\S+V) .*\S+W (?:Single )?(\S+V)@\S+A (\S+s) (?:\S+A@\S+V )?(\S+A) .* Switching Diode.*"),
            lambda match: {
                TableDiode.VOLTAGE_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "V")),
                TableDiode.CURRENT_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(4), "A")),
                TableDiode.FORWARD_VOLTAGE: Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "V")),
                TableDiode.REVERSE_RECOVERY: Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "s")),
            },
        ),
    ]

    @classmethod
    @override
    def _make_table(cls) -> PartsTable:
        def parse_row(row: PartsTableRow) -> Optional[Dict[PartsTableColumn, Any]]:
            if row["Second Category"] not in [
                "Schottky Barrier Diodes (SBD)",
                "Diodes - General Purpose",
                "Diodes - Fast Recovery Rectifiers",
                "Switching Diode",
            ]:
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


class JlcZenerDiode(PartsTableSelectorFootprint, JlcTableSelector, JlcBaseDiode, TableZenerDiode):
    DESCRIPTION_PARSERS: List[DescriptionParser] = [
        (
            re.compile(r"\S+A@\S+V (±\S+%) \S+Ω (?:Single )?(\S+W) (\S+V).* Zener Diodes.*"),
            lambda match: {
                TableZenerDiode.ZENER_VOLTAGE: PartParserUtil.parse_abs_tolerance(
                    match.group(1), PartParserUtil.parse_value(match.group(3), "V"), "V"
                ),
                TableZenerDiode.POWER_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "W")),
            },
        ),
        (
            re.compile(r"\S+A@\S+V \S+Ω (?:Single )?(\S+V)~(\S+V) (\S+W) \S+V .* Zener Diodes.*"),
            lambda match: {
                TableZenerDiode.ZENER_VOLTAGE: Range(
                    PartParserUtil.parse_value(match.group(1), "V"), PartParserUtil.parse_value(match.group(2), "V")
                ),
                TableZenerDiode.POWER_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "W")),
            },
        ),
    ]

    @classmethod
    @override
    def _make_table(cls) -> PartsTable:
        def parse_row(row: PartsTableRow) -> Optional[Dict[PartsTableColumn, Any]]:
            if row["Second Category"] != "Zener Diodes":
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


class JlcTvsDiode(PartsTableSelectorFootprint, JlcTableSelector, JlcBaseDiode, TableTvsDiode):
    DESCRIPTION_PARSERS: List[DescriptionParser] = [
        (
            re.compile(r"(\S+A) (\S+V) \S+V (\S+V) (Bi-Directional|Unidirectional)? .* TVS .*"),
            lambda match: {
                TableTvsDiode.WORKING_VOLTAGE: (
                    Range.from_abs_tolerance(0, PartParserUtil.parse_value(match.group(3), "V"))
                    if match.group(4) == "Bi-Directional"
                    else Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "V"))
                ),
                TableTvsDiode.CLAMPING_VOLTAGE: (
                    Range.from_abs_tolerance(0, PartParserUtil.parse_value(match.group(2), "V"))
                    if match.group(4) == "Bi-Directional"
                    else Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "V"))
                ),
                TableTvsDiode.CURRENT_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "A")),
                TableTvsDiode.CAPACITANCE: Range.all(),  # worst case assumption when unlisted
            },
        ),
        (
            re.compile(r"\S+W \S+[nμ]A (\S+A) (\S+V) \S+V (\S+V) \S+V (Bi-Directional|Unidirectional)? .* TVS .*"),
            lambda match: {
                TableTvsDiode.WORKING_VOLTAGE: (
                    Range.from_abs_tolerance(0, PartParserUtil.parse_value(match.group(3), "V"))
                    if match.group(4) == "Bi-Directional"
                    else Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "V"))
                ),
                TableTvsDiode.CLAMPING_VOLTAGE: (
                    Range.from_abs_tolerance(0, PartParserUtil.parse_value(match.group(2), "V"))
                    if match.group(4) == "Bi-Directional"
                    else Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "V"))
                ),
                TableTvsDiode.CURRENT_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "A")),
                TableTvsDiode.CAPACITANCE: Range.all(),  # worst case assumption when unlisted
            },
        ),
        (
            re.compile(r"\S+W (\S+A) \S+[nμ]A (\S+V) \S+V (\S+V) \S+V (Bi-Directional|Unidirectional)? .* TVS .*"),
            lambda match: {
                TableTvsDiode.WORKING_VOLTAGE: (
                    Range.from_abs_tolerance(0, PartParserUtil.parse_value(match.group(3), "V"))
                    if match.group(4) == "Bi-Directional"
                    else Range.zero_to_upper(PartParserUtil.parse_value(match.group(3), "V"))
                ),
                TableTvsDiode.CLAMPING_VOLTAGE: (
                    Range.from_abs_tolerance(0, PartParserUtil.parse_value(match.group(2), "V"))
                    if match.group(4) == "Bi-Directional"
                    else Range.zero_to_upper(PartParserUtil.parse_value(match.group(2), "V"))
                ),
                TableTvsDiode.CURRENT_RATING: Range.zero_to_upper(PartParserUtil.parse_value(match.group(1), "A")),
                TableTvsDiode.CAPACITANCE: Range.all(),  # worst case assumption when unlisted
            },
        ),
    ]

    @classmethod
    @override
    def _make_table(cls) -> PartsTable:
        def parse_row(row: PartsTableRow) -> Optional[Dict[PartsTableColumn, Any]]:
            if row["Second Category"] != "TVS":
                return None
            footprint = cls.PACKAGE_FOOTPRINT_MAP.get(row[cls._PACKAGE_HEADER])
            if footprint is None:
                return None

            new_cols = cls.parse_full_description(row[cls.DESCRIPTION_COL], cls.DESCRIPTION_PARSERS)
            if new_cols is None:
                return None

            if new_cols[cls.CURRENT_RATING].upper < 0.1:  # likely misinterpreted leakage current as current rating
                return None
            if new_cols[cls.CLAMPING_VOLTAGE].upper < new_cols[cls.WORKING_VOLTAGE].upper:  # potentially reversed order
                return None

            new_cols[cls.KICAD_FOOTPRINT] = footprint
            new_cols.update(cls._parse_jlcpcb_common(row))
            return new_cols

        return cls._jlc_table().map_new_columns(parse_row)


lambda: JlcDiode(), JlcZenerDiode(), JlcTvsDiode()  # ensure class is instantiable (non-abstract)
