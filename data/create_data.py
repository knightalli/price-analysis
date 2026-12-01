import argparse
import csv
import random
from pathlib import Path

import pandas as pd

WORDS = ["Кофемашина", "Чайник", "Тостер", "Микроволновка", "Блендер", "Пылесос", "Утюг", "Фен", "Мультиварка", "Хлебопечка"]
BRANDS = ["Bosch", "Samsung", "Tefal", "Delonghi", "Philips", "LG", "Moulinex", "Polaris", "Redmond", "Vitek"]


def make_products(n: int, rng: random.Random) -> list[dict]:
    """Формирование нашего каталога"""
    products = []
    for i in range(n):
        cost = rng.randint(500, 30000)
        products.append({
            "sku": f"B-{i:04d}",
            "name": f"{rng.choice(WORDS)} {rng.choice(BRANDS)} {i}",
            "cost": cost,
            "own_price": int(cost * rng.uniform(1.3, 1.8)),
        })
    return products


def write_csv(path: Path, rows: list[dict], with_cost: bool = False):
    fields = ["sku", "name", "price"] + (["cost"] if with_cost else [])
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def jitter(rng: random.Random, lo: float, hi: float):
    return rng.uniform(lo, hi)


def covered(products, rng, coverage: float):
    """Выбираем часть каталога"""
    return [p for p in products if rng.random() < coverage]


def scenario_normal(products, rng, coverage: float = 0.8):
    """Создание конкурента с ценой с разницей в 5%"""
    return [{"sku": p["sku"], "name": p["name"], "price": int(p["own_price"] * jitter(rng, 0.95, 1.05))}
            for p in covered(products, rng, coverage)]


def scenario_dumper(products, rng, coverage: float = 0.7):
    """Создание строк с дэмпингом"""
    rows = []
    for p in covered(products, rng, coverage):
        factor = 0.60 if rng.random() < 0.15 else jitter(rng, 0.95, 1.05)
        rows.append({"sku": p["sku"], "name": p["name"], "price": int(p["own_price"] * factor)})
    return rows


def scenario_down_segment(products, rng, down_skus: set, coverage: float = 0.8):
    """Создание файлов для проверки падения рынка"""
    return [{"sku": p["sku"], "name": p["name"],
             "price": int(p["own_price"] * (jitter(rng, 0.67, 0.73) if p["sku"] in down_skus else jitter(rng, 0.95, 1.05)))}
            for p in covered(products, rng, coverage)]


def scenario_market_up(products, rng, coverage: float = 0.5):
    """Создание строк с подъемом рынка"""
    return [{"sku": p["sku"], "name": p["name"], "price": int(p["own_price"] * jitter(rng, 1.17, 1.23))}
            for p in covered(products, rng, coverage)]


def scenario_sparse(products, rng):
    """Создание строк, где у конкурента есть собственные уникальные товары"""
    rows = [{"sku": p["sku"], "name": p["name"], "price": int(p["own_price"] * jitter(rng, 0.95, 1.05))}
            for p in products if rng.random() < 0.4]
    for i in range(len(products) // 10):
        rows.append({"sku": f"E-{i:04d}", "name": f"Эксклюзив конкурента {i}", "price": rng.randint(500, 30000)})
    return rows


def scenario_messy(products, rng):
    """Создание строк с ошибками"""
    rows = [{"sku": p["sku"], "name": p["name"], "price": int(p["own_price"] * jitter(rng, 0.9, 1.1))}
            for p in products[: max(10, len(products) // 5)]]
    rows.append(rows[2].copy())
    rows.append(rows[5].copy())
    rows.append({"sku": "B-7777", "name": "Битая строка", "price": "не число"})
    rows.append({"sku": "", "name": "Пустой SKU", "price": 1000})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=1000, help="количество товаров в прайсе магазина")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent / "generated", help="куда складывать файлы")
    parser.add_argument("--seed", type=int, default=42, help="seed для воспроизводимости")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    products = make_products(args.n, rng)

    write_csv(args.out / "shop.csv", [{"sku": p["sku"], "name": p["name"], "price": p["own_price"], "cost": p["cost"]}
               for p in products], with_cost=True)

    write_csv(args.out / "comp_a_normal.csv", scenario_normal(products, rng))
    write_csv(args.out / "comp_b_dumper.csv", scenario_dumper(products, rng))
    down_skus = {p["sku"] for p in products if rng.random() < 0.25}
    for i in range(1, 4):
        write_csv(args.out / f"comp_c{i}_down.csv",
                  scenario_down_segment(products, rng, down_skus))
    write_csv(args.out / "comp_d_market_up.csv", scenario_market_up(products, rng))
    write_csv(args.out / "comp_e_sparse.csv", scenario_sparse(products, rng))

    messy = scenario_messy(products, rng)
    pd.DataFrame(messy).to_excel(args.out / "comp_f_messy.xlsx", index=False)

    print(f"Сгенерировано {args.n} товаров, seed={args.seed}")
    for path in sorted(args.out.iterdir()):
        print(f"  {path.name}: {path.stat().st_size} байт")


if __name__ == "__main__":
    main()
