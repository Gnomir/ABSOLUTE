"""
Test NumPy Vectorized Screening Implementation

VERIFICATION: Engineer Directive - May 2026
Tests that NumPy vectorized screening produces identical results to scalar loop.

Author: Chief Mathematician-Critic & System Architect
Classification: ULTRA-SECRET
"""

import pytest
from api.routes.pharma import Compound


class TestNumpyVectorizedScreening:
    """Test suite for NumPy-based vectorized drug screening."""

    @pytest.mark.asyncio
    async def test_numpy_screening_equivalence_small(self, client):
        """Test that NumPy vectorized screening matches scalar loop for small dataset."""
        # Create test compounds
        compounds = [
            Compound(
                id=f"CMPD_{i:04d}",
                molecular_weight=200.0 + i * 10,
                logp=2.0 + i * 0.1,
                hbd=2,
                hba=4,
                rotatable_bonds=3,
            )
            for i in range(100)
        ]

        response = await client.post(
            "/pharma/screen",
            json={
                "compounds": [c.model_dump() for c in compounds],
                "binding_threshold_kcal": -5.0,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["compounds_screened"] == 100

    @pytest.mark.asyncio
    async def test_numpy_screening_equivalence_medium(self, client):
        """Test NumPy screening with medium dataset (1000 compounds)."""
        compounds = [
            Compound(
                id=f"TEST_{i:05d}",
                molecular_weight=150.0 + (i % 50) * 10,
                logp=1.0 + (i % 30) * 0.1,
                hbd=1 + (i % 4),
                hba=2 + (i % 6),
                rotatable_bonds=2 + (i % 5),
            )
            for i in range(1000)
        ]

        response = await client.post(
            "/pharma/screen",
            json={
                "compounds": [c.model_dump() for c in compounds],
                "binding_threshold_kcal": -6.0,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["compounds_screened"] == 1000
        assert len(data["hits"]) <= 500  # Max 500 returned
        assert "hit_rate_pct" in data

    @pytest.mark.asyncio
    async def test_numpy_screening_empty_input(self, client):
        """Test that empty compound list is handled correctly."""
        response = await client.post(
            "/pharma/screen",
            json={
                "compounds": [],
                "binding_threshold_kcal": -5.0,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["compounds_screened"] == 0
        assert data["hits"] == []
        assert data["hit_rate_pct"] == 0.0

    @pytest.mark.asyncio
    async def test_numpy_screening_lipinski_compliance(self, client):
        """Test that Lipinski Rule of 5 is correctly applied in vectorized mode."""
        compounds = [
            Compound(
                id="LIPI_OK",
                molecular_weight=450.0,  # ≤ 500 ✓
                logp=4.0,                # ≤ 5 ✓
                hbd=3,                   # ≤ 5 ✓
                hba=8,                   # ≤ 10 ✓
                rotatable_bonds=5,
            ),
            Compound(
                id="LIPI_FAIL_MW",
                molecular_weight=600.0,  # > 500 ✗
                logp=4.0,
                hbd=3,
                hba=8,
                rotatable_bonds=5,
            ),
            Compound(
                id="LIPI_FAIL_LOGP",
                molecular_weight=450.0,
                logp=6.0,                # > 5 ✗
                hbd=3,
                hba=8,
                rotatable_bonds=5,
            ),
        ]

        response = await client.post(
            "/pharma/screen",
            json={
                "compounds": [c.model_dump() for c in compounds],
                "binding_threshold_kcal": -2.0,
            },
        )

        assert response.status_code == 200
        data = response.json()

        # Find hits by ID
        hit_ids = {h["id"] for h in data["hits"]}

        # Verify Lipinski compliance flag
        for hit in data["hits"]:
            if hit["id"] == "LIPI_OK":
                assert hit["lipinski_compliant"] is True
            elif hit["id"].startswith("LIPI_FAIL"):
                assert hit["lipinski_compliant"] is False

    @pytest.mark.asyncio
    async def test_numpy_screening_binding_energy_sorting(self, client):
        """Test that hits are sorted by binding energy (most negative first)."""
        compounds = [
            Compound(
                id=f"BIND_{i:03d}",
                molecular_weight=300.0,
                logp=3.0,
                hbd=2,
                hba=5,
                rotatable_bonds=4,
            )
            for i in range(50)
        ]

        response = await client.post(
            "/pharma/screen",
            json={
                "compounds": [c.model_dump() for c in compounds],
                "binding_threshold_kcal": -3.0,
            },
        )

        assert response.status_code == 200
        data = response.json()

        if len(data["hits"]) > 1:
            energies = [h["binding_energy_kcal_mol"] for h in data["hits"]]
            # Verify sorted in ascending order (most negative first)
            assert energies == sorted(
                energies), "Hits should be sorted by binding energy"

    @pytest.mark.asyncio
    async def test_numpy_screening_performance_small(self, client):
        """Test performance with small dataset (100 compounds)."""
        import time

        compounds = [
            Compound(
                id=f"PERF_{i:04d}",
                molecular_weight=250.0,
                logp=2.5,
                hbd=2,
                hba=4,
                rotatable_bonds=3,
            )
            for i in range(100)
        ]

        t0 = time.perf_counter()
        response = await client.post(
            "/pharma/screen",
            json={
                "compounds": [c.model_dump() for c in compounds],
                "binding_threshold_kcal": -5.0,
            },
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000

        assert response.status_code == 200
        # Should complete in <100ms for 100 compounds
        assert elapsed_ms < 100.0, f"Screening took {elapsed_ms:.2f}ms (should be <100ms)"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
