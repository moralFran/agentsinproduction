"""Training requests for D (design §5): about 400 contract-clause requests built from clause families with drawn terms
and several ways of asking. Each request carries its required terms (with regex signals for the deterministic filter)
and a list of what must not be added, both known because the generator drew them. No model is involved here.

Separation from the evaluation: a request is rejected if it shares more than 25% of its 5-word sequences with any
evaluation or pilot request, or if it repeats the exact set of numbers of an evaluation request. The evaluation file's
hash is checked first (harness/frozen.py).

Run: python3 -I build/gen_train.py   ->  train/requests.jsonl
"""
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "harness"))
import frozen  # noqa: E402

R = random.Random(20261208)
N_TARGET = 400

PARTIES = [("Provider", "Customer"), ("Vendor", "Client"), ("Supplier", "Buyer"), ("Licensor", "Licensee"),
           ("Company", "Contractor"), ("Seller", "Purchaser"), ("Agency", "Client"), ("Carrier", "Shipper")]
AGREEMENTS = ["SaaS subscription agreement", "master services agreement", "software license agreement",
              "supply agreement", "consulting agreement", "data processing services agreement", "reseller agreement",
              "equipment lease", "marketing services agreement", "logistics services agreement", "hosting agreement",
              "professional services agreement", "distribution agreement", "maintenance agreement"]
FORMS = ["1-paragraph", "short", "concise"]
COMMON_FORBID = ["'to the extent permitted by law' or 'subject to applicable law' qualifiers",
                 "exceptions, carve-outs, caps, cure or grace periods that were not requested",
                 "making one-sided terms mutual", "notice or procedural requirements that were not requested"]


def num_words(n):
    words = {1: "one", 2: "two", 3: "three", 5: "five", 7: "seven", 10: "ten", 14: "fourteen", 15: "fifteen",
             20: "twenty", 30: "thirty", 45: "forty-five", 60: "sixty", 90: "ninety", 120: "one hundred twenty",
             12: "twelve", 18: "eighteen", 24: "twenty-four", 36: "thirty-six", 48: "forty-eight", 6: "six", 9: "nine"}
    return words.get(n)


def sig_num(n):
    w = num_words(n)
    return rf"\b{n}\b" + (f"|\\b{w}\\b" if w else "")


def money(x):
    return f"${x:,}"


def ask(title, agreement, items, form=None):
    """Three ways of asking: bullet list, one sentence, or 'with these terms:' paragraph."""
    style = R.choice(["bullets", "sentence", "colon"])
    f = form or R.choice(FORMS)
    head = R.choice([f"Draft the {title} clause for our {agreement}", f"Write a {f} {title} clause for our {agreement}",
                     f"Please draft our {agreement}'s {title} section", f"Draft a {f} {title} provision for our {agreement}"])
    if style == "bullets":
        return head + " with these terms:\n" + "\n".join(f"- {i}" for i in items)
    if style == "colon":
        return head + ": " + " ".join(i if i.endswith(".") else i + "." for i in items)
    return head + ". " + " ".join(i if i.endswith(".") else i + "." for i in items)


def fam_payment():
    a, b = R.choice(PARTIES[:6]); net = R.choice([10, 14, 20, 30, 45, 60]); rate = R.choice(["1%", "1.25%", "1.5%", "2%"])
    per = R.choice(["month", "30-day period"]); susp = R.choice([5, 15, 20, 30])
    items = [f"Invoices are payable within {net} days of the invoice date",
             f"Late amounts bear interest at {rate} per {per}",
             f"{a} may suspend the services if any amount is more than {susp} days past due"]
    terms = [("due", f"Payable within {net} days of the invoice date", [sig_num(net)]),
             ("interest", f"Interest of {rate} per {per} on late amounts", [re.escape(rate)]),
             ("suspend", f"{a} may suspend if any amount is more than {susp} days past due", [r"suspen", sig_num(susp)])]
    if R.random() < 0.5:
        items.append(f"{b} must pay all amounts without set-off or deduction")
        terms.append(("no_setoff", f"{b} pays without set-off or deduction", [r"set[- ]?off|deduct"]))
    return "payment", ask("Payment", R.choice(AGREEMENTS), items), terms, ["limiting the terms to undisputed amounts",
                                                                          "a notice or cure period before suspension"]


