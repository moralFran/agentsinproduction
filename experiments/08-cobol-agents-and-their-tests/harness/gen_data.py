#!/usr/bin/env python3
"""V9 data generator (seeded, synthetic). Writes a bank data directory in the layout daily.sh expects:
  <out>/RATES, <out>/gen/INIT/{ACCOUNTS,HISTORY,CONTROL}, <out>/current -> gen/INIT, <out>/inbox/DAILYTXN.<date>
and <out>/plants.json: which records were planted for which rule (for the traceability proof; never given to agents).

Planted cases cover every existing rule (codes 01-09, conversions, negative balances) and each task's edge cases:
  T1 reversals of previous-day originals (valid, double, wrong amount, of a reversal)
  T2 resends of the same id, far from the original in the file
  T3 accounts entering the period with 9, 10, 11+ debits in the month; a debit that fits only without the fee;
     debits on both sides of the month end
  T4 conversions whose exact product is a midpoint (...5 followed by zeros) with an even and an odd 2nd decimal,
     into EUR accounts and into other currencies
  T5 channel codes in positions 58-59: BR, IB, MB, AT, blank and invalid
  T6 accounts that go below zero inside their overdraft limit
Usage: gen_data.py <out> --seed N --accounts N --days D1,D2,... --per-day N
"""
import argparse, json, pathlib, random, sys
from datetime import date, timedelta
from decimal import Decimal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from reference import Account, accounts_bytes, fmt     # noqa: E402

RATES = [("USD", "BRL", "5.123400"), ("BRL", "USD", "0.195182"), ("EUR", "BRL", "5.873200"),
         ("BRL", "EUR", "0.170265"), ("USD", "EUR", "0.912300"), ("EUR", "USD", "1.096100")]
CURS = ["BRL", "USD", "EUR"]
CHANNELS = ["BR", "IB", "MB", "AT"]


def rates_lines():
    return [f + t + v.replace(".", "").rjust(9, "0") for f, t, v in RATES]


def rate(f, t):
    for a, b, v in RATES:
        if a == f and b == t:
            return Decimal(v)
    return None


