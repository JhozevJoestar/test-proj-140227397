from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import String, cast, func, or_, select

from .economy import (
    BRANCH_COST, BRANCH_DAY, BRANCH_FLOAT, CAPACITY, MAX_SHOPS, RENT,
    UPGRADE_COST, UPGRADE_DAY,
)
from .models import (
    AdaptationConfig, Day, Demand, DemandEvent, Game, Line, Operation, Player, Product, Rule, RuleEvent,
    Shop, Stock, ZERO,
)


def fields(row, *names):
    return {name: getattr(row, name) for name in names}


def locked_game(db):
    game = db.scalar(select(Game).where(Game.id == 1).with_for_update(read=True))
    if game is None:
        raise HTTPException(503, "Игра не подготовлена. Примените миграции.")
    return game


def snapshot(db):
    game = locked_game(db)
    player = db.get(Player, game.player_id)
    shops = list(db.scalars(select(Shop).order_by(Shop.id)))
    products = list(db.scalars(select(Product).order_by(Product.id)))
    inventory = {shop.id: [] for shop in shops}
    for stock, demand in db.execute(select(Stock, Demand).join_from(
            Stock, Demand, (Stock.shop_id == Demand.shop_id) & (Stock.product_id == Demand.product_id)
    ).order_by(Stock.product_id)):
        inventory[stock.shop_id].append({
            **fields(stock, "product_id", "qty", "value", "price", "active"),
            **fields(demand, "factor", "samples"),
        })
    totals = defaultdict(dict)
    for shop_id, kind, amount in db.execute(
        select(Operation.shop_id, Operation.kind, func.sum(Operation.amount))
        .group_by(Operation.shop_id, Operation.kind)
    ):
        totals[shop_id][kind] = amount
    costs = dict(db.execute(
        select(Operation.shop_id, (-func.sum(Line.value_delta)).label("cogs")).join(Line)
        .where(Operation.kind == "sell").group_by(Operation.shop_id)
    ).all())
    daily = defaultdict(list)
    for row in db.scalars(select(Day).where(Day.day >= game.day - 90).order_by(Day.day)):
        daily[row.shop_id].append({
            **fields(row, "day", "buyers", "revenue", "cogs", "operating"),
            "profit": row.revenue - row.cogs - row.operating,
        })
    result = []
    for shop in shops:
        stock = inventory[shop.id]
        ledger = totals[shop.id]
        revenue = ledger.get("sell", ZERO)
        cogs = costs.get(shop.id, ZERO)
        operating = ledger.get("expense", ZERO)
        result.append({
            **fields(shop, "id", "name", "balance", "opened_day"),
            "inventory": stock, "days": daily[shop.id],
            "metrics": {
                "revenue": revenue, "purchases": ledger.get("buy", ZERO) + ledger.get("auto_buy", ZERO),
                "cogs": cogs, "operating": operating, "profit": revenue - cogs - operating,
                "inventory_value": sum((row["value"] for row in stock), ZERO),
                "expansion": ledger.get("expand", ZERO), "withdrawals": ledger.get("withdraw", ZERO),
                "units": sum(row["qty"] for row in stock),
                "buyers": daily[shop.id][-1]["buyers"] if daily[shop.id] else 0,
            },
        })
    return {
        **fields(game, "day", "stage"),
        "player": fields(player, "name", "personal"),
        "shops": result,
        "products": [fields(p, "id", "name", "category", "icon", "cost", "retail", "base", "tier")
                     for p in products],
        "parameters": {
            "adaptation": fields(db.get(AdaptationConfig, 1), "alpha", "minimum", "maximum"),
            "capacity": CAPACITY[game.stage], "rent": RENT[game.stage],
            "upgrade_day": UPGRADE_DAY, "upgrade_cost": UPGRADE_COST, "branch_day": BRANCH_DAY,
            "branch_cost": BRANCH_COST, "branch_float": BRANCH_FLOAT, "max_shops": MAX_SHOPS,
        },
    }