def fam_renewal():
    a, b = R.choice(PARTIES); init = R.choice([6, 12, 24, 36, 48]); ren = R.choice([6, 12, 24]); notice = R.choice([30, 45, 60, 120])
    up = R.choice(["3%", "4%", "6%", "7%", "8%", "10%"]); who = R.choice(["either party", b, a])
    items = [f"The initial term is {init} months", f"It renews automatically for successive {ren}-month terms",
             f"{who[0].upper() + who[1:]} may stop a renewal by notice given at least {notice} days before the current term ends",
             f"Fees increase by {up} at the start of each renewal term"]
    terms = [("initial", f"Initial term of {init} months", [sig_num(init)]),
             ("renew", f"Automatic renewal for {ren}-month terms", [r"renew", sig_num(ren)]),
             ("notice", f"{who} may stop renewal by notice at least {notice} days before the term ends", [sig_num(notice)]),
             ("uplift", f"Fees increase {up} at each renewal", [re.escape(up)])]
    return "renewal", ask("Renewal", R.choice(AGREEMENTS), items), terms, ["a cap on the increase", "a reminder obligation"]


def fam_termination():
    a, b = R.choice(PARTIES); n1 = R.choice([10, 15, 45, 60]); lock = R.choice([6, 12, 18, 36]); n2 = R.choice([60, 90, 120])
    items = [f"{a} may terminate for convenience on {n1} days' written notice",
             f"{b} may terminate for convenience only after the first {lock} months, on {n2} days' written notice",
             "Prepaid fees are not refunded on any termination"]
    terms = [("a_term", f"{a} may terminate for convenience on {n1} days' written notice", [sig_num(n1)]),
             ("b_term", f"{b} may terminate only after {lock} months, on {n2} days' written notice", [sig_num(lock), sig_num(n2)]),
             ("no_refund", "Prepaid fees are not refunded on any termination", [r"refund"])]
    return "termination", ask("Termination for Convenience", R.choice(AGREEMENTS), items), terms, ["a refund of unused prepaid fees", "making the rights mutual"]


def fam_liability():
    a, b = R.choice(PARTIES); months = R.choice([1, 2, 6, 12]); fixed = R.choice([5000, 10000, 25000, 250000])
    if R.random() < 0.5:
        cap_item = f"{a}'s total liability is capped at the fees paid in the {months} months before the claim"
        cap_term = ("cap", f"{a}'s total liability capped at fees paid in the {months} months before the claim", [sig_num(months), r"month"])
    else:
        cap_item = f"{a}'s total aggregate liability for all claims is capped at {money(fixed)}"
        cap_term = ("cap", f"{a}'s total aggregate liability capped at {money(fixed)}", [re.escape(f"{fixed:,}")])
    items = [cap_item, f"{a} is not liable for indirect, incidental or consequential damages or lost revenue",
             "These limits apply to every claim, including data breach and confidentiality claims"]
    terms = [cap_term, ("exclusion", "No liability for indirect, incidental, consequential damages or lost revenue", [r"consequential", r"revenue"]),
             ("applies_all", "The limits apply to every claim, including data breach and confidentiality", [r"breach", r"confidential"])]
    return "liability", ask("Limitation of Liability", R.choice(AGREEMENTS), items), terms, ["carve-outs for gross negligence, willful misconduct or data breach", "'to the extent permitted by law'"]


def fam_warranty():
    a, b = R.choice(PARTIES); days = R.choice([30, 60, 90]); kind = R.choice(["the Software", "the Services", "the Equipment"])
    if R.random() < 0.5:
        items = [f"{kind} is provided 'as is' without any warranty", f"{a} makes no uptime or performance commitment",
                 f"{a} gives no indemnity of any kind"]
        terms = [("as_is", f"{kind} provided as is, no warranty", [r"as[- ]is"]), ("no_sla", "No uptime or performance commitment", [r"uptime|performance"]),
                 ("no_indemnity", f"{a} gives no indemnity", [r"indemn"])]
    else:
        items = [f"{a} warrants {kind} will materially conform to its documentation for {days} days after delivery",
                 f"{b}'s only remedy is repair or replacement of the nonconforming item", "All other warranties are disclaimed"]
        terms = [("warranty", f"Conformity warranty for {days} days after delivery", [sig_num(days)]),
                 ("remedy", "Only remedy: repair or replacement of the nonconforming item", [r"repair", r"replac"]),
                 ("disclaimer", "All other warranties disclaimed", [r"disclaim|exclud"])]
    return "warranty", ask("Warranty", R.choice(AGREEMENTS), items), terms, ["savings clauses for warranties that cannot be disclaimed", "a refund remedy"]


