from decimal import Decimal

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, Numeric,
    String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import DeclarativeBase, mapped_column, relationship

Money = Numeric(18, 2)
Factor = Numeric(7, 4)
ZERO = Decimal("0.00")
START = Decimal("18000.00")


class Base(DeclarativeBase):
    pass


class Player(Base):
    __tablename__ = "players"
    id = mapped_column(Integer, primary_key=True)
    name = mapped_column(String(60), nullable=False)
    personal = mapped_column(Money, nullable=False, default=ZERO)
    __table_args__ = (CheckConstraint("personal >= 0"),)


class Game(Base):
    __tablename__ = "game"
    id = mapped_column(Integer, primary_key=True)
    player_id = mapped_column(ForeignKey("players.id"), nullable=False, unique=True)
    day = mapped_column(Integer, nullable=False, default=1)
    tick = mapped_column(Integer, nullable=False, default=0)
    stage = mapped_column(Integer, nullable=False, default=1)
    __table_args__ = (CheckConstraint("stage BETWEEN 1 AND 3 AND day >= 1 AND tick >= 0"),)


class Shop(Base):
    __tablename__ = "shops"
    id = mapped_column(Integer, primary_key=True)
    game_id = mapped_column(ForeignKey("game.id"), nullable=False, index=True)
    name = mapped_column(String(60), nullable=False)
    balance = mapped_column(Money, nullable=False)
    opening_balance = mapped_column(Money, nullable=False)
    opened_day = mapped_column(Integer, nullable=False)
    __table_args__ = (
        CheckConstraint("balance >= 0 AND opening_balance >= 0 AND opened_day >= 1"),
        UniqueConstraint("game_id", "name"),
    )


class Product(Base):
    __tablename__ = "products"
    id = mapped_column(Integer, primary_key=True)
    name = mapped_column(String(60), nullable=False, unique=True)
    category = mapped_column(String(40), nullable=False)
    icon = mapped_column(String(24), nullable=False)
    cost = mapped_column(Money, nullable=False)
    retail = mapped_column(Money, nullable=False)
    base = mapped_column(Factor, nullable=False)
    tier = mapped_column(Integer, nullable=False)
    __table_args__ = (CheckConstraint("cost > 0 AND retail > 0 AND base > 0 AND tier BETWEEN 1 AND 3"),)


class Stock(Base):
    __tablename__ = "stocks"
    shop_id = mapped_column(ForeignKey("shops.id"), primary_key=True)
    product_id = mapped_column(ForeignKey("products.id"), primary_key=True)
    qty = mapped_column(Integer, nullable=False, default=0)
    value = mapped_column(Money, nullable=False, default=ZERO)
    price = mapped_column(Money, nullable=False)
    active = mapped_column(Boolean, nullable=False, default=True)
    __table_args__ = (CheckConstraint("qty >= 0 AND value >= 0 AND price > 0 AND (qty > 0 OR value = 0)"),)


class Operation(Base):
    __tablename__ = "operations"
    id = mapped_column(Integer, primary_key=True)
    shop_id = mapped_column(ForeignKey("shops.id"), nullable=False)
    created = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    day = mapped_column(Integer, nullable=False)
    tick = mapped_column(Integer, nullable=False)
    kind = mapped_column(String(20), nullable=False)
    source = mapped_column(String(12), nullable=False)
    amount = mapped_column(Money, nullable=False)
    delta = mapped_column(Money, nullable=False)
    line_items = relationship("Line")
    __table_args__ = (
        Index("ix_ops_shop_id", "shop_id", "id"),
        Index("ix_ops_kind_day", "kind", "day"),
        UniqueConstraint("day", "tick"),
        CheckConstraint("amount > 0 AND (delta = amount OR delta = -amount)"),
        CheckConstraint("day >= 1 AND tick >= 1"),
        CheckConstraint("kind IN ('buy', 'sell', 'expense', 'withdraw', 'expand', 'auto_buy', 'transfer')"),
        CheckConstraint("kind = 'transfer' OR (kind = 'sell' AND delta > 0) OR (kind <> 'sell' AND delta < 0)"),
        CheckConstraint("source IN ('manual', 'automatic')"),
    )


