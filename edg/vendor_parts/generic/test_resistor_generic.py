import unittest

from typing_extensions import override

from ...abstract_parts import *
from .GenericResistor import GenericChipResistor


class ResistorTestTop(DesignTop):
    def __init__(self) -> None:
        super().__init__()
        self.dut = self.Block(GenericChipResistor(resistance=1 * kOhm(tol=0.1)))
        self.dummya = self.Block(DummyPassive()).connected(self.dut.a)
        self.dummyb = self.Block(DummyPassive()).connected(self.dut.b)


class PowerResistorTestTop(DesignTop):
    def __init__(self) -> None:
        super().__init__()
        self.dut = self.Block(GenericChipResistor(resistance=1 * kOhm(tol=0.1), power=(0, 0.24) * Watt))
        self.dummya = self.Block(DummyPassive()).connected(self.dut.a)
        self.dummyb = self.Block(DummyPassive()).connected(self.dut.b)


class NonE12ResistorTestTop(DesignTop):
    def __init__(self) -> None:
        super().__init__()
        self.dut = self.Block(
            GenericChipResistor(
                resistance=8.06 * kOhm(tol=0.01),
            )
        )
        self.dummya = self.Block(DummyPassive()).connected(self.dut.a)
        self.dummyb = self.Block(DummyPassive()).connected(self.dut.b)

    @override
    def refinements(self) -> Refinements:
        return Refinements(instance_values=[(["dut", "series"], 0)])


class ResistorTestMinPackage(ResistorTestTop):
    @override
    def refinements(self) -> Refinements:
        return Refinements(instance_values=[(["dut", "filter_area"], Range.from_lower(4.0))])


class ResistorTestFootprint(ResistorTestTop):
    @override
    def refinements(self) -> Refinements:
        return Refinements(instance_values=[(["dut", "filter_footprints"], ["Resistor_SMD:R_1206_3216Metric"])])


class ResistorTestCase(unittest.TestCase):
    def test_basic_resistor(self) -> None:
        compiled = ScalaCompiler.compile(ResistorTestTop)
        self.assertEqual(compiled.get_value(["dut", "fp_footprint"]), "Resistor_SMD:R_0201_0603Metric")
        self.assertEqual(compiled.get_value(["dut", "fp_value"]), "1k, 1%, 0.05 W")

    def test_power_resistor(self) -> None:
        compiled = ScalaCompiler.compile(PowerResistorTestTop)
        self.assertEqual(compiled.get_value(["dut", "fp_footprint"]), "Resistor_SMD:R_1206_3216Metric")
        self.assertEqual(compiled.get_value(["dut", "fp_value"]), "1k, 1%, 0.25 W")

    def test_non_e12_resistor(self) -> None:
        compiled = ScalaCompiler.compile(NonE12ResistorTestTop)
        self.assertEqual(compiled.get_value(["dut", "fp_footprint"]), "Resistor_SMD:R_0201_0603Metric")
        self.assertEqual(compiled.get_value(["dut", "fp_value"]), "8.06k, 1%, 0.05 W")

    def test_min_package(self) -> None:
        compiled = ScalaCompiler.compile(ResistorTestMinPackage)
        self.assertEqual(compiled.get_value(["dut", "fp_footprint"]), "Resistor_SMD:R_0603_1608Metric")
        self.assertEqual(compiled.get_value(["dut", "fp_value"]), "1k, 1%, 0.1 W")

    def test_footprint(self) -> None:
        compiled = ScalaCompiler.compile(ResistorTestFootprint)
        self.assertEqual(compiled.get_value(["dut", "fp_footprint"]), "Resistor_SMD:R_1206_3216Metric")
        self.assertEqual(compiled.get_value(["dut", "fp_value"]), "1k, 1%, 0.25 W")
