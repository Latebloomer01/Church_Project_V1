# Church Finance CLI (v1)
# -----------------------
# Supported Commands
#
# Members
#   1. add-member "Full Name"
#   2. list-members [--all | --active | --inactive]
#   3. archive-member <member_id>       # soft delete (active=0). No hard deletes in v1.
#
# Income
#   4. add-income <date YYYY-MM-DD> <member_id> <category> <amount> [notes...]
#      Categories: Tithe, Offering, Mission, Vision
#      Notes:
#        - Income is typically logged WEEKLY (per Sunday service).
#        - Reports roll up to MONTHLY totals automatically.
#      Category rules:
#        Tithe
#          Accounting:
#            - Pastor share = EXPENSE recognized monthly (affects net immediately).
#            - Main Church share = LIABILITY accrued monthly (does NOT affect net until paid).
#          Automation (on add-income with category=Tithe):
#            - Auto add EXPENSE (Pastor Support) = 10% of tithe → write to expenses.csv (same date).
#            - Auto accrue LIABILITY (MAIN_CHURCH_TITHE) = 10% of tithe → update liabilities.csv for YYYY-MM.
#        Offering
#          - Local income (counts toward net). No auto actions.
#        Mission
#          - 100% pass-through owed to Main Church → LIABILITY (MAIN_CHURCH_MISSION). Excluded from local income.
#        Vision
#          - 100% pass-through owed to Main Church → LIABILITY (MAIN_CHURCH_VISION). Excluded from local income.
#
#   5. list-income [--month YYYY-MM | --range YYYY-MM-DD YYYY-MM-DD] [--member <id>] [--category <cat>]
#
# Expenses
#   6. add-expense <date YYYY-MM-DD> <category> <amount> [notes...]
#      Categories (examples): Rent, Utilities, Maintenance, Supplies, Tithes, Miscellaneous
#   7. list-expenses [--month YYYY-MM | --range YYYY-MM-DD YYYY-MM-DD] [--category <cat>]
#
# Liabilities
#   8. show-liabilities [--all | --tithe | --mission | --vision]
#      Shows monthly accruals by kind:
#        - MAIN_CHURCH_TITHE
#        - MAIN_CHURCH_MISSION
#        - MAIN_CHURCH_VISION
#
# Reports
#   9. summary-month <YYYY-MM>
#      Sections:
#        - Local Income (Tithe, Offering)
#        - Pass-Through Funds (Mission, Vision)
#        - Expenses (incl. Pastor Support)
#        - Tithe Split (Pastor recognized; Main Church accrued)
#        - Liabilities (by kind + outstanding totals)
#        - Net (cash) = Total Local Income − Total Expenses    # liabilities do NOT reduce net until paid


import csv
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation


# ================== CSV FILE PATHS ==================
MEMBERS_CSV = "members.csv"
INCOME_CSV = "income.csv"
EXPENSES_CSV = "expenses.csv"
LIABILITIES_CSV = "liabilities.csv"


# ================== SCHEMAS ==================
MEMBER_FIELDS = ["id", "name", "active"]
INCOME_FIELDS = ["id", "date", "member_id", "category", "amount", "notes"]
EXPENSE_FIELDS = ["id", "date", "category", "amount", "notes"]
LIAB_FIELDS = ["yyyymm", "kind", "amount"]

# ================== FRIENDLY ERRORS ==================
class UserError(Exception):
    pass

def require(condition: bool, message: str):
    if not condition:
        raise UserError(message)
    
# ================== CSV I/O ==================
def read_rows(path_str: str):
    p = Path(path_str)
    if not p.exists():
        return []
    with p.open("r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))
    
def write_rows(path_str: str, rows: list[dict], columns: list[str]):
    p = Path(path_str)
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)

def load(csv_path: str):
    return read_rows(csv_path)
def save(csv_path: str, rows: list[dict], columns: list[str]):
    return write_rows(csv_path, rows, columns)

# ================== FINDERS ==================
def find_first(rows, pred):
    return next((r for r in rows if pred(r)), None)

def find_index(rows, pred):
    for i, r in enumerate(rows):
        if pred(r):
            return i
    return None
    
# ================== Parsers & Validators ==================
def parse_amount(s: str) -> str:
    try:
        v = Decimal(s.strip())
    except (InvalidOperation, AttributeError):
        raise UserError("Amount must be a number, e.g., 100 or 10.50")
    require(v > 0, "Amount must be > 0")
    v = v.quantize(Decimal("0.01"))
    return str(v)

def format_amount(amount: str, currency: str = "€") -> str:
    v = Decimal(amount).quantize(Decimal("0.01"))
    return f"{currency}{v:,.2f}"

def validate_date(s: str) -> str:
    try:
        datetime.strptime(s, "%Y-%m-%d")
    except ValueError:
        raise UserError("Date must be a real calendar date in YYYY-MM-DD format.")
    return s

# ================== MEMBER HELPERS ==================
def load_members():
    return load(MEMBERS_CSV)

def member_by_id(member_id: str):
    return find_first(load_members(), lambda m: m.get("id") == member_id)

def member_exists(member_id: str):
    m = member_by_id(member_id)
    require(m is not None, f"Member id={member_id} not found")
    return m

def member_active(member_id: str):
    m = member_exists(member_id)
    if m.get("active", "1") != "1":
        raise UserError(f"Member id={member_id} is INACTIVE.")
    return m

# ================== TRANSACTION IDs ==================
def txn_id(rows: list[dict]) -> str:
    if not rows:
        return "T1"
    max_num = max(int(r["id"][1:]) for r in rows)
    return f"T{max_num + 1}"