class Line(Base):
    __tablename__ = "operation_lines"
    operation_id = mapped_column(ForeignKey("operations.id"), primary_key=True)
    product_id = mapped_column(ForeignKey("products.id"), primary_key=True, index=True)
    qty = mapped_column(Integer, nullable=False)
    price = mapped_column(Money, nullable=False)
    stock_delta = mapped_column(Integer, nullable=False)
    value_delta = mapped_column(Money, nullable=False)
    __table_args__ = (CheckConstraint("qty > 0 AND price > 0 AND (stock_delta = qty OR stock_delta = -qty)"),)


class Rule(Base):
    __tablename__ = "rules"
    id = mapped_column(Integer, primary_key=True)
    shop_id = mapped_column(Integer, nullable=False)
    product_id = mapped_column(Integer, nullable=False)
    minimum = mapped_column(Integer, nullable=False)
    quantity = mapped_column(Integer, nullable=False)
    maximum = mapped_column(Money, nullable=False)
    active = mapped_column(Boolean, nullable=False)
    last_day = mapped_column(Integer)
    __table_args__ = (
        UniqueConstraint("shop_id", "product_id"),
        CheckConstraint("minimum > 0 AND quantity > 0 AND maximum > 0"),
    )


class RuleEvent(Base):
    __tablename__ = "rule_events"
    id = mapped_column(Integer, primary_key=True)
    rule_id = mapped_column(ForeignKey("rules.id"), nullable=False, index=True)
    operation_id = mapped_column(ForeignKey("operations.id"))
    operation = relationship(Operation)
    day = mapped_column(Integer, nullable=False)
    reason = mapped_column(String(180), nullable=False)
    stock_before = mapped_column(Integer, nullable=False)
    stock_after = mapped_column(Integer, nullable=False)
    balance_delta = mapped_column(Money, nullable=False)


class AdaptationConfig(Base):
    __tablename__ = "adaptation_config"
    id = mapped_column(ForeignKey("game.id"), primary_key=True)
    alpha = mapped_column(Factor, nullable=False)
    minimum = mapped_column(Factor, nullable=False)
    maximum = mapped_column(Factor, nullable=False)
    __table_args__ = (
        CheckConstraint("alpha > 0 AND alpha <= 1 AND minimum BETWEEN 0.55 AND 1 AND maximum BETWEEN 1 AND 1.65"),
    )


class Demand(Base):
    __tablename__ = "demand"
    shop_id = mapped_column(Integer, primary_key=True)
    product_id = mapped_column(Integer, primary_key=True)
    factor = mapped_column(Factor, nullable=False, default=Decimal("1"))
    velocity = mapped_column(Factor, nullable=False, default=Decimal("1"))
    frequency = mapped_column(Factor, nullable=False, default=Decimal("1"))
    samples = mapped_column(Integer, nullable=False, default=0)
    __table_args__ = (CheckConstraint("factor BETWEEN 0.55 AND 1.65 AND samples >= 0"),)


class DemandEvent(Base):
    __tablename__ = "demand_events"
    id = mapped_column(Integer, primary_key=True)
    shop_id = mapped_column(Integer, nullable=False)
    product_id = mapped_column(Integer, nullable=False)
    day = mapped_column(Integer, nullable=False)
    previous = mapped_column(Factor, nullable=False)
    current = mapped_column(Factor, nullable=False)
    available = mapped_column(Integer)
    sold = mapped_column(Integer)
    expected = mapped_column(Factor)
    samples = mapped_column(Integer, nullable=False)
    explanation = mapped_column(Text, nullable=False)
    __table_args__ = (Index("ix_demand_events_shop_id", "shop_id", "id"),)


class Day(Base):
    __tablename__ = "days"
    shop_id = mapped_column(ForeignKey("shops.id"), primary_key=True)
    day = mapped_column(Integer, primary_key=True)
    buyers = mapped_column(Integer, nullable=False)
    revenue = mapped_column(Money, nullable=False)
    cogs = mapped_column(Money, nullable=False)
    operating = mapped_column(Money, nullable=False)


class Receipt(Base):
    __tablename__ = "receipts"
    key = mapped_column(String(36), primary_key=True)
    signature = mapped_column(Text, nullable=False)
    day = mapped_column(Integer, nullable=False)


for model in (Rule, Demand, DemandEvent):
    model.__table__.append_constraint(ForeignKeyConstraint(
        ["shop_id", "product_id"], ["stocks.shop_id", "stocks.product_id"]
    ))
