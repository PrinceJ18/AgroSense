import csv
import math
import re
from datetime import datetime, date


HEADER_ALIASES = {
    "state": ["state", "state name"],
    "district": ["district", "district name"],
    "mandi_name": ["market", "market name", "mandi", "mandi name"],
    "commodity": ["commodity", "commodity name"],
    "variety": ["variety", "variety name"],
    "grade": ["grade", "quality"],
    "arrival_date": [
        "arrival date", "arrival_date", "reported date", "date"
    ],
    "min_price": [
        "min price", "min_price", "minimum price",
        "min price rs quintal"
    ],
    "max_price": [
        "max price", "max_price", "maximum price",
        "max price rs quintal"
    ],
    "modal_price": [
        "modal price", "modal_price", "model price",
        "modal price rs quintal"
    ],
}


def normalize_header(value):
    value = str(value or "").strip().lower()
    value = value.replace("_x0020_", " ")
    value = value.replace("_", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def map_headers(fieldnames):
    normalized = {
        normalize_header(name): name
        for name in (fieldnames or [])
    }

    mapping = {}

    for target, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            key = normalize_header(alias)
            if key in normalized:
                mapping[target] = normalized[key]
                break

    required = [
        "state", "district", "mandi_name", "commodity",
        "arrival_date", "min_price", "max_price", "modal_price"
    ]

    missing = [name for name in required if name not in mapping]

    if missing:
        raise ValueError(
            "Missing required market-price columns: "
            + ", ".join(missing)
        )

    return mapping


def detect_delimiter(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        sample = file.read(8192)

    try:
        return csv.Sniffer().sniff(
            sample, delimiters=",\t;|"
        ).delimiter
    except csv.Error:
        first_line = sample.splitlines()[0] if sample else ""
        return "\t" if first_line.count("\t") > first_line.count(",") else ","


def parse_date(value):
    value = str(value or "").strip()

    formats = [
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%d/%m/%y",
        "%d-%b-%Y",
        "%d %b %Y",
    ]

    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass

    raise ValueError(f"Unsupported arrival date: {value}")


def parse_price(value):
    value = str(value or "").strip().replace(",", "")

    if not value or value.lower() in (
        "na", "n/a", "nr", "-", "null"
    ):
        raise ValueError("Price is missing or not reported")

    try:
        number = float(value)
    except ValueError:
        raise ValueError(f"Invalid price: {value}")

    if not math.isfinite(number) or number <= 0:
        raise ValueError("Price must be a finite number greater than zero")

    return number


def normalize_row(row, mapping):
    def get(field):
        column = mapping.get(field)
        return str(row.get(column, "") or "").strip()

    state = get("state")

    if state.lower() not in (
        "madhya pradesh", "madhya pradesh state", "mp"
    ):
        return None, "outside_madhya_pradesh"

    commodity = get("commodity")
    district = get("district")
    mandi = get("mandi_name")

    if not commodity or not district or not mandi:
        raise ValueError(
            "Commodity, district and market are required"
        )

    arrival_date = parse_date(get("arrival_date"))

    if arrival_date > date.today():
        raise ValueError("Arrival date cannot be in the future")

    minimum = parse_price(get("min_price"))
    maximum = parse_price(get("max_price"))
    modal = parse_price(get("modal_price"))

    if not minimum <= modal <= maximum:
        raise ValueError(
            "Expected minimum <= modal <= maximum"
        )

    return {
        "commodity": commodity,
        "state": "Madhya Pradesh",
        "district": district,
        "mandi_name": mandi,
        "arrival_date": arrival_date.isoformat(),
        "min_price": minimum,
        "max_price": maximum,
        "modal_price": modal,
        "unit": "UNVERIFIED",
        "unit_verified": 0,
        "variety": get("variety"),
        "grade": get("grade"),
        "source_url": "",
        "source_name": "User-provided file (unverified)",
        "provenance_status": "unverified",
    }, None


def inspect_csv(path):
    delimiter = detect_delimiter(path)

    with open(path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, delimiter=delimiter)
        mapping = map_headers(reader.fieldnames)

        return {
            "headers": reader.fieldnames,
            "mapping": mapping,
            "delimiter": "TAB" if delimiter == "\t" else delimiter,
            "row_count": sum(1 for _ in reader)
        }
