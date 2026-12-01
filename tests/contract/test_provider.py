"""Перевірка провайдера: ті самі очікування відтворюються на реальному HTTP-сервері."""
import pathlib
import pytest
from labbook.contracts.verify import load, verify_interaction

PATH = pathlib.Path(__file__).parent.parent.parent / "contracts/booking-client.expectations.json"
INTER = load(PATH)["interactions"]


@pytest.mark.parametrize("inter", INTER, ids=[i["description"] for i in INTER])
def test_provider_satisfies_consumer_expectation(inter):
    assert verify_interaction(inter) == []
