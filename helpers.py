# Church Finance CLI (v1)
# -----------------------
# Supported Commands
#
# Members
#   1. add-member "Full Name"
#   2. list-members [--all | --active | --inactive]
#   3. archive-member <member_id>       # soft delete (status=0). No hard deletes in v1.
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
# Allocations
#   8. show-allocations [--kind tithe|mission|vision|all]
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
ALLOCATIONS_CSV = "allocations.csv"


# ================== SCHEMAS ==================
MEMBER_FIELDS = ["id", "name", "status"]
INCOME_FIELDS = ["id", "date", "member_id", "category", "amount", "notes"]
ALLOC_FIELDS = ["id","date","member_id","kind","amount","notes"]
EXPENSE_FIELDS = ["id", "date", "category", "amount", "notes"]
LIAB_FIELDS = ["yyyymm", "kind", "amount"]

# ================== Allocation Kinds and Map ==================
ALLOC_KINDS = {
    "MISSION": "MAIN_CHURCH_MISSION",
    "VISION": "MAIN_CHURCH_VISION", 
}

ALLOC_MAP = {
    "mission": ALLOC_KINDS["MISSION"],
    "vision":  ALLOC_KINDS["VISION"],
}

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
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        w.writerows([{col: r.get(col, "") for col in columns} for r in rows])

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

def validate_month(s: str) -> str:
    if len(s) == 7 and s[4] == '-' and s[:4].isdigit() and s[5:7].isdigit():
        return s
    raise UserError("Month must be in YYYY-MM format (e.g. 2025-10).")

TWO_DP = Decimal("0.01")
def to_amount(value: Decimal) -> str:
    return str(value.quantize(TWO_DP))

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
    if m.get("status", "1") != "1":
        raise UserError(f"Member id={member_id} is INACTIVE.")
    return m

# ================== TRANSACTION AND EXPENSES IDs ==================
def txn_id(rows: list[dict]) -> str:
    nums = []
    for r in rows:
        rid = str(r.get("id", ""))
        if rid.startswith("T") and rid[1:].isdigit():
            nums.append(int(rid[1:]))
    max_num = max(nums, default=0)
    return f"T{max_num + 1}"

def exp_id(rows: list[dict]) -> str:
    nums = []
    for r in rows:
        rid = str(r.get("id", ""))
        if rid.startswith("E") and rid[1:].isdigit():
            nums.append(int(rid[1:]))
    max_num = max(nums, default=0)
    return f"E{max_num + 1}"

def alloc_id(rows: list[dict]) -> str:
    nums = []
    for r in rows:
        rid = str(r.get("id", ""))
        if rid.startswith("A") and rid[1:].isdigit():
            nums.append(int(rid[1:]))
    max_num = max(nums, default=0)
    return f"A{max_num + 1}"

def next_id(rows: list[dict], prefix: str, id_key: str = "id") -> str:
    nums = []
    for r in rows:
        id_val = str(r.get(id_key, ""))
        if id_val.startswith(prefix) and id_val[len(prefix):].isdigit():
            nums.append(int(id_val[len(prefix):]))

    max_num = max(nums, default = 0)
    return f"{prefix}{max_num + 1}"

# ================== NORMALIZERS INCOME & ALLOCATIONS ==================
def normalize_date(s: str) -> str:
    return validate_date(s)

def normalize_member_id(s: str) -> str:
    member_active(s)
    return s

def normalize_category(s: str) -> str:
    s = s.strip().capitalize()
    if s not in ("Tithe", "Offering"):
        raise UserError("Income category must be 'Tithe' or 'Offering'.")
    return s

def normalize_kind(s: str) -> str:
    s = s.strip().lower()
    if s not in ("mission", "vision"):
        raise UserError("Allocation kind must be 'mission' or 'vision'.")
    return ALLOC_MAP[s]

def normalize_amount(s: str) -> str:
    return parse_amount(s)

def normalize_notes(s: str) -> str:
    return s.strip()

FIELD_NORMALIZERS: dict[str, callable] = {
    "date": normalize_date,
    "member_id": normalize_member_id,
    "category": normalize_category,
    "kind": normalize_kind,
    "amount": normalize_amount,
    "notes": lambda s: s.strip()
}

# ================== NORMALIZERS EXPENSES ==================
def normalize_expense_category(s: str) -> str:
    s = s.strip()
    valid = [
        "Rent", "Utilities", "Maintenance", "Supplies",
        "Tithe", "Special Offering", "Pastor's Support", "Miscellaneous"
    ]
    if s not in valid:
        raise UserError(f"Expense category must be one of {valid}")
    return s

EXPENSE_FIELD_NORMALIZERS: dict[str, callable] = {
    "date": normalize_date,
    "category": normalize_expense_category,
    "amount": normalize_amount,
    "notes": normalize_notes
}

# ================== NO DUPLICATES ==================
def check_duplicate(rows, **criteria):
    for r in rows:
        match = True
        
        for key, value in criteria.items():
            row_value = str(r.get(key, "")).strip()
            given_value = str(value).strip()

            if row_value != given_value:
                match = False
                break

        if match:
            return True 
    return False