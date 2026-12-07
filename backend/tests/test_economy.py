from decimal import Decimal as D

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from tycoon.economy import Economy
from tycoon.models import Day, Demand, Operation, Player, RuleEvent, Shop, Stock
from tycoon.queries import adaptation, reconcile, snapshot


def test_buy(sessions):
    with sessions.begin() as db:
        e = Economy(db)
        e.buy(1, 1, 10)
    with sessions.begin() as db:
        stock = db.get(Stock, (1, 1))
        assert stock.qty == 10
        assert stock.value == D("550")
        assert db.get(Shop, 1).balance == D("17450")
        assert db.scalar(select(Operation.amount)) == D("550")


def test_sell_and_profit(sessions):
    with sessions.begin() as db:
        e = Economy(db)
        e.buy(1, 1, 10)
        e.sell(1, 1, 4)
    with sessions.begin() as db:
        result = snapshot(db)["shops"][0]
        assert result["balance"] == D("17790")
        assert result["inventory"][0]["qty"] == 6
        assert result["metrics"]["profit"] == D("120")
        assert result["metrics"]["cogs"] == D("220")
        assert result["metrics"]["purchases"] == D("550")
        assert result["metrics"]["inventory_value"] == D("330")


@pytest.mark.parametrize(("trade", "quantity"), [("sell", 1), ("buy", 400)])
def test_invalid_trade_rolls_back(sessions, trade, quantity):
    with pytest.raises(HTTPException):
        with sessions.begin() as db:
            getattr(Economy(db), trade)(1, 1, quantity)
    with sessions.begin() as db:
        assert db.get(Shop, 1).balance == D("18000")
        assert db.get(Stock, (1, 1)).qty == 0
        assert db.scalar(select(func.count()).select_from(Operation)) == 0


def test_reconcile_detects_bad_balance_and_stock(sessions):
    with sessions.begin() as db:
        e = Economy(db)
        e.buy(1, 1, 20)
        e.sell(1, 1, 3)
        e.withdraw(1, D("150"))
    with sessions.begin() as db:
        assert reconcile(db) == {"ok": True, "differences": []}
        db.get(Shop, 1).balance += D("0.01")
        db.get(Stock, (1, 1)).qty += 1
        db.flush()
        assert len(reconcile(db)["differences"]) == 2


def test_withdraw_is_separate_from_expenses(sessions):
    with sessions.begin() as db:
        Economy(db).withdraw(1, D("350.01"))
    with sessions.begin() as db:
        metrics = snapshot(db)["shops"][0]["metrics"]
        assert db.get(Player, 1).personal == D("350.01")
        assert db.get(Shop, 1).balance == D("17649.99")
        assert metrics["operating"] == metrics["profit"] == D("0")


def test_automatic_restock_checks_threshold_and_runs_once(sessions):
    with sessions.begin() as db:
        e = Economy(db)
        e.set_rule(1, 1, 10, 30, D("2000"), True)
        e.sell(1, 1, 25)
    with sessions.begin() as db:
        assert db.get(Stock, (1, 1)).qty == 5
        row = db.scalars(select(RuleEvent)).one()
        assert row.stock_before == 0 and row.stock_after == 30
        assert row.balance_delta == D("-1650")
        assert row.operation_id is not None


@pytest.mark.parametrize(("balance", "limit", "reason"), [
    (D("18000"), D("1"), "лимит"),
    (D("20"), D("2000"), "недостаточно средств"),
])
def test_automatic_restock_is_rejected(sessions, balance, limit, reason):
    with sessions.begin() as db:
        e = Economy(db)
        if balance < D("18000"):
            e.withdraw(1, D("18000") - balance)
        e.set_rule(1, 1, 10, 30, limit, True)
    with sessions.begin() as db:
        row = db.scalars(select(RuleEvent)).one()
        assert reason in row.reason and row.operation_id is None
        assert row.stock_before == row.stock_after == 0
        assert db.get(Shop, 1).balance == balance


def test_adaptation_reset_and_old_ledger(sessions):
    with sessions.begin() as db:
        e = Economy(db)
        e.buy(1, 1, 100)
        e.simulate(7)
    with sessions.begin() as db:
        history = adaptation(db, 1, 1, 1, 30)["items"]
        assert any(row["current"] != row["previous"] for row in history)
        assert db.get(Demand, (1, 2)).samples == 0
        original = db.execute(select(Operation.id, Operation.amount, Operation.delta)
                              .order_by(Operation.id)).all()
        Economy(db).reset_demand(1)
    with sessions.begin() as db:
        assert db.get(Demand, (1, 1)).factor == D("1")
        assert db.get(Demand, (1, 1)).samples == 0
        assert db.execute(select(Operation.id, Operation.amount, Operation.delta)
                          .order_by(Operation.id)).all() == original
        assert reconcile(db)["ok"]


def test_expansion_and_isolation(sessions):
    with pytest.raises(HTTPException):
        with sessions.begin() as db:
            Economy(db).upgrade()
    with sessions.begin() as db:
        e = Economy(db)
        for product in range(1, 11):
            e.set_rule(1, product, 12, 24, D("3000"), True)
        e.simulate(7)
        e.upgrade()
        e.simulate(14)
        assert e.game.stage == 2
        e.branch("У парка")
        assert e.game.stage == 3
    with sessions.begin() as db:
        e = Economy(db)
        branch = next(shop for shop in e.shops.values() if shop.id != 1)
        assert branch.balance == D("6000")
        before = e.stocks[1, 1].qty
        e.buy(branch.id, 1, 20)
        assert e.stocks[1, 1].qty == before
    with sessions.begin() as db:
        assert reconcile(db)["ok"]


def test_large_simulation(sessions):
    with sessions.begin() as db:
        e = Economy(db)
        for product in range(1, 11):
            e.set_rule(1, product, 12, 24, D("3000"), True)
        e.simulate(90)
    with sessions.begin() as db:
        assert db.scalar(select(func.count()).select_from(Day)) == 90
        assert db.scalar(select(func.count()).select_from(Operation)) > 800
        assert reconcile(db)["ok"]
