import unittest

from typing_extensions import override

from . import *
from .HdlUserExceptions import BlockDefinitionError, EdgTypeError
from .test_mixin import TestMixin, TestMixinBase


class BadMixinDefinitionTestCase(unittest.TestCase):
    class BaselessMixin(BlockInterfaceMixin):
        pass

    def test_mixin_baseless(self) -> None:
        with self.assertRaises(BlockDefinitionError):
            self.BaselessMixin()._elaborated_def_to_proto()


@abstract_block
class UnrelatedAbstractBlock(Block):
    pass


class BadMixinUsageTestCase(unittest.TestCase):
    class StandaloneMixinBlock(Block):
        @override
        def contents(self) -> None:
            super().contents()
            self.block = self.Block(TestMixin())

    def test_standalone_mixin(self) -> None:
        with self.assertRaises(TypeError):
            self.StandaloneMixinBlock()._elaborated_def_to_proto()

    class BadBaseMixin(Block):
        @override
        def contents(self) -> None:
            super().contents()
            self.block = self.Block(UnrelatedAbstractBlock())
            self.mixin = self.block.with_mixin(TestMixin())

    def test_bad_base_mixin(self) -> None:
        with self.assertRaises(EdgTypeError):
            self.BadBaseMixin()._elaborated_def_to_proto()

    class UnassignedMixinBlock(Block):
        @override
        def contents(self) -> None:
            super().contents()
            self.block = self.Block(TestMixinBase())
            self.mixin = self.block.with_mixin(TestMixin(mixin_float=FloatExpr()))

    def test_unassigned_mixin_param(self) -> None:
        with self.assertWarns(FutureWarning):
            self.UnassignedMixinBlock()._elaborated_def_to_proto()