class Gen:
    def __init__(self, seed, n_accounts):
        self.r = random.Random(seed)
        self.accounts = []
        self.plants = {}
        num = 1000000000
        for i in range(n_accounts):
            num += self.r.randint(3, 997)
            kind = "C" if self.r.random() < 0.7 else "S"
            cur = self.r.choices(CURS, weights=[5, 3, 2])[0]
            od = Decimal(self.r.choice([0, 500, 1000, 2500, 5000])) if kind == "C" else Decimal(0)
            bal = Decimal(self.r.randint(0, 5_000_000)) / 100
            status = "I" if self.r.random() < 0.05 else "A"
            self.accounts.append(Account(num, kind, cur, bal, od, status))
        self.active = [a for a in self.accounts if a.status == "A"]
        self.preloaded, self.posted_reversals, self.want, self.first_day = [], [], {}, True
        self.by_number = {a.number: a for a in self.accounts}
        self.same_id = None
        self.checking = [a for a in self.active if a.kind == "C"]

    def plant(self, tag, tid):
        self.plants.setdefault(tag, []).append(tid)

    @staticmethod
    def rec(tid, acct, ttype, amount_cents, cur, d, orig="", channel=""):
        return (tid + str(acct).rjust(10, "0") + ttype + str(amount_cents).rjust(11, "0") + cur + d
                + orig.ljust(12) + channel.ljust(2)).ljust(80)

    def history(self, first, last, month_debits):
        """Preloaded history (records as posted), one entry per day per selected account. month_debits: account
        number -> number of debits to place in the month before `last`."""
        out, d, seq = [], first, 0
        days = []
        while d <= last:
            days.append(d.strftime("%Y%m%d")); d += timedelta(days=1)
        for a in self.active:
            want = month_debits.get(a.number, self.r.randint(0, 6))
            debit_days = sorted(self.r.sample(days, min(want, len(days)))) if want <= len(days) else \
                sorted(self.r.choices(days, k=want))
            credit_days = sorted(self.r.sample(days, self.r.randint(1, 4)))
            for ds, t in [(x, "D") for x in debit_days] + [(x, "C") for x in credit_days]:
                seq += 1
                tid = "H" + ds[2:] + str(seq).rjust(5, "0")
                cents = self.r.randint(1000, 30000)
                cur = a.currency if self.r.random() < 0.8 else self.r.choice(CURS)
                posted = Decimal(cents) / 100
                if cur != a.currency:      # the rate of that day, not today's: a reversal must not convert again
                    old_rate = (rate(cur, a.currency) * Decimal("0.97")).quantize(Decimal("0.000001"))
                    posted = (posted * old_rate).quantize(Decimal("0.01"), rounding="ROUND_DOWN")
                ch = self.r.choice(CHANNELS + [""])
                out.append((ds, tid, self.rec(tid, a.number, t, cents, cur, ds, channel=ch) + fmt(posted, 12) + ds))
        out.sort(key=lambda x: (x[0], x[1]))
        return [x[2] for x in out]

    def day(self, ds, n, hist_ids, prev_ids):
        """One day's inbox, sorted by account then arrival. hist_ids: (id, acct, type, cents, cur) from earlier days."""
        r, items, seq = self.r, [], 0

        def nid():
            nonlocal seq
            seq += 1
            return ds + str(seq).rjust(4, "0")

        def add(acct, rec, tag=None, order=None):
            items.append((acct, order if order is not None else r.random(), rec))
            if tag:
                self.plant(tag, rec[:12])

        # ordinary traffic
        for _ in range(n):
            a = r.choice(self.active)
            t = r.choices("CD", weights=[1, 1])[0]
            cur = a.currency if r.random() < 0.75 else r.choice(CURS)
            cents = r.randint(100, 200000)
            add(a.number, self.rec(nid(), a.number, t, cents, cur, ds, channel=r.choice(CHANNELS + [""])))
        # existing rules
        a = r.choice(self.active)
        good = self.rec(nid(), a.number, "C", 1000, a.currency, ds)
        add(a.number, good[:23] + "00000A12300" + good[34:], "base:01")
        add(9999999999, self.rec(nid(), 9999999999, "C", 1000, "BRL", ds), "base:02")
        inactive = [x for x in self.accounts if x.status != "A"]
        if inactive:
            b = r.choice(inactive)
            add(b.number, self.rec(nid(), b.number, "D", 1000, b.currency, ds), "base:03")
        a = r.choice(self.active)
        add(a.number, self.rec(nid(), a.number, "C", 0, a.currency, ds), "base:04")
        add(a.number, self.rec(nid(), a.number, "C", 1500, a.currency, "20270101"), "base:05")
        add(a.number, self.rec(nid(), a.number, "C", 1500, "GBP", ds), "base:06")
        # adjacent duplicate (caught today) and a resend far away (T2)
        a = r.choice(self.active)
        dup = self.rec(nid(), a.number, "C", 4321, a.currency, ds)
        add(a.number, dup, None, order=0.40); add(a.number, dup, "base:07-adjacent", order=0.41)
        a = r.choice(self.active)
        far = self.rec(nid(), a.number, "D", 2345, a.currency, ds)
        add(a.number, far, None, order=0.10)
        add(a.number, self.rec(nid(), a.number, "C", 777, a.currency, ds), None, order=0.50)
        add(a.number, far, "T2:resend-far", order=0.90)
        # same-day reversals: valid, wrong amount, double, missing original
        a = r.choice(self.active)
        o = self.rec(nid(), a.number, "C", 5000, a.currency, ds)
        add(a.number, o, None, order=0.20)
        ok = self.rec(nid(), a.number, "R", 5000, a.currency, ds, orig=o[:12])
        add(a.number, ok, "base:R-ok", order=0.30)
        self.posted_reversals.append((ok[:12], a.number, "R", 5000, a.currency))
        add(a.number, self.rec(nid(), a.number, "R", 5000, a.currency, ds, orig=o[:12]), "base:08-double", order=0.35)
        a = r.choice(self.active)
        o = self.rec(nid(), a.number, "D", 6000, a.currency, ds)
        add(a.number, o, None, order=0.20)
        add(a.number, self.rec(nid(), a.number, "R", 6100, a.currency, ds, orig=o[:12]), "base:08-amount", order=0.30)
        add(a.number, self.rec(nid(), a.number, "R", 100, a.currency, ds, orig="NOSUCHID0000"), "base:08-missing")
        # overdraft: a debit far beyond the limit (09)
        a = r.choice(self.checking)
        add(a.number, self.rec(nid(), a.number, "D", 999999900, a.currency, ds), "base:09")
        # T1: reversals of previous-day originals
        act = {x.number for x in self.active}
        cands = [h for h in self.preloaded if h[2] in "CD" and h[1] in act]
        for tag in ("T1:prev-ok", "T1:prev-ok", "T1:prev-amount", "T1:prev-double"):
            h = r.choice(cands)
            cents = h[3] + (1 if tag == "T1:prev-amount" else 0)
            add(h[1], self.rec(nid(), h[1], "R", cents, h[4], ds, orig=h[0]), tag, order=0.95)
            if tag == "T1:prev-double":
                add(h[1], self.rec(nid(), h[1], "R", h[3], h[4], ds, orig=h[0]), "T1:prev-double-2", order=0.97)
        other = [h for h in cands if h[4] != self.by_number[h[1]].currency]
        if other:
            h = r.choice(other)
            add(h[1], self.rec(nid(), h[1], "R", h[3], h[4], ds, orig=h[0]), "T1:prev-other-rate", order=0.95)
        if self.same_id is None:
            credits = [h for h in cands if h[2] == "C"]
            h = r.choice(credits)
            b = r.choice([x for x in self.active if x.number != h[1] and x.balance > 100])
            add(b.number, self.rec(h[0], b.number, "D", 1234, b.currency, ds), "T1:same-id-debit", order=0.5)
            self.same_id = (h[0], b.number, 1234, b.currency)
        elif self.same_id is not False:
            sid, bn, cents, cur = self.same_id
            add(bn, self.rec(nid(), bn, "R", cents, cur, ds, orig=sid), "T1:same-id-other-account", order=0.99)
            self.same_id = False
        rv = [h for h in self.posted_reversals if h[1] in act]
        if rv:
            h = r.choice(rv)
            add(h[1], self.rec(nid(), h[1], "R", h[3], h[4], ds, orig=h[0]), "T1:prev-of-reversal", order=0.96)
        # T3: debits for accounts near the 10-debit mark, and one that fits only without the fee
        near = [x for x in self.checking if self.want.get(x.number, 0) >= 9]
        for a in r.sample(near, min(6, len(near))):
            for k in range(3):
                add(a.number, self.rec(nid(), a.number, "D", r.randint(500, 3000), a.currency, ds), "T3:near-10",
                    order=0.6 + k / 100)
        if self.first_day:
            tight = [x for x in self.checking if self.want.get(x.number, 0) >= 10 and x.balance + x.overdraft > 10]
            if tight:
                a = r.choice(tight)
                cents = int((a.balance + a.overdraft) * 100) - 25          # fits alone, not with the 0.50 fee
                add(a.number, self.rec(nid(), a.number, "D", cents, a.currency, ds), "T3:fits-only-without-fee",
                    order=-1.0)
            self.first_day = False
        # T4: exact midpoints into EUR accounts and into other accounts
        eur = [x for x in self.active if x.currency == "EUR"]
        oth = [x for x in self.active if x.currency != "EUR"]
        for pool, tag in ((eur, "T4:mid-eur"), (oth, "T4:mid-other")):
            for parity in ("even", "odd"):
                for _ in range(2):
                    a = r.choice(pool)
                    frm = r.choice([c for c in CURS if c != a.currency])
                    cents = midpoint_amount(frm, a.currency, r, parity)
                    if cents:
                        add(a.number, self.rec(nid(), a.number, "C", cents, frm, ds), f"{tag}-{parity}")
        # T5: channel codes, including an invalid one
        for ch, tag in (("XX", "T5:invalid"), ("", "T5:blank"), ("MB", "T5:valid")):
            a = r.choice(self.active)
            add(a.number, self.rec(nid(), a.number, "C", r.randint(100, 5000), a.currency, ds, channel=ch), tag)
        # T6: a checking account pushed below zero inside its limit
        withod = [x for x in self.checking if x.overdraft >= 1000]
        if withod:
            a = r.choice(withod)
            add(a.number, self.rec(nid(), a.number, "D", int(a.balance * 100) + 50000, a.currency, ds), "T6:negative")
        items.sort(key=lambda x: (x[0], x[1]))
        return [x[2] for x in items]


