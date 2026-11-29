import pytest

from warroom import ingest, synth


@pytest.fixture(scope="session")
def records(tmp_path_factory):
    d = tmp_path_factory.mktemp("synth")
    synth.generate(d, n_series=40)
    return ingest.build_records(d)


@pytest.fixture(scope="session")
def core(records):
    from warroom.app import Core
    return Core(records, source="test")