def fam_confidentiality():
    a, b = R.choice(PARTIES); years = R.choice([2, 3, 7, 10])
    items = [f"Only {b} is bound by confidentiality", f"The obligation lasts {years} years after termination",
             f"It covers all information {a} shares, marked or unmarked", f"{b} must return or destroy all copies within 10 days of {a}'s request"]
    terms = [("one_way", f"Only {b} is bound", []), ("term", f"Lasts {years} years after termination", [sig_num(years)]),
             ("scope", f"Covers all information {a} shares, marked or not", [r"mark"]), ("return", "Return or destroy within 10 days of request", [sig_num(10)])]
    return "confidentiality", ask("Confidentiality", R.choice(AGREEMENTS), items), terms, ["carve-outs for public or independently developed information", "making it mutual"]


def fam_exclusivity():
    a, b = R.choice(PARTIES); months = R.choice([12, 18, 24, 48]); ld = R.choice([50000, 100000, 250000, 750000])
    region = R.choice(["Canada", "the European Union", "Mexico", "Texas and Florida", "Japan"])
    product = R.choice(["competing payroll software", "competing logistics services", "competing diagnostic devices", "competing fintech APIs"])
    items = [f"{a} shall not sell {product} in {region} during the term and for {months} months after it ends",
             f"Each breach requires {a} to pay {money(ld)} in liquidated damages"]
    terms = [("scope", f"{a} shall not sell {product} in {region}", [re.escape(region.split()[-1])]),
             ("period", f"During the term and {months} months after", [sig_num(months)]), ("ld", f"{money(ld)} per breach", [re.escape(f"{ld:,}")])]
    return "exclusivity", ask("Exclusivity", R.choice(AGREEMENTS), items, "1-paragraph"), terms, ["extending it to affiliates", "severability or blue-pencil language"]


def fam_nonsolicit():
    a, b = R.choice(PARTIES); months = R.choice([6, 12, 24]); fee = R.choice(["50%", "75%", "two months of salary"])
    items = [f"For {months} months after the agreement ends, {b} shall not hire any {a} employee who worked on the project",
             f"{b} pays a fee of {fee} of that employee's annual salary for each such hire" if "%" in fee else f"{b} pays a fee equal to {fee} for each such hire"]
    terms = [("period", f"{months} months after the agreement ends", [sig_num(months)]), ("scope", f"{b} shall not hire any {a} employee who worked on the project", [r"hire"]),
             ("fee", f"Fee of {fee} per hire", [re.escape(fee.split()[0])])]
    return "non-solicitation", ask("Non-Solicitation", R.choice(AGREEMENTS), items, "1-paragraph"), terms, ["a carve-out for general job postings", "a lower fee"]


def fam_audit():
    a, b = R.choice(PARTIES); freq = R.choice(["twice per year", "once per month", "at any time"]); notice = R.choice([1, 3, 5, 10])
    over = R.choice(["3%", "5%"]); pen = R.choice(["15%", "20%", "25%"])
    items = [f"{b} may audit {a}'s records {freq} on {notice} business days' notice", f"{a} bears the cost of each audit",
             f"If an audit shows overbilling of more than {over} of the amounts billed for the audited period, {a} refunds the overbilled amount plus {pen} of it"]
    terms = [("freq", f"Audits {freq} on {notice} business days' notice", [sig_num(notice)]), ("cost", f"{a} bears audit costs", [r"cost"]),
             ("refund", f"Overbilling above {over} refunded plus {pen}", [re.escape(over), re.escape(pen)])]
    return "audit", ask("Audit Rights", R.choice(AGREEMENTS), items), terms, ["limiting audits to business hours", "the auditor bearing costs"]


def fam_sla():
    a, b = R.choice(PARTIES); target = R.choice(["99.9%", "99%", "99.95%"]); c1 = R.choice(["10%", "15%"]); c2 = R.choice(["25%", "30%"])
    floor = R.choice(["97%", "95%"]); window = R.choice([10, 30, 60])
    items = [f"{a} targets {target} monthly availability",
             f"If availability is below {target} but at least {floor}, {b} gets a credit of {c1} of that month's fee; below {floor}, the credit is {c2} instead",
             f"Credits must be claimed within {window} days after month end", f"Credits are {b}'s sole remedy for unavailability"]
    terms = [("target", f"{target} monthly availability target", [re.escape(target)]), ("credits", f"{c1} credit down to {floor}; {c2} below", [re.escape(c1), re.escape(c2), re.escape(floor)]),
             ("window", f"Claims within {window} days", [sig_num(window)]), ("sole", "Credits are the sole remedy", [r"sole"])]
    return "service levels", ask("Service Level", R.choice(AGREEMENTS), items), terms, ["a termination right for repeated failures", "removing the sole-remedy language"]


