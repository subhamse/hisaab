"""Pure money logic, no database. Easy to unit test."""

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


def rupees_to_paise(value: str | int | float | Decimal) -> int:
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("amount is not a number") from exc
    if amount.is_nan() or amount.is_infinite():
        raise ValueError("amount is not a number")
    paise = (amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(paise)


def split_equally(amount_paise: int, member_ids: list[int]) -> dict[int, int]:
    """Split so the shares always add up to the exact amount.

    1000 paise between 3 people -> 334, 333, 333 (first members by id absorb the remainder).
    """
    if not member_ids:
        raise ValueError("split needs at least one member")
    ids = sorted(set(member_ids))
    base, remainder = divmod(amount_paise, len(ids))
    return {mid: base + (1 if i < remainder else 0) for i, mid in enumerate(ids)}


def net_balances(
    member_ids: list[int],
    expenses: list[tuple[int, int, dict[int, int]]],
    settlements: list[tuple[int, int, int]],
) -> dict[int, int]:
    """Positive = the group owes this member. Negative = this member owes the group.

    expenses:    (paid_by, amount_paise, {member_id: share_paise})
    settlements: (from_member, to_member, amount_paise)
    """
    net = {mid: 0 for mid in member_ids}
    for paid_by, amount, shares in expenses:
        net[paid_by] = net.get(paid_by, 0) + amount
        for mid, share in shares.items():
            net[mid] = net.get(mid, 0) - share
    for from_member, to_member, amount in settlements:
        net[from_member] = net.get(from_member, 0) + amount
        net[to_member] = net.get(to_member, 0) - amount
    return net


def suggest_transfers(net: dict[int, int]) -> list[tuple[int, int, int]]:
    """Greedy: biggest debtor pays biggest creditor. At most n-1 transfers.

    Returns (from_member, to_member, amount_paise).
    """
    debtors = sorted(((-v, k) for k, v in net.items() if v < 0), reverse=True)
    creditors = sorted(((v, k) for k, v in net.items() if v > 0), reverse=True)
    transfers: list[tuple[int, int, int]] = []
    i = j = 0
    debtors = [list(d) for d in debtors]
    creditors = [list(c) for c in creditors]
    while i < len(debtors) and j < len(creditors):
        owe, debtor = debtors[i]
        due, creditor = creditors[j]
        pay = min(owe, due)
        transfers.append((debtor, creditor, pay))
        debtors[i][0] -= pay
        creditors[j][0] -= pay
        if debtors[i][0] == 0:
            i += 1
        if creditors[j][0] == 0:
            j += 1
    return transfers
