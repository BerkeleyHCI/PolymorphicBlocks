import unittest

from typing_extensions import override

from edg import *
from .util import run_test_board


class CanConnector(Connector):
    def __init__(self) -> None:
        super().__init__()

        self.pwr = self.Port(
            VoltageSource(
                voltage=(7, 14) * Volt,  # TODO get limits from CAN power brick?
                current_limits=(0, 0.15) * Amp,  # TODO get actual limits from ???
            ),
            optional=True,
        )
        self.gnd = self.Port(Ground())
        self.differential = self.Port(CanDiffPort(), [Output])

        self.conn = self.Block(PassiveConnector()).connected(
            {"2": self.pwr, "3": self.gnd, "4": self.differential.canh, "5": self.differential.canl}
        )


class TofArray(JlcBoardTop):
    """A ToF LiDAR array with application as emulating a laser harp and demonstrating another array topology."""

    def __init__(self) -> None:
        super().__init__()

        # design configuration variables
        self.tof_count = self.Parameter(IntExpr(5))

    @override
    def contents(self) -> None:
        super().contents()

        self.usb = self.Block(UsbCReceptacle())
        self.can = self.Block(CanConnector())

        self.vusb = self.connect(self.usb.pwr)
        self.gnd = self.connect(self.usb.gnd, self.can.gnd)

        self.tp_vusb = self.Block(VoltageTestPoint()).connected(self.usb.pwr)
        self.tp_gnd = self.Block(GroundTestPoint()).connected(self.usb.gnd)

        # POWER
        with self.implicit_connect(
            ImplicitConnect(self.gnd, [Common]),
        ) as imp:
            (self.reg_3v3, self.tp_3v3, self.prot_3v3), _ = self.chain(
                self.vusb,
                imp.Block(LinearRegulator(output_voltage=3.3 * Volt(tol=0.05))),
                self.Block(VoltageTestPoint()),
                imp.Block(ProtectionZenerDiode(voltage=(3.45, 3.9) * Volt)),
            )
            self.v3v3 = self.connect(self.reg_3v3.pwr_out)

        # 3V3 DOMAIN
        with self.implicit_connect(
            ImplicitConnect(self.v3v3, [Power]),
            ImplicitConnect(self.gnd, [Common]),
        ) as imp:
            self.mcu = imp.Block(IoController())
            self.swd = imp.Block(SwdCortexTargetHeader())
            self.connect(self.mcu.with_mixin(IoControllerProgrammingSwd()).swd, self.swd.swd)
            self.connect(self.mcu.with_mixin(Resettable()).reset, self.swd.reset)
            self.connect(self.mcu.gpio.request("swd_swo"), self.swd.swo)

            (self.sw1,), self.sw1_chain = self.chain(imp.Block(DigitalSwitch()), self.mcu.gpio.request("sw1"))
            # realistically it would be cleaner for the RGB to be separate, but this demonstrates packing
            (self.leds,), self.leds_chain = self.chain(
                imp.Block(IndicatorSinkLedArray(self.tof_count + 3)), self.mcu.gpio.request_vector("leds")
            )

            self.tof = imp.Block(Vl53l0xArray(self.tof_count))
            (self.i2c_pull, self.i2c_tp), self.i2c_chain = self.chain(
                self.mcu.i2c.request("i2c"), imp.Block(I2cPullup()), imp.Block(I2cTestPoint()), self.tof.i2c
            )
            self.connect(self.mcu.gpio.request_vector("tof_reset"), self.tof.reset)

            self.connect(self.usb.usb, self.mcu.usb.request())

            (self.tp_can, self.xcvr, self.can_esd), self.can_chain = self.chain(
                self.mcu.with_mixin(IoControllerCan()).can.request("can"),
                imp.Block(CanControllerTestPoint()),
                imp.Block(Sn65hvd230()),
                imp.Block(CanEsdDiode()),
                self.can.differential,
            )

        # 5V DOMAIN
        with self.implicit_connect(
            ImplicitConnect(self.gnd, [Common]),
        ) as imp:
            (self.tp_spk, self.spk_dac, self.tp_spk_in, self.spk_drv, self.spk), self.spk_chain = self.chain(
                self.mcu.gpio.request("spk"),
                imp.Block(DigitalTestPoint()),
                imp.Block(LowPassRcDac(1 * kOhm(tol=0.05), 5 * kHertz(tol=0.5))),
                imp.Block(AnalogTestPoint()),
                imp.Block(Tpa2005d1(gain=Range.from_tolerance(10, 0.2))),
                self.Block(Speaker()),
            )

            # limit the power draw of the speaker to not overcurrent the USB source
            # this indicates that the device will only be run at partial power
            (self.spk_pwr,), _ = self.chain(
                self.vusb, self.Block(ForcedVoltageCurrentDraw((0, 0.05) * Amp)), self.spk_drv.pwr
            )

    @override
    def multipack(self) -> None:
        self.res1 = self.PackedBlock(ResistorArray())
        self.pack(self.res1.elements.request("0"), ["leds", "led[0]", "res"])
        self.pack(self.res1.elements.request("1"), ["leds", "led[1]", "res"])
        self.pack(self.res1.elements.request("2"), ["rgb", "device", "red_res"])
        self.pack(self.res1.elements.request("3"), ["rgb", "device", "green_res"])

        self.res2 = self.PackedBlock(ResistorArray())
        self.pack(self.res2.elements.request("0"), ["rgb", "device", "blue_res"])
        self.pack(self.res2.elements.request("1"), ["leds", "led[2]", "res"])
        self.pack(self.res2.elements.request("2"), ["leds", "led[3]", "res"])
        self.pack(self.res2.elements.request("3"), ["leds", "led[4]", "res"])

        self.rgb = self.PackedBlock(IndicatorSinkPackedRgbLed())
        self.pack(self.rgb.red, ["leds", "led[5]"])
        self.pack(self.rgb.green, ["leds", "led[6]"])
        self.pack(self.rgb.blue, ["leds", "led[7]"])

    @override
    def refinements(self) -> Refinements:
        return super().refinements() + Refinements(
            instance_refinements=[
                (["mcu"], Stm32f103),
                (["reg_3v3"], Ldl1117),  # TBD find one that is in stock
                (["spk", "conn"], JstPhKVertical),
                (["can", "conn"], MolexSl),
            ],
            instance_values=[
                (["mcu", "crystal", "frequency"], Range.from_tolerance(12000000, 0.005)),  # legacy default crystal
                (
                    ["mcu", "pin_assigns"],
                    [
                        "spk=11",  # PWMable pin, with TIMx_CHx function
                        "sw1=19",
                        "leds_0=20",
                        "leds_1=25",
                        "leds_5=26",  # RGB R
                        "leds_6=27",  # RGB G
                        "leds_7=28",  # RGB B
                        "leds_2=29",
                        "leds_3=30",
                        "leds_4=31",
                        "tof_reset_0=42",
                        "tof_reset_1=41",
                        "tof_reset_2=4",
                        "tof_reset_3=3",
                        "tof_reset_4=2",
                        "swd_swo=PB3",
                    ],
                ),
            ],
            class_refinements=[
                (SwdCortexTargetConnector, SwdCortexTargetTagConnect),
                (Speaker, ConnectorSpeaker),
            ],
        )


class TofArrayTestTestCase(unittest.TestCase):
    def test_design(self) -> None:
        run_test_board(TofArray)