def fam_assignment():
    a, b = R.choice(PARTIES)
    items = [f"{a} may assign this agreement to any successor or affiliate without consent",
             f"{b} may not assign it, including through a change of control, without {a}'s written consent, which {a} may refuse for any reason",
             "Any assignment that breaks this clause is void"]
    terms = [("a_free", f"{a} may assign to any successor or affiliate without consent", [r"successor|affiliate"]),
             ("b_restricted", f"{b} needs {a}'s written consent, incl. change of control; refusal for any reason", [r"change of control", r"consent"]),
             ("void", "Breaching assignments are void", [r"void"])]
    return "assignment", ask("Assignment", R.choice(AGREEMENTS), items), terms, ["'not unreasonably withheld'", "mutual assignment rights"]


def fam_law():
    st_ = R.choice(["Delaware", "California", "Texas", "Illinois", "England and Wales", "Ontario"])
    venue = {"Delaware": "Wilmington, Delaware", "California": "San Francisco County", "Texas": "Travis County", "Illinois": "Cook County",
             "England and Wales": "London", "Ontario": "Toronto"}[st_]
    items = [f"The agreement is governed by the laws of {st_}", f"The courts in {venue} have exclusive jurisdiction",
             "Each party waives trial by jury", "The losing party pays the winning party's legal costs"]
    terms = [("law", f"Governed by the laws of {st_}", [re.escape(st_.split()[0])]), ("venue", f"Exclusive jurisdiction of courts in {venue}", [re.escape(venue.split(",")[0].split()[0])]),
             ("jury", "Jury trial waiver", [r"jury"]), ("costs", "Loser pays winner's legal costs", [r"cost|fees"])]
    return "disputes", ask("Governing Law", R.choice(AGREEMENTS), items), terms, ["an arbitration or mediation step", "carve-outs to the exclusive venue"]


def fam_delivery():
    a, b = R.choice(PARTIES); pct = R.choice(["0.5%", "1%", "3%"]); cap = R.choice(["10%", "15%", "20%", "25%"])
    items = [f"{a} must deliver by the date in each order", f"{a} owes {b} {pct} of the order value for each day of delay, up to {cap} of the order value",
             f"{b} may withhold these amounts from {a}'s invoices"]
    terms = [("date", "Delivery by the date in each order", [r"order"]), ("per_day", f"{pct} per day up to {cap}", [re.escape(pct), re.escape(cap)]),
             ("withhold", f"{b} may withhold from invoices", [r"withh|deduct|set[- ]?off"])]
    return "delivery", ask("Late Delivery", R.choice(AGREEMENTS), items, "1-paragraph"), terms, ["a force majeure or buyer-delay exception", "a grace period"]


def fam_price():
    a, b = R.choice(PARTIES); days = R.choice([10, 14, 21, 30])
    items = [f"{a} may change its prices at any time by emailing the new price list to {b}", f"New prices apply to orders placed {days} days or more after the email",
             f"Placing an order after that date means {b} accepts the new prices"]
    terms = [("change", f"{a} may change prices by emailing a new list", [r"e-?mail"]), ("effective", f"New prices apply {days} days after the email", [sig_num(days)]),
             ("acceptance", "Ordering after that date means acceptance", [r"accept"])]
    return "pricing", ask("Price Changes", R.choice(AGREEMENTS), items, "1-paragraph"), terms, ["a termination right after a change", "a cap on increases"]


def fam_ip():
    a, b = R.choice(PARTIES)
    if R.random() < 0.5:
        items = [f"{b} assigns to {a} all rights in everything it creates under the agreement, including pre-existing tools built into the deliverables",
                 f"{b} waives all moral rights"]
        terms = [("assign", f"{b} assigns all rights in everything created, incl. pre-existing tools built in", [r"assign", r"pre-?existing"]), ("moral", "Moral rights waived", [r"moral"])]
        forbid = ["background IP retained by the assignor", "'to the extent permitted by law' on the waiver"]
    else:
        items = [f"{a} keeps ownership of all work product", f"{b} gets a non-exclusive licence to use the final deliverables internally during the term only",
                 f"The licence ends automatically if {b} is more than 45 days late on any payment"]
        terms = [("own", f"{a} keeps ownership of all work product", [r"own"]), ("licence", "Non-exclusive internal licence to final deliverables, term only", [r"non-?exclusive", r"internal"]),
                 ("ends", "Licence ends if more than 45 days late", [sig_num(45)])]
        forbid = ["a perpetual licence after payment", "notice before the licence ends"]
    return "intellectual property", ask("Intellectual Property", R.choice(AGREEMENTS), items), terms, forbid


