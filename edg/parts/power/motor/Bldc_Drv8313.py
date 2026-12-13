import functools
from typing import Optional

from typing_extensions import override

from ....circuits import *
from ....vendor_parts.jlc.JlcPart import JlcPart


class Drv8313_Device(InternalSubcircuit, FootprintBlock, JlcPart):
    def __init__(self) -> None:
        super().__init__()
        self.gnd = self.Port(Ground())
        self.vm = self.Port(
            VoltageSink(  # one 0.1uF capacitor per supply pin and a bulk Vm capacitor
                voltage_limits=(8, 60) * Volt,  # Table 6.3 Vm
                current_draw=RangeExpr(),
            )
        )
        self.v3p3 = self.Port(
            VoltageSource(  # internal regulator, bypass with 6.3v, 0.47uF capacitor
                voltage=(3.1, 3.52) * Volt,  # Table 6.5 V3P3 voltage
                current_limits=(0, 10) * mAmp,  # Table 6.3 max V3P3 load current
            )
        )
        self.vcp = self.Port(
            VoltageSource(
                voltage=self.vm.link().voltage + 12 * Volt(tol=0.2),  # assumed, from Vcp abs max ratings
                current_limits=0 * Amp(tol=0),
            )
        )  # charge pump, 16V 0.1uF capacitor to Vm

        self.ens = self.Port(Vector(DigitalSink.empty()))
        self.ins = self.Port(Vector(DigitalSink.empty()))
        self.outs = self.Port(Vector(DigitalSource.empty()))

        self.din_model = DigitalSink(  # nSleep, ENx, INx - internally pulled down 100k (Table 6.5)
            voltage_limits=(-0.3, 5.25) * Volt, input_thresholds=(0.7, 2.2)  # to input high voltage max
        )
        self.nreset = self.Port(self.din_model)  # required to be driven, to clear fault conditions
        self.nsleep = self.Port(self.din_model)  # required, though can be tied high
        self.nfault = self.Port(DigitalSource.low_from_supply(self.gnd), optional=True)

        self.pgnds = self.Port(Vector(Passive.empty()))

        self.cpl = self.Port(Passive())  # connect Vm rated, 0.01uF ceramic capacitor
        self.cph = self.Port(Passive())

    @override
    def contents(self) -> None:
        out_model = DigitalSource.from_supply(
            self.gnd, self.vm, current_limits=(-2.5, 2.5) * Amp  # peak current, section 1
        )
        channel_currents = []
        out_connected = []
        for i in ["1", "2", "3"]:
            en_i = self.ens.append_elt(self.din_model, i)
            in_i = self.ins.append_elt(self.din_model, i)
            out_i = self.outs.append_elt(out_model, i)
            self.pgnds.append_elt(Passive(), i)

            self.require(out_i.is_connected().implies(en_i.is_connected() & in_i.is_connected()))
            channel_currents.append(out_i.is_connected().then_else(out_i.link().current_draw.abs().upper(), 0 * mAmp))
            out_connected.append(out_i.is_connected())

        overall_current = functools.reduce(lambda a, b: a.max(b), channel_currents)
        self.assign(
            self.vm.current_draw, (0.5, 5) * mAmp + (0, overall_current)  # Table 6.5 Vm sleep typ to operating max
        )
        any_out_connected = functools.reduce(lambda a, b: a | b, out_connected)
        self.require(any_out_connected)

        self.footprint(
            "U",
            "Package_SO:HTSSOP-28-1EP_4.4x9.7mm_P0.65mm_EP2.85x5.4mm_ThermalVias",
            {
                "1": self.cpl,
                "2": self.cph,
                "3": self.vcp,
                ("4", "11"): self.vm,
                "5": self.outs["1"],
                "6": self.pgnds["1"],
                "7": self.pgnds["2"],
                "8": self.outs["2"],
                "9": self.outs["3"],
                "10": self.pgnds["3"],
                "12": self.gnd,  # compp, can be grounded if unused (datasheet 10.1)
                "13": self.gnd,  # compn, can be grounded if unused (datasheet 10.1)
                ("14", "20", "28"): self.gnd,
                "29": self.gnd,  # exposed pad
                "15": self.v3p3,
                "16": self.nreset,
                "17": self.nsleep,
                "18": self.nfault,  # open-drain fault status (requires external pullup)
                "19": self.gnd,  # ncompo, can be grounded if unused (datasheet 10.1)
                "21": self.gnd,  # NC, grounded when unused in example layouts
                "22": self.ens["3"],
                "23": self.ins["3"],
                "24": self.ens["2"],
                "25": self.ins["2"],
                "26": self.ens["1"],
                "27": self.ins["1"],
            },
            mfr="Texas Instruments",
            part="DRV8313PWP",
            datasheet="https://www.ti.com/lit/ds/symlink/drv8313.pdf",
            pnp_rot=-90,
        )
        self.assign(self.lcsc_part, "C92482")
        self.assign(self.actual_basic_part, False)


