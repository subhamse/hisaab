import pytest

from hisaab.settle import net_balances, rupees_to_paise, split_equally, suggest_transfers


def test_rupees_to_paise():
    assert rupees_to_paise("10") == 1000
    assert rupees_to_paise("10.5") == 1050
    assert rupees_to_paise(0.1) == 10
    with pytest.raises(ValueError):
        rupees_to_paise("abc")


def test_split_adds_up_exactly():
    shares = split_equally(1000, [3, 1, 2])
    assert sum(shares.values()) == 1000
    assert shares == {1: 334, 2: 333, 3: 333}


def test_split_needs_members():
    with pytest.raises(ValueError):
        split_equally(100, [])


def test_balances_and_settle_up():
    # A paid 900 for A, B, C. B paid 300 for B and C.
    net = net_balances(
        [1, 2, 3],
        [(1, 900, {1: 300, 2: 300, 3: 300}), (2, 300, {2: 150, 3: 150})],
        [],
    )
    assert net == {1: 600, 2: -150, 3: -450}
    assert sum(net.values()) == 0
    transfers = suggest_transfers(net)
    assert sorted(transfers) == [(2, 1, 150), (3, 1, 450)]


def test_settlement_clears_debt():
    net = net_balances([1, 2], [(1, 1000, {1: 500, 2: 500})], [(2, 1, 500)])
    assert net == {1: 0, 2: 0}
    assert suggest_transfers(net) == []


def test_transfers_settle_everyone():
    net = {1: 700, 2: -200, 3: -300, 4: 100, 5: -300}
    transfers = suggest_transfers(net)
    after = dict(net)
    for f, t, a in transfers:
        after[f] += a
        after[t] -= a
    assert all(v == 0 for v in after.values())
    assert len(transfers) <= len(net) - 1
