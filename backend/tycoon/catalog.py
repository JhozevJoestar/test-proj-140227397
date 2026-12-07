from decimal import Decimal

from sqlalchemy import select

from .models import AdaptationConfig, Game, Player, Product, Shop, Stock, Demand, START, ZERO

CATALOG = [
    ("Молоко", "Молочные", "milk", 55, 85, "1.25", 1),
    ("Хлеб", "Пекарня", "bread", 29, 49, "1.35", 1),
    ("Яйца", "Молочные", "egg", 75, 115, "0.95", 1),
    ("Яблоки", "Овощи и фрукты", "apple", 39, 68, "1.15", 1),
    ("Вода", "Напитки", "water", 19, 38, "1.30", 1),
    ("Чай", "Бакалея", "tea", 65, 110, "0.70", 1),
    ("Рис", "Бакалея", "rice", 58, 95, "0.85", 1),
    ("Шоколад", "Сладости", "candy", 46, 79, "1.05", 1),
    ("Печенье", "Сладости", "cookie", 40, 69, "1.00", 1),
    ("Картофель", "Овощи и фрукты", "potato", 25, 44, "1.10", 1),
    ("Сыр", "Молочные", "milk", 115, 179, "0.85", 2),
    ("Кофе", "Бакалея", "tea", 135, 215, "0.75", 2),
    ("Сок", "Напитки", "water", 60, 99, "0.95", 2),
    ("Орехи", "Бакалея", "potato", 95, 155, "0.70", 2),
    ("Круассан", "Пекарня", "bread", 45, 80, "1.05", 2),
    ("Мёд", "Бакалея", "rice", 110, 179, "0.65", 3),
    ("Гранола", "Бакалея", "rice", 90, 149, "0.80", 3),
    ("Джем", "Сладости", "candy", 83, 135, "0.75", 3),
]


def add_shop(db, name, day, opening=ZERO):
    shop = Shop(game_id=1, name=name, balance=opening, opening_balance=opening, opened_day=day)
    db.add(shop)
    db.flush()
    for product in db.scalars(select(Product)):
        db.add(Stock(shop_id=shop.id, product_id=product.id, qty=0, value=ZERO,
                     price=product.retail, active=True))
    db.flush()
    for product in db.scalars(select(Product)):
        db.add(Demand(shop_id=shop.id, product_id=product.id))
    return shop


def seed(db):
    if db.get(Game, 1) is not None:
        return
    db.add(Player(id=1, name="Владелец", personal=ZERO))
    for name, category, icon, cost, retail, base, tier in CATALOG:
        db.add(Product(name=name, category=category, icon=icon, cost=Decimal(cost),
                       retail=Decimal(retail), base=Decimal(base), tier=tier))
    db.flush()
    db.add(Game(id=1, player_id=1, day=1, tick=0, stage=1))
    db.flush()
    db.add(AdaptationConfig(id=1, alpha=Decimal("0.25"), minimum=Decimal("0.55"), maximum=Decimal("1.65")))
    add_shop(db, "У дома", 1, START)
