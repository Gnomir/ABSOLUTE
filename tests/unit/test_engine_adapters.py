"""
Tests for engines/chemistry_adapter.py and engines/pharma_adapter.py.

These two adapters are the direct fix for the session-222 architectural
finding: chemistry.py and pharma.py both drove engines/vita_engine.py's
VITAEngine directly, each with its own undocumented lifecycle assumption
(persistent singleton+cache vs fresh-instance-per-call) baked straight
into route-handler code. That made it easy for a future change to one
domain's usage to silently break the other's isolation guarantee.

Each adapter now owns exactly one lifecycle policy, justified in its own
module docstring, and tested here independently of any route/HTTP layer.
"""

from engines.vita_engine import VITAEngine
from engines.chemistry_adapter import ChemistryEngineAdapter
from engines.pharma_adapter import PharmaEngineAdapter


class TestChemistryEngineAdapter:
    def setup_method(self):
        ChemistryEngineAdapter.reset_instance()

    def teardown_method(self):
        ChemistryEngineAdapter.reset_instance()

    def test_get_instance_returns_a_vita_engine(self):
        adapter = ChemistryEngineAdapter.get_instance()
        assert isinstance(adapter.engine, VITAEngine)

    def test_get_instance_is_a_true_singleton(self):
        a1 = ChemistryEngineAdapter.get_instance()
        a2 = ChemistryEngineAdapter.get_instance()
        assert a1 is a2
        assert a1.engine is a2.engine

    def test_default_cache_size_is_256(self):
        adapter = ChemistryEngineAdapter.get_instance()
        assert adapter.engine._cache_max_size == 256

    def test_reset_instance_forces_a_fresh_engine(self):
        first = ChemistryEngineAdapter.get_instance().engine
        ChemistryEngineAdapter.reset_instance()
        second = ChemistryEngineAdapter.get_instance().engine
        assert first is not second

    def test_repeated_fold_hits_the_shared_cache(self):
        adapter = ChemistryEngineAdapter.get_instance()
        sequence = "ACDEFGHIKLMNPQRSTVWY"

        misses_before = adapter.engine._perf_stats["cache_misses"]
        hits_before = adapter.engine._perf_stats["cache_hits"]

        adapter.engine.fold_protein(sequence)
        adapter.engine.fold_protein(sequence)

        assert adapter.engine._perf_stats["cache_misses"] == misses_before + 1
        assert adapter.engine._perf_stats["cache_hits"] == hits_before + 1


class TestPharmaEngineAdapter:
    def test_new_engine_returns_a_vita_engine(self):
        engine = PharmaEngineAdapter.new_engine()
        assert isinstance(engine, VITAEngine)

    def test_new_engine_returns_a_fresh_instance_every_call(self):
        e1 = PharmaEngineAdapter.new_engine()
        e2 = PharmaEngineAdapter.new_engine()
        assert e1 is not e2

    def test_new_engine_never_shares_cache_across_calls(self):
        """
        The whole point of pharma's per-call lifecycle: a cache hit
        recorded on one engine must never appear on a sibling engine
        from a different call, even for the identical input.
        """
        sequence = "MKTAYIAKQRQISFVKSHFSRQ"

        e1 = PharmaEngineAdapter.new_engine()
        e1.fold_protein(sequence)
        assert e1._perf_stats["cache_hits"] == 0
        assert e1._perf_stats["cache_misses"] == 1

        e2 = PharmaEngineAdapter.new_engine()
        e2.fold_protein(sequence)
        # e2 is a brand-new engine — this must be ITS first miss, not a hit
        # inherited from e1's cache.
        assert e2._perf_stats["cache_hits"] == 0
        assert e2._perf_stats["cache_misses"] == 1


class TestAdaptersAgreeOnMath:
    """
    Different lifecycle, same physics: the chemistry singleton and a
    fresh pharma-style engine must compute byte-identical results for
    identical input. Only the caching/instance-sharing policy may differ.
    """

    def setup_method(self):
        ChemistryEngineAdapter.reset_instance()

    def teardown_method(self):
        ChemistryEngineAdapter.reset_instance()

    def test_fold_protein_result_matches_across_adapters(self):
        sequence = "GATTACAGATTACA"
        chem_result = ChemistryEngineAdapter.get_instance().engine.fold_protein(sequence)
        pharma_result = PharmaEngineAdapter.new_engine().fold_protein(sequence)
        assert chem_result == pharma_result
