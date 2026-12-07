from decimal import Decimal, ROUND_HALF_UP
from random import Random

from fastapi import HTTPException
from sqlalchemy import select

from .catalog import add_shop
from .models import (
    AdaptationConfig, Day, Demand, DemandEvent, Game, Line, Operation, Player, Product,
    Receipt, Rule, RuleEvent, Shop, Stock, ZERO,
)

D = Decimal
CENT = D("0.01")
PRECISION = D("0.0001")
ONE = D("1")
CAPACITY = {1: 500, 2: 1600, 3: 4000}
TRAFFIC = {1: 5, 2: 9, 3: 12}
RENT = {1: D("45"), 2: D("115"), 3: D("175")}
UPGRADE_DAY = 8
UPGRADE_COST = D("8000")
BRANCH_DAY = 22
BRANCH_COST = D("12000")
BRANCH_FLOAT = D("6000")
MAX_SHOPS = 5


def money(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def factor(value):
    return value.quantize(PRECISION, rounding=ROUND_HALF_UP)


def require(ok, message, status=409):
    if not ok:
        raise HTTPException(status, message)


class Economy:
    def __init__(self, db):
        self.db = db
        # A single game exists per installation. Serialize all writes, including retries.
        self.game = db.scalar(select(Game).where(Game.id == 1).with_for_update())
        require(self.game, "Игра не подготовлена. Примените миграции.", 503)
        self.player = db.get(Player, self.game.player_id)
        self.adaptation = db.get(AdaptationConfig, 1)
        self.shops = {item.id: item for item in db.scalars(select(Shop))}
        self.products = {item.id: item for item in db.scalars(select(Product).order_by(Product.id))}
        self.stocks = {(item.shop_id, item.product_id): item for item in db.scalars(select(Stock))}
        self.stock_totals = dict.fromkeys(self.shops, 0)
        for stock in self.stocks.values():
            self.stock_totals[stock.shop_id] += stock.qty
        self.rules = {(item.shop_id, item.product_id): item for item in db.scalars(select(Rule))}
        self.demand = {(item.shop_id, item.product_id): item for item in db.scalars(select(Demand))}

    def once(self, key, signature, action):
        prior = self.db.get(Receipt, key)
        if prior:
            require(prior.signature == signature, "Ключ операции уже использован для другого запроса.")
            return {"day": prior.day, "replayed": True}
        action()
        self.db.add(Receipt(key=key, signature=signature, day=self.game.day))
        return {"day": self.game.day, "replayed": False}

    def shop(self, shop_id):
        shop = self.shops.get(shop_id)
        require(shop, "Торговая точка не найдена.", 404)
        return shop

    def item(self, shop_id, product_id):
        self.shop(shop_id)
        product = self.products.get(product_id)
        require(product, "Товар не найден.", 404)
        require(product.tier <= self.game.stage, "Товар откроется на следующем этапе развития.")
        return product, self.stocks[shop_id, product_id]

    def record(self, shop, kind, delta, *, source="manual", line=None):
        require(shop.balance + delta >= ZERO, "Недостаточно денег на счёте торговой точки.")
        shop.balance += delta
        self.game.tick += 1
        operation = Operation(shop_id=shop.id, day=self.game.day, tick=self.game.tick,
                              kind=kind, source=source, amount=abs(delta), delta=delta)
        if line is not None:
            operation.line_items.append(line)
        self.db.add(operation)
        return operation

    def buy(self, shop_id, product_id, qty, *, automatic=False):
        product, stock = self.item(shop_id, product_id)
        shop = self.shop(shop_id)
        require(stock.active, "Включите товар в ассортимент.")
        require(self.stock_totals[shop_id] + qty <= CAPACITY[self.game.stage],
                "На складе недостаточно места.")
        amount = product.cost * qty
        operation = self.record(
            shop, "auto_buy" if automatic else "buy", -amount,
            source="automatic" if automatic else "manual",
            line=Line(product_id=product_id, qty=qty, price=product.cost, stock_delta=qty,
                      value_delta=amount),
        )
        stock.qty += qty
        stock.value += amount
        self.stock_totals[shop_id] += qty
        if not automatic:
            self.check_rule(shop, product, stock)
        return operation

    def sell(self, shop_id, product_id, qty, *, automatic=False):
        product, stock = self.item(shop_id, product_id)
        shop = self.shop(shop_id)
        require(stock.active, "Включите товар в ассортимент.")
        require(qty <= stock.qty, "Недостаточно товара на складе.")
        cogs = stock.value if qty == stock.qty else money(stock.value * qty / stock.qty)
        revenue = stock.price * qty
        self.record(shop, "sell", revenue, source="automatic" if automatic else "manual",
                    line=Line(product_id=product_id, qty=qty, price=stock.price,
                              stock_delta=-qty, value_delta=-cogs))
        stock.qty -= qty
        stock.value -= cogs
        self.stock_totals[shop_id] -= qty
        self.check_rule(shop, product, stock)
        return revenue, cogs

    def update_item(self, shop_id, product_id, price, active):
        product, stock = self.item(shop_id, product_id)
        stock.price, stock.active = price, active
        self.check_rule(self.shop(shop_id), product, stock)

    def set_rule(self, shop_id, product_id, minimum, quantity, maximum, active):
        product, stock = self.item(shop_id, product_id)
        key = (shop_id, product_id)
        rule = self.rules.get(key)
        if rule is None:
            rule = Rule(shop_id=shop_id, product_id=product_id)
            self.db.add(rule)
            self.rules[key] = rule
        rule.minimum, rule.quantity, rule.maximum, rule.active = minimum, quantity, maximum, active
        self.db.flush()
        self.check_rule(self.shop(shop_id), product, stock)

    def check_rule(self, shop, product, stock):
        rule = self.rules.get((shop.id, product.id))
        if (rule is None or not rule.active or not stock.active or stock.qty >= rule.minimum
                or rule.last_day == self.game.day):
            return
        rule.last_day = self.game.day
        before = stock.qty
        amount = product.cost * rule.quantity
        condition = f"Остаток {before} ниже порога {rule.minimum}"
        operation = None
        if amount > rule.maximum:
            result = "превышен лимит суммы"
        elif amount > shop.balance:
            result = "недостаточно средств"
        elif self.stock_totals[shop.id] + rule.quantity > CAPACITY[self.game.stage]:
            result = "недостаточно места на складе"
        else:
            operation = self.buy(shop.id, product.id, rule.quantity, automatic=True)
            result = f"закуплено {rule.quantity} ед."
        self.db.add(RuleEvent(rule_id=rule.id, operation=operation, day=self.game.day,
                              reason=f"{condition}: {result}", stock_before=before,
                              stock_after=stock.qty, balance_delta=-amount if operation else ZERO))

    def withdraw(self, shop_id, amount):
        self.record(self.shop(shop_id), "withdraw", -amount)
        self.player.personal += amount

    def transfer(self, shop_id, target_id, amount):
        require(shop_id != target_id, "Выберите другую торговую точку.")
        origin, target = self.shop(shop_id), self.shop(target_id)
        self.record(origin, "transfer", -amount)
        self.record(target, "transfer", amount)

    def upgrade(self):
        require(self.game.stage == 1, "Ларёк уже развит до магазина.")
        require(self.game.day >= UPGRADE_DAY, f"Улучшение доступно с {UPGRADE_DAY}-го дня.")
        self.record(self.shops[min(self.shops)], "expand", -UPGRADE_COST)
        self.game.stage = 2

    def branch(self, name):
        require(self.game.stage >= 2 and self.game.day >= BRANCH_DAY,
                f"Филиалы доступны магазину с {BRANCH_DAY}-го дня.")
        require(len(self.shops) < MAX_SHOPS, "Достигнут лимит торговых точек.")
        require(all(shop.name != name for shop in self.shops.values()), "Название уже используется.")
        origin = self.shops[min(self.shops)]
        require(origin.balance >= BRANCH_COST + BRANCH_FLOAT, "Недостаточно средств на открытие филиала.")
        self.record(origin, "expand", -BRANCH_COST)
        branch = add_shop(self.db, name, self.game.day)
        self.shops[branch.id] = branch
        self.transfer(origin.id, branch.id, BRANCH_FLOAT)
        self.game.stage = 3

    def reset_demand(self, shop_id):
        self.shop(shop_id)
        for (shop, product), state in self.demand.items():
            if shop == shop_id:
                self.db.add(DemandEvent(shop_id=shop, product_id=product, day=self.game.day,
                                        previous=state.factor, current=ONE, samples=0,
                                        explanation="Ручной сброс к исходному коэффициенту."))
                state.factor = state.velocity = state.frequency = ONE
                state.samples = 0

    def observe(self, stock, expected, available, sold):
        # A stockout censors the observation, including days that start without stock.
        if available < 1 or sold >= available:
            return
        state = self.demand[stock.shop_id, stock.product_id]
        alpha = self.adaptation.alpha
        ratio = min(D("2"), D(sold) / expected)
        purchase = ONE if sold else D("0")
        previous = state.factor
        old_velocity = state.velocity
        state.velocity = factor((ONE - alpha) * old_velocity + alpha * ratio)
        state.frequency = factor((ONE - alpha) * state.frequency + alpha * purchase)
        trend = state.velocity - old_velocity
        target = D("0.75") * state.velocity + D("0.25") * state.frequency + D("0.25") * trend
        state.factor = factor(max(self.adaptation.minimum, min(self.adaptation.maximum, target)))
        state.samples += 1
        explanation = (
            f"Продано {sold} из {available} доступных. Норма {expected:.2f} ед. "
            f"Темп {state.velocity:.3f}, частота {state.frequency:.3f}, динамика {trend:+.3f}."
        )
        self.db.add(DemandEvent(shop_id=stock.shop_id, product_id=stock.product_id,
                                day=self.game.day, previous=previous, current=state.factor,
                                available=available, sold=sold, expected=factor(expected),
                                samples=state.samples, explanation=explanation))

    def simulate(self, days):
        for _ in range(days):
            for shop in self.shops.values():
                self.simulate_shop(shop)
            self.game.day += 1
            self.game.tick = 0

    def simulate_shop(self, shop):
        rng = Random(f"{self.game.day}:{shop.id}")
        buyers = 0
        revenue = cogs = ZERO
        for product in self.products.values():
            stock = self.stocks[shop.id, product.id]
            if product.tier > self.game.stage or not stock.active:
                continue
            self.check_rule(shop, product, stock)
            available = stock.qty
            if not available:
                continue
            state = self.demand[shop.id, product.id]
            price_effect = max(D("0.03"), min(D("2"), (product.retail / stock.price) ** 2))
            expected = product.base * TRAFFIC[self.game.stage] * price_effect
            season = D("1.15") if self.game.day % 7 in (6, 0) else D("0.96")
            noise = D(rng.randrange(55, 146)) / 100
            requested = int(expected * season * noise * state.factor + D(rng.randrange(100)) / 100)
            sold = min(requested, available)
            if sold:
                earned, cost = self.sell(shop.id, product.id, sold, automatic=True)
                revenue += earned
                cogs += cost
                buyers += (sold + 1) // 2
            self.observe(stock, expected, available, sold)
        operating = min(RENT[self.game.stage], shop.balance)
        if operating:
            self.record(shop, "expense", -operating, source="automatic")
        self.db.add(Day(shop_id=shop.id, day=self.game.day, buyers=buyers,
                        revenue=revenue, cogs=cogs, operating=operating))
