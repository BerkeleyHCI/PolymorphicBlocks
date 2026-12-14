from typing_extensions import override

from ...circuits import *
from ...vendor_parts.jlc.JlcPart import JlcPart


class Shtc3_Device(InternalSubcircuit, FootprintBlock, JlcPart):
    def __init__(self) -> None:
        super().__init__()
        self.vdd = self.Port(
            VoltageSink(voltage_limits=(1.62, 3.6) * Volt, current_draw=(0.3, 900) * uAmp)  # typ sleep to max meas
        )
        self.vss = self.Port(Ground())

        dio_model = DigitalBidir.from_supply(  # voltage_limit_tolerance assumed, specs not given
            self.vss, self.vdd, voltage_limit_tolerance=(-0.3, 0.3) * Volt, input_threshold_factor=(0.42, 0.7)
        )
        self.i2c = self.Port(I2cTarget(dio_model, addresses=[0x70], frequency_limit=(0, 1000) * kHertz))

    @override
    def contents(self) -> None:
        self.footprint(
            "U",
            "Sensor_Humidity:Sensirion_DFN-4-1EP_2x2mm_P1mm_EP0.7x1.6mm",
            {
                "1": self.vdd,
                "2": self.i2c.scl,
                "3": self.i2c.sda,
                "4": self.vss,
                "5": self.vss,  # EP, recommended to be soldered for mechanical reasons (section 4)
            },
            mfr="Sensirion AG",
            part="SHTC3",
            datasheet="https://www.sensirion.com/media/documents/643F9C8E/63A5A436/Datasheet_SHTC3.pdf",
        )
        self.assign(self.lcsc_part, "C194656")
        self.assign(self.actual_basic_part, False)


class Shtc3(TemperatureSensor, HumiditySensor, Block):
    """Humidity and temperature sensor with +/-2% RH and +/-0.2C"""

    def __init__(self) -> None:
        super().__init__()
        self.ic = self.Block(Shtc3_Device())
        self.gnd = self.Export(self.ic.vss, [Common])
        self.pwr = self.Export(self.ic.vdd, [Power])
        self.i2c = self.Export(self.ic.i2c, [InOut])

    @override
    def contents(self) -> None:
        super().contents()  # capacitors from datasheet
        self.vdd_cap = self.Block(DecouplingCapacitor(100 * nFarad(tol=0.2))).connected(self.gnd, self.ic.vdd)
