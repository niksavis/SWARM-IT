import json
import sys
from pathlib import Path

space = {}
exec(Path(sys.argv[1]).read_text(encoding="utf-8"), space)
split, parse = space["split_bill"], space["parse_amount"]


def raises(call):
    try:
        call()
    except ValueError:
        return True
    return False


def fair():
    for total, weights in ((1000, [1, 1, 1]), (100, [1, 1, 1, 1, 1, 1]), (999, [3, 2, 1]), (5, [1, 1])):
        shares = split(total, weights)
        if sum(shares) != total or any(abs(s - total * w / sum(weights)) > 1 for s, w in zip(shares, weights)):
            return False
    return True


checks = {
    "even-split": lambda: list(split(900, [1, 2])) == [300, 600],
    "adds-up-and-fair": fair,
    "zero-weight": lambda: list(split(1000, [1, 0, 1, 1]))[1] == 0 and sum(split(1000, [1, 0, 1, 1])) == 1000,
    "bad-weights": lambda: all(raises(lambda w=w: split(100, w)) for w in ([], [0, 0], [2, -1])),
    "float-trap": lambda: parse("19.99") == 1999 and parse("1.15") == 115,
    "thousands": lambda: parse("1,234.50") == 123450,
    "short-forms": lambda: parse("12") == 1200 and parse("12.5") == 1250,
    "negative": lambda: parse("-3.05") == -305,
    "not-an-amount": lambda: all(raises(lambda t=t: parse(t)) for t in ("", "abc", "nan", "1.2.3")),
    "too-many-decimals": lambda: raises(lambda: parse("1.999")),
}
result = {}
for name, check in checks.items():
    try:
        result[name] = bool(check())
    except Exception:
        result[name] = False
print(json.dumps(result))
