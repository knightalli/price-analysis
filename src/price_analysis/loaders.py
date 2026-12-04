import io
import csv
import pandas as pd

from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

from price_analysis.models import LoadResult, PriceRecord
from price_analysis.exceptions import PriceLoadError, MissingColumnError


def read_records(fileobj: BinaryIO, filename: str) -> Iterator[PriceRecord]:
    """Получает файл и построчно читает его"""
    suffix = Path(filename).suffix.lower()
    if suffix == ".csv":
        text = io.TextIOWrapper(fileobj, encoding = "utf-8")
        reader = csv.DictReader(text)
        missing = {"sku", "name", "price"} - set(reader.fieldnames or [])
        if missing:
           raise MissingColumnError(filename, missing)
        for lineno, row in enumerate(reader, start = 2):
            try:
                raw_cost = row.get("cost")
                cost = float(raw_cost) if raw_cost else None
                record = PriceRecord(sku=row["sku"], name=row["name"],
                                     price=float(row["price"]), cost=cost, source=filename)
            except ValueError as exc:
                raise PriceLoadError(filename, f"неправильный формат: {exc}", lineno)
            yield record
    elif suffix == ".xlsx":
        frame = pd.read_excel(fileobj)
        missing = {"sku", "name", "price"} - set(frame.columns)
        if missing:
            raise MissingColumnError(filename, missing)
        for lineno, excel_row in enumerate(frame.itertuples(index = False), start = 2):
            try:
                record = PriceRecord(sku=str(excel_row.sku), name=str(excel_row.name),
                                     price=float(str(excel_row.price)), source=filename)
            except ValueError as exc:
                raise PriceLoadError(filename, f"неправильный формат: {exc}", lineno)
            yield record
    else:
        raise PriceLoadError(filename, f"Неподдерживаемый формат файла")


def load_price_list(fileobj: BinaryIO, filename: str) -> LoadResult:
    """Принимает файл и возвращает записи и предупреждения о повторении"""
    records, warnings, seen = {}, [], set()
    for record in read_records(fileobj, filename):
        if record.sku in seen:
            warnings.append(f"Дубль SKU {record.sku}")
            continue
        seen.add(record.sku)
        records[record.sku] = record
    return LoadResult(records = records, warnings = warnings)


def load_price_list_path(path: str) -> LoadResult:
    """Версия для тестирования функционала через локальный путь"""
    with open(path, "rb") as file:
        return load_price_list(file, Path(path).name)


if __name__ == "__main__":
    print(load_price_list_path("../../data/shop.csv"))
    print(load_price_list_path("../../data/competitor_b.xlsx"))

    # shop = load_price_list_path("../../data/shop.csv")
    # comp = load_price_list_path("../../data/competitor_a.csv")
    #
    # print(set(shop.records) & set(comp.records))
    # print(set(shop.records) - set(comp.records))
    # print(set(comp.records) - set(shop.records))