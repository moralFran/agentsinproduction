#!/usr/bin/env python3
"""accounts.py - converts the ACCOUNTS file (28-byte records, balances in COMP-3) to and from text.
Text format, one account per line:  NUMBER KIND CURRENCY BALANCE OVERDRAFT STATUS
  e.g.  1000000123 C BRL -150.25 500.00 A
Usage: accounts.py to-bin <accounts.txt> <ACCOUNTS>   |   accounts.py to-text <ACCOUNTS>
"""
import sys
from decimal import Decimal


def pack(value, digits):
    cents = int((Decimal(value) * 100).to_integral_value())
    s = str(abs(cents)).rjust(digits, "0") + ("D" if cents < 0 else "C")
    return bytes.fromhex(s if len(s) % 2 == 0 else "0" + s)


def unpack(b):
    h = b.hex().upper()
    return (Decimal(int(h[:-1])) / 100) * (-1 if h[-1] in "DB" else 1)


def to_bin(src, dst):
    out = bytearray()
    for line in open(src):
        if not line.strip() or line.startswith("#"):
            continue
        num, kind, cur, bal, od, status = line.split()
        out += num.rjust(10, "0").encode() + kind.encode() + cur.encode() + pack(bal, 13) + pack(od, 11) + status.encode()
    open(dst, "wb").write(out)


def to_text(src):
    b = open(src, "rb").read()
    for i in range(0, len(b), 28):
        r = b[i:i + 28]
        print(r[0:10].decode(), chr(r[10]), r[11:14].decode(), f"{unpack(r[14:21]):.2f}", f"{unpack(r[21:27]):.2f}",
              chr(r[27]))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "to-bin":
        to_bin(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "to-text":
        to_text(sys.argv[2])
    else:
        sys.exit(__doc__)
