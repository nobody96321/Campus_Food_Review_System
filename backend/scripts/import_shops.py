import argparse
import csv
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import asin, cos, radians, sin, sqrt
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Category, Shop


MAX_DISTANCE_M = 2_000
EARTH_RADIUS_M = 6_371_008.8
FIELDS = {"name", "category", "address", "business_hours", "lng", "lat", "coord_system", "source_url", "status"}


@dataclass(frozen=True)
class ConfirmedShop:
    line_number: int
    name: str
    category: str
    address: str
    business_hours: str | None
    lng: Decimal
    lat: Decimal
    distance_m: float


def coordinate(value: str, limit: int) -> Decimal:
    try:
        number = Decimal(value)
        if number.is_finite() and -limit <= number <= limit and number == number.quantize(Decimal("0.000001")):
            return number
    except InvalidOperation:
        pass
    raise ValueError(f"坐标须在 ±{limit} 范围内且最多保留 6 位小数。")


def distance_m(lng1: Decimal, lat1: Decimal, lng2: Decimal, lat2: Decimal) -> float:
    lng1, lat1, lng2, lat2 = map(radians, (lng1, lat1, lng2, lat2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 2 * EARTH_RADIUS_M * asin(sqrt(min(1, a)))


def row_value(row: dict, key: str, *, max_length: int, required: bool = True) -> str:
    value = (row[key] or "").strip()
    if len(value) > max_length or (required and not value):
        raise ValueError(f"{key} 须填写有效内容，最长 {max_length} 字。")
    return value


def parse_confirmed(row: dict, line_number: int, gate_lng: Decimal, gate_lat: Decimal) -> ConfirmedShop:
    if (row["coord_system"] or "").strip().upper() != "GCJ-02":
        raise ValueError("门店坐标系须为 GCJ-02（高德）。")
    source = urlsplit((row["source_url"] or "").strip())
    if source.scheme not in {"http", "https"} or not source.hostname or source.username or source.password:
        raise ValueError("须记录可核对的 HTTP 或 HTTPS 来源链接。")
    lng = coordinate(row_value(row, "lng", max_length=20), 180)
    lat = coordinate(row_value(row, "lat", max_length=20), 90)
    distance = distance_m(gate_lng, gate_lat, lng, lat)
    if distance > MAX_DISTANCE_M:
        raise ValueError(f"距离 {distance:.1f} 米，超过 2,000 米。")
    return ConfirmedShop(
        line_number=line_number,
        name=row_value(row, "name", max_length=100),
        category=row_value(row, "category", max_length=40),
        address=row_value(row, "address", max_length=255),
        business_hours=row_value(row, "business_hours", max_length=120, required=False) or None,
        lng=lng,
        lat=lat,
        distance_m=distance,
    )


def load_confirmed(path: Path, gate_lng: Decimal, gate_lat: Decimal) -> tuple[list[ConfirmedShop], int]:
    rows = []
    skipped = 0
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        missing = FIELDS.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV 缺少列：{', '.join(sorted(missing))}。")
        for row in reader:
            status = (row["status"] or "").strip().lower()
            if status in {"pending", "rejected"}:
                skipped += 1
                continue
            if status != "confirmed":
                raise ValueError(f"第 {reader.line_num} 行：status 须为 pending、confirmed 或 rejected。")
            try:
                rows.append(parse_confirmed(row, reader.line_num, gate_lng, gate_lat))
            except ValueError as exc:
                raise ValueError(f"第 {reader.line_num} 行：{exc}") from None
    return rows, skipped


def import_shops(rows: list[ConfirmedShop], *, check_only: bool) -> tuple[int, int]:
    inserted = 0
    duplicates = 0
    with SessionLocal.begin() as db:
        categories = dict(db.execute(select(Category.name, Category.id)).all())
        existing = set(db.execute(select(Shop.name, Shop.address)).tuples())
        for candidate in rows:
            category_id = categories.get(candidate.category)
            if category_id is None:
                raise ValueError(f"第 {candidate.line_number} 行：餐饮分类未预置：{candidate.category}。")
            key = (candidate.name, candidate.address)
            label = f"{candidate.name}，距正门 {round(candidate.distance_m)} 米"
            if key in existing:
                duplicates += 1
                print(f"跳过已有店铺：{label}")
                continue
            if not check_only:
                db.add(Shop(
                    name=candidate.name,
                    address=candidate.address,
                    business_hours=candidate.business_hours,
                    category_id=category_id,
                    lng=candidate.lng,
                    lat=candidate.lat,
                    status="published",
                ))
            existing.add(key)
            inserted += 1
            print(label)
    return inserted, duplicates


def main() -> None:
    parser = argparse.ArgumentParser(description="校验和导入人工确认的校园周边门店。")
    parser.add_argument("path", type=Path, help="校核后的 UTF-8 CSV")
    parser.add_argument("--gate-lng", required=True, help="人工确认的正门 GCJ-02 经度")
    parser.add_argument("--gate-lat", required=True, help="人工确认的正门 GCJ-02 纬度")
    parser.add_argument("--check-only", action="store_true", help="校验文件和分类，预览距离")
    args = parser.parse_args()

    try:
        gate_lng = coordinate(args.gate_lng, 180)
        gate_lat = coordinate(args.gate_lat, 90)
        rows, skipped = load_confirmed(args.path, gate_lng, gate_lat)
        if not rows:
            print(f"没有已确认的门店，跳过 {skipped} 行候选。")
            return
        inserted, duplicates = import_shops(rows, check_only=args.check_only)
    except (OSError, ValueError, csv.Error) as exc:
        raise SystemExit(str(exc)) from None

    action = "可导入" if args.check_only else "已导入或上架"
    print(f"{action} {inserted} 家，跳过 {duplicates} 家已有店铺和 {skipped} 行未确认或排除的候选。")


if __name__ == "__main__":
    main()
