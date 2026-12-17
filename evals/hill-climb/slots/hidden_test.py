import json
import sys
from pathlib import Path

space = {}
exec(Path(sys.argv[1]).read_text(encoding="utf-8"), space)
f = space["free_slots"]


def same(result, wanted):
    return [tuple(x) for x in result] == wanted


def keeps_input():
    data = [(700, 760), (560, 600)]
    f(540, 1020, data, 30)
    return data == [(700, 760), (560, 600)]


checks = {
    "simple": lambda: same(f(540, 1020, [(600, 660)], 30), [(540, 600), (660, 1020)]),
    "empty": lambda: same(f(540, 1020, [], 30), [(540, 1020)]),
    "exact-length": lambda: same(f(540, 1020, [(570, 1020)], 30), [(540, 570)]),
    "unsorted": lambda: same(f(540, 1020, [(700, 760), (560, 600)], 30), [(600, 700), (760, 1020)]),
    "nested": lambda: same(f(540, 1020, [(600, 900), (650, 700)], 30), [(540, 600), (900, 1020)]),
    "last-gap-too-short": lambda: same(f(540, 1020, [(540, 1010)], 30), []),
    "booking-before-opening": lambda: same(f(540, 1020, [(480, 500), (600, 660)], 30), [(540, 600), (660, 1020)]),
    "booking-after-closing": lambda: same(f(540, 1020, [(600, 660), (1100, 1200)], 30), [(540, 600), (660, 1020)]),
    "input-unchanged": keeps_input,
}
result = {}
for name, check in checks.items():
    try:
        result[name] = bool(check())
    except Exception:
        result[name] = False
print(json.dumps(result))
