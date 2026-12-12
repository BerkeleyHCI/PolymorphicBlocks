import re
from typing import Optional, Dict, Any, List
from typing_extensions import override

from ...abstract_parts import *
from .JlcPart import JlcTableSelector, DescriptionParser


class Sg8101_Device(JlcTableSelector, InternalSubcircuit, FootprintBlock):
    SERIES_FOOTPRINT_MAP = {
        "SG-8101CG": "Crystal:Crystal_SMD_2520-4Pin_2.5x2.0mm",  # doesn't perfectly match datasheet recommended geometry
        "SG-8101CE": "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm",  # doesn't perfectly match datasheet recommended geometry
    }
    DESCRIPTION_PARSERS: List[DescriptionParser] = [
        (
            re.compile(r"(±\S+ppm) .* (\S+MHz) .* Pre-programmed Oscillators .*"),
            lambda match: {
                TableOscillator.FREQUENCY: PartParserUtil.parse_abs_tolerance(
                    match.group(1), PartParserUtil.parse_value(match.group(2), "Hz"), "Hz"
                ),
            },
        ),
    ]

    def __init__(self, frequency: RangeLike) -> None:
        super().__init__()
        self.frequency = self.ArgParameter(frequency)
        self.generator_param(self.frequency)
        self.actual_frequency = self.Parameter(RangeExpr())
        self.gnd = self.Port(Ground())
        self.vcc = self.Port(
            VoltageSink(voltage_limits=(1.62, 3.62) * Volt, current_draw=(0.0003, 3.5) * mAmp)
        )  # 1.8 stdby typ to 3.3 max
        self.out = self.Port(DigitalSource.from_supply(self.gnd, self.vcc, 0 * mAmp(tol=0)))

    @classmethod
    @override
    def _make_table(cls) -> PartsTable:
        def parse_row(row: PartsTableRow) -> Optional[Dict[PartsTableColumn, Any]]:
            if row["Second Category"] not in ("Pre-programmed Oscillators", "Oscillators"):
                return None

            footprint = None
            for series, candidate_footprint in cls.SERIES_FOOTPRINT_MAP.items():
                if row[cls.PART_NUMBER_COL].startswith(series):
                    assert footprint is None, f"multiple footprint rules match {row[cls.PART_NUMBER_COL]}"
                    footprint = candidate_footprint
            if footprint is None:
                return None

            new_cols = cls.parse_full_description(row[cls.DESCRIPTION_COL], cls.DESCRIPTION_PARSERS)
            if new_cols is None:
                return None

            new_cols[cls.KICAD_FOOTPRINT] = footprint
            new_cols.update(cls._parse_jlcpcb_common(row))
            return new_cols

        return (
            cls._jlc_table()
            .map_new_columns(parse_row)
            .sort_by(  # TODO dedup w/ JlcTableSelector._row_sort_by
                lambda row: [row[cls.BASIC_PART_HEADER], cls._row_area(row), row[cls.COST]]
            )
        )

    # this doesn't inherit TableOscillator because this is-not-a Oscillator, but only the component
    @override
    def _row_filter(self, row: PartsTableRow) -> bool:
        return row[TableOscillator.FREQUENCY] in self.get(self.frequency) and super()._row_filter(row)

    @override
    def _row_generate(self, row: PartsTableRow) -> None:
        super()._row_generate(row)
        for series, footprint in self.SERIES_FOOTPRINT_MAP.items():
            if row[self.PART_NUMBER_COL].startswith(series):
                self.footprint(
                    "X",
                    footprint,
                    {
                        "1": self.vcc,  # ST/OE pin
                        "2": self.gnd,
                        "3": self.out,
                        "4": self.vcc,
                    },
                    part=row[self.PART_NUMBER_COL],
                    value=row[self.DESCRIPTION_COL],
                    datasheet=row[self.DATASHEET_COL],
                )
                self.assign(self.actual_frequency, row[TableOscillator.FREQUENCY])


# TODO refactor to be distributor-independent version, with independent table of common parts
class Sg8101(Oscillator):
    @override
    def contents(self) -> None:
        super().contents()
        self.device = self.Block(Sg8101_Device(self.frequency))
        self.assign(self.actual_frequency, self.device.actual_frequency)
        self.connect(self.pwr, self.device.vcc)
        self.connect(self.gnd, self.device.gnd)
        self.connect(self.out, self.device.out)
        self.cap = self.Block(DecouplingCapacitor(0.1 * uFarad(tol=0.2))).connected(self.gnd, self.pwr)