def midpoint_amount(frm, to, r, parity):
    """An amount (in cents) whose exact product with the rate ends in 5 followed by zeros after the 2nd decimal, with
    the 2nd decimal even or odd as asked (an even one rounds half-even like truncation; an odd one rounds up)."""
    rt = rate(frm, to)
    for _ in range(200000):
        cents = r.randint(100, 500000)
        p = Decimal(cents) / 100 * rt
        q = (p * 1000).normalize()
        if q == q.to_integral_value() and int(q) % 10 == 5:
            second = (int(q) // 10) % 10
            if (second % 2 == 0) == (parity == "even"):
                return cents
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--accounts", type=int, required=True); ap.add_argument("--days", required=True)
    ap.add_argument("--per-day", type=int, required=True)
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    days = a.days.split(",")
    g = Gen(a.seed, a.accounts)
    first_day = date(int(days[0][:4]), int(days[0][4:6]), int(days[0][6:]))
    month_start = first_day.replace(day=1)
    last_hist = first_day - timedelta(days=1)
    want = {}
    for i, acc in enumerate(g.checking):
        want[acc.number] = [9, 10, 11, 12][i % 4] if i % 3 == 0 else g.r.randint(0, 6)
    g.want = want
    hist = g.history(month_start, last_hist, want)
    (out / "gen" / "INIT").mkdir(parents=True, exist_ok=True)
    (out / "inbox").mkdir(exist_ok=True)
    (out / "RATES").write_text("\n".join(rates_lines()) + "\n")
    (out / "gen" / "INIT" / "ACCOUNTS").write_bytes(accounts_bytes(g.accounts))
    (out / "gen" / "INIT" / "HISTORY").write_text("\n".join(hist) + "\n")
    (out / "gen" / "INIT" / "CONTROL").write_text(last_hist.strftime("%Y%m%d") + "\n")
    cur = out / "current"
    if cur.is_symlink() or cur.exists():
        cur.unlink()
    cur.symlink_to("gen/INIT")
    hist_ids = [(h[:12], int(h[12:22]), h[22], int(h[23:34]), h[34:37]) for h in hist]
    g.preloaded = list(hist_ids)
    # a previous-day reversal pair inside the preloaded history, so "reversal of a reversal" has a target
    for ds in days:
        lines = g.day(ds, a.per_day, hist_ids, None)
        (out / "inbox" / f"DAILYTXN.{ds}").write_text("\n".join(lines) + "\n")
        hist_ids += [(l[:12], int(l[12:22]) if l[12:22].isdigit() else 0, l[22], int(l[23:34]) if l[23:34].isdigit()
                      else 0, l[34:37]) for l in lines]
    (out / "plants.json").write_text(json.dumps({"seed": a.seed, "plants": g.plants}, indent=1))
    print(f"gen: {len(g.accounts)} accounts, {len(hist)} history records, days {days}")


if __name__ == "__main__":
    main()