def history(db, shop, kind, source, search, sort, order, page, limit):
    locked_game(db)
    relation = (select(Operation, Line, Product.name.label("product"))
                .outerjoin(Line, Line.operation_id == Operation.id)
                .outerjoin(Product, Product.id == Line.product_id)
                .join(Shop, Shop.id == Operation.shop_id)
                .add_columns(Shop.name.label("shop_name")))
    if shop:
        relation = relation.where(Operation.shop_id == shop)
    if kind:
        relation = relation.where(Operation.kind == kind)
    if source:
        relation = relation.where(Operation.source == source)
    if search:
        pattern = "%" + search.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%"
        relation = relation.where(or_(
            Product.name.ilike(pattern, escape="!"), Shop.name.ilike(pattern, escape="!"),
            cast(Operation.id, String).ilike(pattern, escape="!"),
        ))
    total = db.scalar(select(func.count()).select_from(relation.subquery()))
    column = {"time": Operation.id, "amount": Operation.amount, "type": Operation.kind}[sort]
    ordering = column.desc() if order == "desc" else column.asc()
    rows = db.execute(relation.order_by(ordering, Operation.id.desc()).offset((page - 1) * limit).limit(limit))
    return {"total": total, "items": [
        {
            **fields(operation, "id", "shop_id", "created", "day", "tick", "kind", "source", "amount", "delta"),
            "shop": shop_name, "product": product,
            "line": fields(line, "qty", "price", "stock_delta", "value_delta") if line else None,
        }
        for operation, line, product, shop_name in rows
    ]}


def automation(db, shop):
    locked_game(db)
    rules = list(db.scalars(select(Rule).where(Rule.shop_id == shop).order_by(Rule.id)))
    events = db.scalars(select(RuleEvent).join(Rule).where(Rule.shop_id == shop)
                        .order_by(RuleEvent.id.desc()).limit(100))
    return {
        "rules": [fields(rule, "id", "product_id", "minimum", "quantity", "maximum", "active", "last_day")
                  for rule in rules],
        "events": [fields(event, "id", "rule_id", "operation_id", "day", "reason",
                          "stock_before", "stock_after", "balance_delta") for event in events],
    }


def adaptation(db, shop, product, page, limit):
    locked_game(db)
    query = select(DemandEvent).where(DemandEvent.shop_id == shop, DemandEvent.product_id == product)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = list(db.scalars(query.order_by(DemandEvent.id.desc()).offset((page - 1) * limit).limit(limit)))
    return {"total": total, "items": [
        fields(row, "id", "product_id", "day", "previous", "current", "available",
               "sold", "expected", "samples", "explanation") for row in rows
    ]}


def reconcile(db):
    locked_game(db)
    differences = []
    balances = dict(db.execute(
        select(Operation.shop_id, func.sum(Operation.delta)).group_by(Operation.shop_id)
    ).all())
    for shop in db.scalars(select(Shop)):
        expected = shop.opening_balance + balances.get(shop.id, ZERO)
        if expected != shop.balance:
            differences.append({"label": f"Баланс точки «{shop.name}»", "expected": expected,
                                "actual": shop.balance})
    ledger_stock = {
        (shop_id, product_id): (quantity, value)
        for shop_id, product_id, quantity, value in db.execute(
            select(Operation.shop_id, Line.product_id, func.sum(Line.stock_delta),
                   func.sum(Line.value_delta)).join(Line).group_by(Operation.shop_id, Line.product_id)
        )
    }
    for stock, name in db.execute(select(Stock, Product.name).join(Product)):
        quantity, value = ledger_stock.pop((stock.shop_id, stock.product_id), (0, ZERO))
        label = f"{name}, точка №{stock.shop_id}"
        if stock.qty != quantity:
            differences.append({"label": f"{label} / количество", "expected": quantity, "actual": stock.qty})
        if stock.value != value:
            differences.append({"label": f"{label} / стоимость", "expected": value, "actual": stock.value})
    for (shop_id, product_id), (quantity, value) in ledger_stock.items():
        differences.append({"label": f"Нет склада для точки №{shop_id}, товар №{product_id}",
                            "expected": f"{quantity} ед. / {value} ₽", "actual": "Нет записи"})
    personal = db.scalar(select(func.coalesce(func.sum(Operation.amount), 0))
                         .where(Operation.kind == "withdraw"))
    actual = db.get(Player, 1).personal
    if personal != actual:
        differences.append({"label": "Личные средства", "expected": personal, "actual": actual})
    return {"ok": not differences, "differences": differences}