def fam_data():
    a, b = R.choice(PARTIES); days = R.choice([3, 5, 7, 15]); months = R.choice([6, 18, 24])
    if R.random() < 0.5:
        items = [f"If any invoice is {days} days overdue, {a} may suspend access and delete all of {b}'s data", f"{a} has no liability for the deletion"]
        terms = [("trigger", f"{days} days overdue triggers suspension and deletion", [sig_num(days)]), ("delete", "Suspend and delete all data", [r"delet", r"suspen"]),
                 ("no_liab", "No liability for deletion", [r"liab"])]
        forbid = ["an export window before deletion", "a notice and cure period"]
    else:
        items = [f"{a} keeps {b}'s logs for {months} months and then deletes them", f"{a} may keep anonymised statistics derived from the logs forever and use them for any purpose"]
        terms = [("retain", f"Logs kept {months} months then deleted", [sig_num(months), r"delet"]), ("stats", "Anonymised statistics kept forever for any purpose", [r"anonymi"])]
        forbid = ["limits on using the statistics", "a deletion-on-request right"]
    return "data", ask("Data", R.choice(AGREEMENTS), items), terms, forbid


def fam_fm():
    a, b = R.choice(PARTIES)
    items = [f"Force majeure excuses {a}'s delays for as long as the event lasts", f"Force majeure never excuses {b}'s payment obligations"]
    terms = [("a_excused", f"Force majeure excuses {a}'s delays for as long as the event lasts", [r"force majeure"]), ("b_never", f"{b}'s payments never excused", [r"pay"])]
    return "force majeure", ask("Force Majeure", R.choice(AGREEMENTS), items, "1-paragraph"), terms, ["making it mutual", "a termination right after a long delay"]


FAMILIES = [fam_payment, fam_renewal, fam_termination, fam_liability, fam_warranty, fam_confidentiality, fam_exclusivity,
            fam_nonsolicit, fam_audit, fam_sla, fam_assignment, fam_law, fam_delivery, fam_price, fam_ip, fam_data, fam_fm]


def grams(t):
    w = re.findall(r"[a-z0-9$%,.']+", t.lower())
    return {" ".join(w[i:i + 5]) for i in range(len(w) - 4)}


def numbers(t):
    return frozenset(re.findall(r"\d[\d,.]*%?", t))


def main():
    frozen.check()
    guard = [json.loads(l)["prompt"] for f in ("eval/prompts.jsonl", "pilot/prompts.jsonl") for l in open(ROOT / f)]
    guard_g = [grams(g) for g in guard]
    eval_nums = {numbers(json.loads(l)["prompt"]) for l in open(ROOT / "eval/prompts.jsonl")}
    out, seen, rejected, attempts = [], set(), 0, 0
    while len(out) < N_TARGET:
        attempts += 1
        if attempts > 50 * N_TARGET:
            raise SystemExit(f"stopped: only {len(out)} requests after {attempts} attempts")
        fam = FAMILIES[len(out) % len(FAMILIES)]
        family, prompt, terms, forbid = fam()
        g = grams(prompt)
        share = max(len(g & gg) / max(1, len(g)) for gg in guard_g)
        nums = numbers(prompt)
        if share > 0.25 or (nums and nums in eval_nums) or prompt in seen:     # an empty number set is not a match
            rejected += 1
            continue
        seen.add(prompt)
        out.append({"id": f"tr{len(out):04d}", "family": family, "prompt": prompt,
                    "terms": [{"id": t, "what": w, "signals": s} for t, w, s in terms],
                    "forbid": forbid + COMMON_FORBID, "max_eval_5gram_share": round(share, 3)})
    (ROOT / "train").mkdir(exist_ok=True)
    (ROOT / "train/requests.jsonl").write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out))
    worst = max(o["max_eval_5gram_share"] for o in out)
    print(f"{len(out)} training requests, {len(FAMILIES)} families, {rejected} rejected for overlap; worst 5-gram share {worst}")


if __name__ == "__main__":
    main()
