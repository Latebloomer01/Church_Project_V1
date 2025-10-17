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
#      Categories (examples): Rent, Utilities, Maintenance, Supplies, Miscellaneous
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
import sys
from pathlib import Path

MEMBERS_CSV = "members.csv"
INCOME_CSV = "income.csv"
EXPENSES_CSV = "expenses.csv"
LIABILITIES_CSV = "liabilities.csv"

#Schema definitions
MEMBER_FIELDS = ["id", "name", "active"]
INCOME_FIELDS = ["id", "date", "member_id", "category", "amount", "notes"]
EXPENSE_FIELDS = ["id", "date", "category", "amount", "notes"]
LIAB_FIELDS = ["YYYYMM", "kind", "amount"]

def read_rows(path_str):
    """Read CSV file and return list of rows as dictionaries.
    If file does not exist, return empty list."""
    from pathlib import Path
    if not Path(path_str).exists():
        return []
    """Open CSV file and return list of rows as dictionaries."""
    with open(path_str, mode='r', newline='', encoding='utf-8') as file:
        return list(csv.DictReader(file))
    
def write_rows(path_str, rows, columns):
    """Write list of dictionaries to CSV file.
    Overwrites existing file or creates new one."""
    with open(path_str, 'w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)

def next_txn_id(rows):
    if not rows:
        return "T1"
    
    max_num = max(int(r["id"][1:]) for r in rows)
    return f"T{max_num + 1}"
    

# ==============  COMMANDS FOR MANIPULATING MEMBERS DATA ===============
#  -- -- -- --  ADD MEMBER  -- -- -- --
def cmd_add_member():
    if len(sys.argv) < 3:
        print('Usage: python app.py add-member "Full Name')
        return
    
    name = sys.argv[2].strip()
    members = read_rows(MEMBERS_CSV)
    new_member = {
        "id": str(len(members) + 1),
        "name": name,
        "active": "1"
    }
    members.append(new_member)
    write_rows(MEMBERS_CSV, members, MEMBER_FIELDS)
    print(f"✅ Added member {name} (ID {new_member['id']})")

#  -- -- -- --  LIST MEMBER  -- -- -- --
def cmd_list_members():
    members = read_rows(MEMBERS_CSV)

    if not members:
        print("No members yet.")
        return
    
    for member in members:
        status = "ACTIVE" if member["active"] == "1" else "INACTIVE"
        print(f"[{member['id']}] {member['name']} ({status})")

#  -- -- -- --  ARCHIVE MEMBER  -- -- -- --
def cmd_archive_member():
    if len(sys.argv) < 3:
        print('Usage: python app.py archive-member <member_id>')
        return

    member_id_arg = sys.argv[2].strip()
    print('You want to archive member with ID: ', member_id_arg)

    members = read_rows(MEMBERS_CSV)
    if not members:
        print("No members found.")
        return
    
    target = None
    for m in members:
        if m.get("id") == member_id_arg:
            target = m
            break

    if not target:
        print(f"No member with id={member_id_arg}")
        return
        
    #already inactive
    if target.get("active") == "0":
        print(f"Member id={target['id']} ({target['name']}) is already INACTIVE")
        return
    
    answer = input(f"Archive member id {target['id']} ({target['name']})? [Y/N]: ").strip().lower()
    if answer not in ("y", "yes"):
        print("Cancelled")
        return
    
    target["active"] = "0"

    write_rows(MEMBERS_CSV, members, MEMBER_FIELDS)

    print(f"✅ Archived member id={target['id']} ({target['name']})")

#  -- -- -- --  REACTIVATE MEMBER  -- -- -- --
def cmd_reactivate_member():
    if len(sys.argv) < 3:
        print("Usage: python app.py reactivate.member <member-id>")
        return
    
    member_id_arg = sys.argv[2].strip()

    members = read_rows(MEMBERS_CSV)
    if not members:
        print("No members found.")
        return
    
    target = None
    for m in members:
        if m['id'] == member_id_arg:
            target = m
            break

    if not target:
        print(f"No member with id={member_id_arg}")
        return
    
    if target["active"] == "1":
        print(f"Member id={target['id']} ({target['name']}) is already ACTIVE.")
        return
    
    target["active"] = "1"
    write_rows(MEMBERS_CSV, members, MEMBER_FIELDS)

    print(f"✅ Reactivated member id={target['id']} ({target['name']})")

# ==============  COMMANDS FOR MANIPULATING INCOME DATA ===============
#  -- -- -- --  ADD INCOME  -- -- -- --
def cmd_add_income():
    if len(sys.argv) < 6:
        print("Usage: python app.py add-income <YYYY-MM-DD> <member_id> <category> <amount> [notes...]")
        return

    date_str   = sys.argv[2].strip()
    member_id  = sys.argv[3].strip()
    category   = sys.argv[4].strip()
    amount_str = sys.argv[5].strip()
    notes      = " ".join(sys.argv[6:]).strip() if len(sys.argv) > 6 else ""

    if len(date_str) != 10 or date_str[4] != "-" or date_str[7] != "-":
        print("Date's format should be YYYY-MM-DD")
        return

    try:
        amount = float(amount_str)
        if amount <= 0:
            print("Amount must be > 0")
            return
    except ValueError:
        print("Amount must be a number, e.g., 100 or 10.50")
        return

    members = read_rows(MEMBERS_CSV)
    if not any(m['id'] == member_id for m in members):
        print(f"Member id={member_id} not found.")
        return
    if not any(m['id'] == member_id and m.get("active", "1") == "1" for m in members):
        print(f"Member id={member_id} is not active. Reactivate first.")
        return

    income_rows = read_rows(INCOME_CSV)
    tid = next_txn_id(income_rows)

    income_rows.append({
        "id": tid,
        "date": date_str,
        "member_id": member_id,
        "category": category,
        "amount": f"{amount:.2f}",
        "notes": notes
    })
    write_rows(INCOME_CSV, income_rows, INCOME_FIELDS)
    print(f"✅ Recorded income id={tid}: {category} €{amount:.2f} on {date_str} for member {member_id}")

#  -- -- -- --  EDIT INCOME  -- -- -- --
def cmd_edit_income():
    if len(sys.argv) < 5:
        print("Usage: python app.py edit-income <txt_id> <amount|category|date|member|notes> <value..>")
        return
    txt_id = sys.argv[2].strip().upper()
    field = sys.argv[3].strip().lower()
    raw_tokens = sys.argv[4:]
    
    rows = read_rows(INCOME_CSV)
    if not rows:
        print("No income records yet.")
        return
    
    row = next
    

    



# ===============  ROUTER  ===============
def main():
    if len(sys.argv) < 2:
        print("Available commands: add-member")
        return
    
    cmd = sys.argv[1]

    if cmd == "add-member":
        cmd_add_member()
    elif cmd == "list-member":
        cmd_list_member()
    elif cmd == "archive-members":
        cmd_archive_member()
    elif cmd == "reactivate-member":
        cmd_reactivate_member()
    elif cmd == "add-income":
        cmd_add_income()
    
    else:
        print("Unknown command")

if __name__ == "__main__":
    main()