class Drv8313(BldcDriver, GeneratorBlock):
    def __init__(self, *, risense_res: RangeLike = 100 * mOhm(tol=0.05)) -> None:
        super().__init__()
        self.ic = self.Block(Drv8313_Device())
        self.pwr = self.Export(self.ic.vm)
        self.gnd = self.Export(self.ic.gnd, [Common])

        self.ens = self.Export(self.ic.ens)
        self.ins = self.Export(self.ic.ins)
        self.nreset = self.Export(self.ic.nreset)  # required to be driven, to clear fault conditions
        self.nsleep = self.Port(DigitalSink.empty(), optional=True)  # tied high if not connected
        self.nfault = self.Export(self.ic.nfault, optional=True)

        self.outs = self.Port(Vector(DigitalSource.empty()))
        self.pgnd_sense = self.Port(Vector(AnalogSource.empty()), optional=True)  # generates sense resistors if used
        self.risense_res = self.ArgParameter(risense_res)
        self.generator_param(self.nsleep.is_connected(), self.pgnd_sense.requested())

    @override
    def contents(self) -> None:
        super().contents()
        self.vm_cap_bulk = self.Block(DecouplingCapacitor((10 * 0.8, 100) * uFarad)).connected(self.gnd, self.ic.vm)
        self.vm_cap1 = self.Block(DecouplingCapacitor((0.1 * 0.8, 100) * uFarad)).connected(self.gnd, self.ic.vm)
        self.vm_cap2 = self.Block(DecouplingCapacitor((0.1 * 0.8, 100) * uFarad)).connected(self.gnd, self.ic.vm)

        # TODO datasheet recommends 6.3v-rated cap, here we just derive it from the voltage rail
        self.v3p3_cap = self.Block(DecouplingCapacitor(0.47 * uFarad(tol=0.2))).connected(self.gnd, self.ic.v3p3)

        vm_voltage = self.pwr.link().voltage - self.gnd.link().voltage
        self.cp_cap = self.Block(Capacitor(0.01 * uFarad(tol=0.2), vm_voltage))
        self.connect(self.cp_cap.pos, self.ic.cph)
        self.connect(self.cp_cap.neg, self.ic.cpl)

        self.vcp_cap = self.Block(DecouplingCapacitor(0.1 * uFarad(tol=0.2))).connected(
            self.ic.vm.as_ground(), self.ic.vcp
        )

    @override
    def generate(self) -> None:
        super().generate()
        pgnd_requested = self.get(self.pgnd_sense.requested())
        gnd_voltage_source: Optional[VoltageSource] = None  # only create one, if needed
        self.pgnd_res = ElementDict[CurrentSenseResistor]()
        self.pgnd_sense.defined()
        self.outs.defined()

        if self.get(self.nsleep.is_connected()):
            self.connect(self.nsleep, self.ic.nsleep)
        else:
            self.connect(self.ic.nsleep, self.ic.v3p3.as_digital_source())

        for i in ["1", "2", "3"]:
            pgnd_pin = self.ic.pgnds.request(i)
            out = self.outs.append_elt(DigitalSource.empty(), i)
            self.connect(out, self.ic.outs.request(i))
            if i in pgnd_requested:
                if gnd_voltage_source is None:
                    gnd_voltage_source = self.gnd.as_voltage_source()
                res = self.pgnd_res[i] = self.Block(
                    CurrentSenseResistor(resistance=self.risense_res, sense_in_reqd=False)
                ).connected(gnd_voltage_source, pgnd_pin.adapt_to(VoltageSink(current_draw=out.link().current_draw)))
                self.connect(self.pgnd_sense.append_elt(AnalogSource.empty(), i), res.sense_out)
            else:
                self.connect(pgnd_pin.adapt_to(Ground()), self.gnd)
