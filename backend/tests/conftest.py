"""Shared pytest fixtures for the QORVEX test suite."""

from __future__ import annotations

import random

import pytest


@pytest.fixture(scope="session")
def random_dna() -> str:
    generator = random.Random(20251201)
    return "".join(generator.choice("ACGT") for _ in range(600))


@pytest.fixture(scope="session")
def coding_construct() -> str:
    """A 132 nt construct with a single clean complete ORF: GGG-ATG-(GCT)40-TAA-CCC."""
    return "GGG" + "ATG" + "GCT" * 40 + "TAA" + "CCC"


@pytest.fixture(scope="session")
def ambiguity_sequence() -> str:
    return "ACGTRYSWKMBDHVN"


@pytest.fixture(scope="session")
def hemoglobin_header() -> str:
    return "sp|P69905|HBA_HUMAN Hemoglobin subunit alpha"
