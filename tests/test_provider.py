import pytest
from web3.exceptions import Web3Exception

from app.services.provider_manager import (
    AllProvidersFailedError,
    FreeProviderManager,
    UnsupportedChainError,
)


def test_unsupported_chain_raises():
    mgr = FreeProviderManager()
    with pytest.raises(UnsupportedChainError):
        mgr.get_rpc_urls("unknown_chain")


def test_failover_switches_to_second_rpc(monkeypatch):
    mgr = FreeProviderManager()
    urls = mgr.get_rpc_urls("sepolia")
    assert len(urls) >= 2

    calls = []

    def fake_fn(w3):
        calls.append(w3.provider.endpoint_uri)
        if len(calls) == 1:
            raise Web3Exception("Simulated rate limit")
        return 123456

    result, used_rpc = mgr.execute_with_failover("sepolia", fake_fn)
    assert result == 123456
    assert used_rpc == urls[1]
    assert len(calls) == 2


def test_all_providers_failed_raises():
    mgr = FreeProviderManager()

    def always_fail(w3):
        raise Web3Exception("RPC down")

    with pytest.raises(AllProvidersFailedError):
        mgr.execute_with_failover("sepolia", always_fail)
