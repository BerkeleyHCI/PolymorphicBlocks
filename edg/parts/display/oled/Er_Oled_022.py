from typing_extensions import override

from ....circuits import *
from ...connector.Fpc import Fpc050Bottom


class Er_Oled022_1_Outline(InternalSubcircuit, FootprintBlock):
    @override
    def contents(self) -> None:
        super().contents()
        self.footprint(
            "U",
            "edg:Lcd_Er_Oled022_1_Outline",
            {},
            "EastRising",
            "ER-OLED022-1",
            datasheet="https://www.buydisplay.com/download/manual/ER-OLED022-1_Series_Datasheet.pdf",
        )


class Er_Oled022_1_Device(InternalSubcircuit, Block):
    """24-pin FPC connector for the ER-OLED022-1* device, based on the interfacing example
    https://www.buydisplay.com/download/interfacing/ER-OLED022-1_Interfacing.pdf"""

    def __init__(self) -> None:
        super().__init__()

        self.vss = self.Port(Ground(), [Common])
        self.vdd = self.Port(
            VoltageSink(voltage_limits=(2.4, 3.5) * Volt, current_draw=(1, 300) * uAmp)  # sleep typ to max operating
        )
        self.vcc = self.Port(
            VoltageSink(
                voltage_limits=(12.0, 13.0) * Volt,
                current_draw=(0.001, 35) * mAmp,  # typ sleep to operating at 100% on
            )
        )

        self.iref = self.Port(AnalogSource.from_supply(self.vss, self.vdd))
        self.vcomh = self.Port(
            VoltageSource(
                voltage=self.vcc.link().voltage, current_limits=0 * mAmp(tol=0)  # only for external capacitor
            )
        )

        din_model = DigitalSink.from_supply(
            self.vss,
            self.vdd,
            voltage_limit_tolerance=(-0.3, 0.3),  # assumed +0.3 tolerance
            input_threshold_factor=(0.2, 0.8),
        )

        self.bs1 = self.Port(din_model)
        self.bs2 = self.Port(din_model)

        self.d0 = self.Port(din_model)
        self.d1 = self.Port(din_model)
        self.d2 = self.Port(din_model, optional=True)

        self.res = self.Port(din_model)
        self.cs = self.Port(din_model)
        self.dc = self.Port(din_model)

        self.conn = (
            self.Block(Fpc050Bottom(length=24))
            .connected(
                {
                    ("3", "1", "24"): self.vss,  # VLSS, connect to VSS externally
                    "2": self.vss,  # NC/GND
                    "5": self.vdd,
                    "23": self.vcc,
                    "21": self.iref,
                    "22": self.vcomh,
                    "6": self.bs1,
                    "7": self.bs2,
                    "13": self.d0,
                    "14": self.d1,
                    "15": self.d2,
                    "9": self.res,
                    "8": self.cs,
                    "10": self.dc,
                }
            )
            .connected(
                {
                    ("12", "11"): self.vss,  # RW, ER
                    (str(x) for x in range(16, 21)): self.vss,  # DB3~DB7
                }
            )
        )


class Er_Oled022_1(Oled, Resettable, GeneratorBlock):
    """SSD1305-based 2.2" 128x32 monochrome OLED in SPI or I2C mode."""

    def __init__(self) -> None:
        super().__init__()
        self.device = self.Block(Er_Oled022_1_Device())
        self.gnd = self.Export(self.device.vss, [Common])
        self.vcc = self.Export(self.device.vcc)  # device power
        self.pwr = self.Export(self.device.vdd)  # logic power
        self.spi = self.Port(SpiPeripheral(DigitalBidir.empty(), frequency_limit=(0, 4) * MHertz), optional=True)
        self.cs = self.Port(DigitalSink.empty(), optional=True)
        self.dc = self.Port(DigitalSink.empty(), optional=True)
        self.i2c = self.Port(
            I2cTarget(DigitalBidir.empty(), addresses=[0x3C], frequency_limit=(0, 400) * kHertz), optional=True
        )
        self.generator_param(self.spi.is_connected(), self.i2c.is_connected())

    @override
    def contents(self) -> None:
        super().contents()
        self.connect(self.reset, self.device.res)
        self.require(self.reset.is_connected())

        self.lcd = self.Block(Er_Oled022_1_Outline())  # for device outline

        self.iref_res = self.Block(AnalogSetpointResistor(resistance=910 * kOhm(tol=0.05))).connected(
            self.gnd, self.device.iref
        )  # TODO dynamic sizing
        self.vcomh_cap = self.Block(DecouplingCapacitor(4.7 * uFarad(tol=0.2))).connected(self.gnd, self.device.vcomh)

        self.vdd_cap1 = self.Block(DecouplingCapacitor(capacitance=0.1 * uFarad(tol=0.2))).connected(
            self.gnd, self.device.vdd
        )
        self.vdd_cap2 = self.Block(DecouplingCapacitor(capacitance=4.7 * uFarad(tol=0.2))).connected(
            self.gnd, self.device.vdd
        )

        self.vcc_cap1 = self.Block(DecouplingCapacitor(capacitance=0.1 * uFarad(tol=0.2))).connected(
            self.gnd, self.device.vcc
        )
        self.vcc_cap2 = self.Block(DecouplingCapacitor(capacitance=10 * uFarad(tol=0.2))).connected(
            self.gnd, self.device.vcc
        )

    @override
    def generate(self) -> None:
        super().generate()

        gnd_digital = self.gnd.as_digital_source()

        if self.get(self.i2c.is_connected()):
            pwr_digital = (
                self.pwr.as_digital_source()
            )  # workaround for issue #259: if this is never used it creates a broken empty adapter
            self.connect(self.device.bs1, pwr_digital)
            self.connect(self.device.bs2, gnd_digital)

            self.connect(self.i2c.scl, self.device.d0)
            self.connect(self.i2c.sda, self.device.d1, self.device.d2)
            self.connect(self.device.dc, gnd_digital)  # addr, TODO support I2C addr
            self.connect(self.device.cs, gnd_digital)
            self.require(~self.spi.is_connected() & ~self.cs.is_connected() & ~self.dc.is_connected())
            self.spi.sck.init_from(
                DigitalSink()
            )  # dummy to provide params, TODO possibly an explicit not-connected API
            self.spi.mosi.init_from(DigitalSink())
            self.spi.miso.init_from(DigitalBidir())
            self.cs.init_from(DigitalSink())
            self.dc.init_from(DigitalSink())
        elif self.get(self.spi.is_connected()):
            self.connect(self.device.bs1, gnd_digital)
            self.connect(self.device.bs2, gnd_digital)

            self.connect(self.spi.sck, self.device.d0)
            self.connect(self.spi.mosi, self.device.d1)
            self.miso_nc = self.Block(DigitalBidirNotConnected())
            self.connect(self.spi.miso, self.miso_nc.port)
            self.connect(self.cs, self.device.cs)
            self.connect(self.dc, self.device.dc)
            self.require(self.dc.is_connected())
            self.require(~self.i2c.is_connected())
            self.i2c.scl.init_from(
                DigitalSink()
            )  # dummy to provide params, TODO possibly an explicit not-connected API
            self.i2c.sda.init_from(DigitalBidir())

        self.require(self.spi.is_connected() | self.i2c.is_connected())
