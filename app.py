import csv
import argparse
from decimal import Decimal
from helpers import (
    # CSV + schemas
    MEMBERS_CSV, INCOME_CSV, EXPENSES_CSV, LIABILITIES_CSV, ALLOCATIONS_CSV,
    MEMBER_FIELDS, INCOME_FIELDS, EXPENSE_FIELDS, LIAB_FIELDS, ALLOC_KINDS, 
    ALLOC_FIELDS, FIELD_NORMALIZERS, ALLOC_MAP, EXPENSE_FIELD_NORMALIZERS,
    # I/O
    read_rows, write_rows, load, save,
    # finders
    find_first, find_index,
    # validators/parsers
    parse_amount, format_amount, validate_date, to_amount, validate_month,
    # members helpers
    member_by_id, member_exists, member_active,
    # Transaction and Expenses
    txn_id, exp_id, next_id, require, UserError,
    # No Duplicates
    check_duplicate
)

# ================== ALL CMD MEMBER ==================

def cmd_add_member(args):
    name = args.name.strip()
    require(len(name) > 0, "Name cannot be empty.")
    rows = load(MEMBERS_CSV)

    for r in rows:
        if r.get("name", "").strip().lower() == name.lower():
            print(f"Member '{name}' already exists.")
            return 0
        
    ids = []
    for r in rows:
        try:
            ids.append(int(r["id"]))
        except (KeyError, ValueError, TypeError):
            pass
    max_id = max(ids, default = 0)
    new_id = str(max_id + 1)

    rows.append({"id": new_id, "name": name, "status": "1"})
    save(MEMBERS_CSV, rows, MEMBER_FIELDS)
    print(f"✅ Added member id = {next_id}: {name}")
    return 0

def cmd_list_members(args):
    rows = load(MEMBERS_CSV)

    if args.all:
        show_me = rows
    elif args.inactive:
        show_me = [r for r in rows if r.get("status", "1") != "1"]
    else:
        show_me = [r for r in rows if r.get("status", "1") == "1"]
# edge cases
    if not show_me:
        print("No record yet.")
        return 0
    if not args.no_header:
        print("id,name,status")
    
    for r in sorted(show_me, key=lambda r: int(r.get("id", "0"))):
        print(f'{r.get("id", "")},{r.get("name", "")},{r.get("status", "1")}')
    return 0

def cmd_archive_member(args):
    rows = load(MEMBERS_CSV)

    m = member_exists(args.member_id)
    if m.get("status", "1") != "1":
        print(f'Member id={args.member_id} ("{m.get("name","")}") is already INACTIVE.')
        return 0
    
    idx = find_index(rows, lambda r: str(r.get("id")) == str(args.member_id))
    if idx is None:
        raise UserError(f'Internal error: member id={args.member_id} not found in list')
    
    rows[idx]["status"] = "0"
    save(MEMBERS_CSV, rows, MEMBER_FIELDS)
    print(f'Archived member id={args.member_id}: {m.get("name","")}')
    return 0
    
def cmd_reactivate_member(args):
    rows = load(MEMBERS_CSV)

    m = member_exists(args.member_id)
    if m.get("status", "1") == "1":
        print(f"Member with id={args.member_id} is already ACTIVE.")
        return 0
    
    idx = find_index(rows, lambda r: str(r.get("id")) == str(args.member_id))
    rows[idx]["status"] = "1"
    save(MEMBERS_CSV, rows, MEMBER_FIELDS)
    print(f'Reactivated member id={args.member_id}: {m.get("name", "")}.')
    return 0

def cmd_rename_member(args):
    new_name_str = " ".join(args.new_name).strip()
    require(len(new_name_str) > 0, "New name cannot be empty.")
    rows = load(MEMBERS_CSV)
    m = member_exists(args.member_id)
    if m.get("name", "").strip() == new_name_str:
        print(f'Member id={args.member_id} already named "{new_name_str}".')
        return 0
    
    idx = find_index(rows, lambda r: str(r.get("id")) == str(args.member_id))
    if idx is None:
        raise UserError("Internal error: member not in list")
    
    rows[idx]["name"] = new_name_str
    save(MEMBERS_CSV, rows, MEMBER_FIELDS)
    print(f'Renamed member id={args.member_id}: "{m.get("name","")}" -> "{new_name_str}"')
    return 0

# ================== ALL CMD INCOME ==================
def cmd_add_income(args):
    dt = validate_date(args.date)
    mmbr = member_active(args.member_id)
    ctgry = args.category # "Tithe" | "Offering" | "Mission" | "Vision"
    amt = parse_amount(args.amount)
    notes = " ".join(args.notes).strip()
    rows = load(INCOME_CSV)

    if check_duplicate(rows, date=dt, member_id=args.member_id, category=ctgry):
        print("⚠️ Duplicate income — same date, member, and category.")
        return 0

    if ctgry in ("Tithe", "Offering"):
        new_id = next_id(rows, "T")
        rows.append({
             "id": new_id,
            "date": dt,
            "member_id": args.member_id,
            "category": ctgry,
            "amount": amt,
            "notes": notes
        })
        save(INCOME_CSV, rows, INCOME_FIELDS)
        print(f'✅ Added income {new_id}: {dt}, member={mmbr.get("name","")}, category={ctgry}, amount={format_amount(amt)}')
        return 0

    # MISSION or VISION ALLOCATION
    else:
        kind = ALLOC_KINDS["MISSION"] if ctgry == "Mission" else ALLOC_KINDS["VISION"]   
        a_rows = load(ALLOCATIONS_CSV)
        new_aid = next_id(a_rows, "A")
        a_rows.append({
            "id": new_aid,
            "date": dt,
            "member_id": args.member_id,
            "kind": kind,
            "amount": amt,
            "notes": notes
        })
        save(ALLOCATIONS_CSV, a_rows, ALLOC_FIELDS)
        print(f"Recorded church allocation {kind} = {format_amount(amt)}")
        return 0

def cmd_list_income(args):
    rows = load(INCOME_CSV)

    if not rows:
        print("No records yet.")
        return 0
    
    # Time filter
    if args.month:
        m = validate_month(args.month)
        rows = [r for r in rows if r.get("date", "").startswith(m)]
    elif args.range:
        start = validate_date(args.range[0])
        end = validate_date(args.range[1])
        require(start <= end, "Start date must be <= end date.")
        rows = [r for r in rows if start <= r.get("date", "") <= end]

    # Member filter
    if args.member_id:
        rows = [r for r in rows if r.get("member_id", "") == args.member_id]

    # Category filter
    if args.category:
        rows = [r for r in rows if r.get("category", "") == args.category]

    if not rows:
        print("No matching income records.")
        return 0

    rows = sorted(rows, key=lambda r: (r.get("date", ""), r.get("id", "")))
    if not args.no_header:
        print("id,date,member_id,category,amount,notes")

    for r in rows:
        print(f'{r.get("id", "")},{r.get("date", "")},{r.get("member_id", "")},{r.get("category", "")},{r.get("amount", "")},{r.get("notes", "")}')
    return 0

def cmd_list_allocations(args):
    rows = load(ALLOCATIONS_CSV)

    if not rows:
        print("No records yet.")
        return 0
    
    #Time filter
    if args.month:
        m = validate_month(args.month)
        rows = [r for r in rows if r.get("date", "").startswith(m)]
    elif args.range:
        start = validate_date(args.range[0])
        end = validate_date(args.range[1])
        require(start <= end, "Start date must be <= end date.")
        rows = [r for r in rows if start <= r.get("date", "") <= end]

    # Member filter
    if args.member_id:
        rows = [r for r in rows if r.get("member_id", "") == args.member_id]

    # kind filter
    if args.kind:
        aloc = ALLOC_MAP[args.kind]
        rows = [r for r in rows if r.get("kind", "") == aloc]

    if not rows:
        print("No matching allocations record.")
        return 0
    
    rows = sorted(rows, key=lambda r: (r.get("date", ""), r.get("id", "")))
    if not args.no_header:
        print("id,date,member_id,kind,amount,notes")

    for r in rows:
        print(f'{r.get("id", "")},{r.get("date", "")},{r.get("member_id", "")},{r.get("kind", "")},{r.get("amount", "")},{r.get("notes", "")}')
    return 0

def cmd_edit_income(args):
    rows = load(INCOME_CSV)
    txn_id = args.txn_id
    idx = find_index(rows, lambda r: r.get("id") == txn_id)
    if idx is None:
        raise UserError(f"Income transaction not found {txn_id}")
    
    field = args.field
    value_str = " ".join(args.value).strip()
    try:
        normalizer = FIELD_NORMALIZERS[field]
    except KeyError:
        raise UserError(f"Unsupported field: {field}")

    new_value = normalizer(value_str)
    rows[idx][field] = new_value
    save(INCOME_CSV, rows, INCOME_FIELDS)
    print(f'✅ Edited income {args.txn_id}: {field} -> {rows[idx][field]}')
    return 0

def cmd_edit_allocation(args):
    rows = load(ALLOCATIONS_CSV)
    txn_id = args.txn_id
    
    aidx = find_index(rows, lambda r: r.get("id") == txn_id)
    if aidx is None:
        raise UserError(f"Allocation transaction not found {txn_id}.")
    
    a_field = args.field
    a_value_str =  " ".join(args.value).strip()
    
    try:
        normalizer = FIELD_NORMALIZERS[a_field]
    except KeyError:
        raise UserError (f"Unsupported field: {a_field}")
    
    new_a_value = normalizer(a_value_str)
    rows[aidx][a_field] = new_a_value
    save(ALLOCATIONS_CSV, rows, ALLOC_FIELDS)
    print(f'✅ Edited allocations {args.txn_id}: {a_field} -> {rows[aidx][a_field]}')
    return 0
   
def cmd_add_expense(args):
    dt = validate_date(args.date)
    ctgry = args.category
    amt = parse_amount(args.amount)
    notes = " ".join(args.notes).strip()
            
    rows = load(EXPENSES_CSV)
    if check_duplicate(rows, date=dt, amount=amt, category=ctgry):
        print("⚠️ Duplicate expense — same date, amount, and category.")
        return 0

    new_id = next_id(rows, "E")
    rows.append({
        "id": new_id,
        "date": dt,
        "category": ctgry,
        "amount": amt,
        "notes": notes
    })
    save(EXPENSES_CSV, rows, EXPENSE_FIELDS)
    print(f'✅ Added new expense {new_id}: {dt}, category={ctgry}, amount={format_amount(amt)}')
    return 0

def cmd_list_expenses(args):
    rows = load(EXPENSES_CSV)
     
    if not rows:
        print("No records yet.")
        return 0
    
    # Time filter
    if args.month:
        m = validate_month(args.month)
        rows = [r for r in rows if r.get("date", "").startswith(m)]
    elif args.range:
        start = validate_date(args.range[0])
        end = validate_date(args.range[1])
        require(start <= end, "Start date must be <= end date.")
        rows = [r for r in rows if start <= r.get("date", "") <= end]

    # Category filter
    if args.category:
        rows = [r for r in rows if r.get("category", "") == args.category]

    if not rows:
        print("No matching expense records.")
        return 0
    
    rows = sorted(rows, key=lambda r: (r.get("date", ""), r.get("id", "")))
    if not args.no_header:
        print("id,date,category,amount,notes")

    for r in rows:
        print(f'{r.get("id", "")},{r.get("date", "")},{r.get("category", "")},{r.get("amount", "")},{r.get("notes", "")}')
    return 0

def cmd_edit_expense(args):
    rows = load(EXPENSES_CSV)
    exp_id = args.id

    eidx = find_index(rows, lambda r: r.get("id", "") == exp_id)
    if eidx is None:
        raise UserError(f"Expense transaction not found {exp_id}")
    
    e_field = args.field
    e_value = " ".join(args.value).strip()

    try:
        normalizer = EXPENSE_FIELD_NORMALIZERS[e_field]
    except KeyError:
        raise UserError (f"Unsupported field: {e_field}")
    
    new_e_value = normalizer(e_value)
    rows[eidx][e_field] = new_e_value
    save(EXPENSES_CSV, rows, EXPENSE_FIELDS)
    print(f'✅ Edited expense {exp_id}: {e_field} -> {rows[eidx][e_field]}')
    return 0

def cmd_summary_month(args):
    start = validate_month(args.start)
    end = validate_month(args.end)
    require(start <= end, "Start month must be <= end month")
    income_rows = load(INCOME_CSV)
    expense_rows = load(EXPENSES_CSV)
    alloc_rows = load(ALLOCATIONS_CSV)

    # Filter by date range
    def in_range(row):
        d = row.get("date", "")
        return start <= d[:7] <= end
    
    income_rows = [r for r in income_rows if in_range(r)]
    expense_rows = [r for r in expense_rows if in_range(r)]
    alloc_rows = [r for r in alloc_rows if in_range(r)]
    
    # Filter by name
    if args.member_id:
        income_rows = [r for r in income_rows if r.get("member_id") == args.member_id]
        alloc_rows = [r for r in alloc_rows if r.get("member_id") == args.member_id]
    
    # Helper for total
    def total_amount(rows):
        total = Decimal("0")
        for r in rows:
            try:
                total += Decimal(r.get("amount", "0"))
            except:
                pass
        return total
    
    # Totals
    tithes = total_amount([r for r in income_rows if r.get("category") == "Tithe"])
    offerings = total_amount([r for r in income_rows if r.get("category") == "Offering"])
    missions = total_amount([r for r in alloc_rows if r.get("kind") == ALLOC_KINDS["MISSION"]])
    visions = total_amount([r for r in alloc_rows if r.get("kind") == ALLOC_KINDS["VISION"]])
    income_total = tithes + offerings
    expense_total = missions + visions

    pastor_support = tithes * Decimal("0.10")
    main_church_tithe =  tithes * Decimal("0.10")

    print("=" * 40)
    print(f"SUMMARY REPORT ({start} → {end})")
    if args.member_id:
        print(f"Member ID: {args.member_id}")
    print("=" * 40)

    # Income
    print("\n--- INCOME ---")
    print(f"Tithes: {format_amount(str(tithes))}")
    print(f"Offerings: {format_amount(str(offerings))}")
    print(f"Total Local Income: {format_amount(str(income_total))}")

    # Member contribution log
    if args.member_id:
        print("\n--- MEMBER CONTRIBUTION LOG ---")
        if not income_rows:
            print("No records found for this member.")
        else:
            for r in sorted(income_rows, key=lambda x: x.get("date", "")):
                print(f"{r.get('date','')}: {r.get('category','')} = {format_amount(r.get('amount','0'))} | Notes: {r.get('notes','')}")

    # Expenses
    print("\n--- EXPENSES ---")
    print(f"Total Expenses: {format_amount(str(expense_total))}")
    print(f"Pastor Support (10% of Tithes): {format_amount(str(pastor_support))}")
    print(f"Main Church Tithes (10% of Tithes): {format_amount(str(main_church_tithe))}")

    # Allocations
    print("\n--- ALLOCATIONS ---")
    print(f"Mission: {format_amount(str(missions))}")
    print(f"Vision: {format_amount(str(visions))}")

    # Net
    net_cash = income_total - expense_total
    print("\n--- NET CASH POSITION ---")
    print(f"Net (Income - Expenses): {format_amount(str(net_cash))}")
    print("=" * 40)

    return 0


# ==================== PARSER ======================
def build_parser():
    p = argparse.ArgumentParser(description="Church Finance CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

# command: add-member
    sp = sub.add_parser("add-member", help="Command for adding a member")
    sp.add_argument("name", help='Full name, ex: "Chester Nicko Flores"')
    sp.set_defaults(func=cmd_add_member)

# command: list-member
    sp = sub.add_parser("list-members", help="Command for listing members")
    sp.add_argument("--no-header", action="store_true")
    g = sp.add_mutually_exclusive_group()
    g.add_argument("--all", action="store_true", help="Show all members")
    g.add_argument("--inactive", action="store_true", help="Show inactive members only")
    sp.set_defaults(func=cmd_list_members)

# command: archive-member
    sp = sub.add_parser("archive-member", help="Command to archive a member.")
    sp.add_argument("member_id")
    sp.set_defaults(func=cmd_archive_member)

# command: reactivate-member
    sp = sub.add_parser("reactivate-member", help="Command to reactivate a member.")
    sp.add_argument("member_id")
    sp.set_defaults(func=cmd_reactivate_member)

# command: rename-member
    sp = sub.add_parser("rename-member", help= "Command for renaming members.")
    sp.add_argument("member_id")
    sp.add_argument("new_name", nargs='+', help="New full name")
    sp.set_defaults(func=cmd_rename_member)

# command: add-income
    sp = sub.add_parser("add-income", help="Command to add income.")
    sp.add_argument("date", help="Date in YYYY-MM-DD format")
    sp.add_argument("member_id", help="Member ID")
    sp.add_argument("category", choices=["Tithe", "Offering","Mission", "Vision"])
    sp.add_argument("amount", help="Amount of income")
    sp.add_argument("notes", nargs="*", help="Optional notes")
    sp.set_defaults(func=cmd_add_income)

# command: list-income
    sp = sub.add_parser("list-income", help="Command to see the list of income.")
    sp.add_argument("--no-header", action="store_true")
    filt = sp.add_mutually_exclusive_group()
    filt.add_argument("--month", help="YYYY-MM")
    filt.add_argument("--range", nargs=2, metavar=("START", "END"), help="YYYY-MM-DD YYYY-MM-DD")
    sp.add_argument("--member", dest="member_id")
    sp.add_argument("--category", choices=["Tithe", "Offering"])
    sp.set_defaults(func=cmd_list_income)

# command: list-allocations
    sp = sub.add_parser("list-allocations", help="Command to see the list of allocations.")
    sp.add_argument("--no-header", action="store_true")
    filt = sp.add_mutually_exclusive_group()
    filt.add_argument("--month", help="YYYY-MM")
    filt.add_argument("--range", nargs=2, metavar=("START", "END"), help="YYYY-MM-DD YYYY-MM-DD")
    sp.add_argument("--member", dest="member_id")
    sp.add_argument("--kind", choices=["Mission", "Vision"])
    sp.set_defaults(func=cmd_list_allocations)

# command: edit-income
    sp = sub.add_parser("edit-income", help="Command to edit an income by transaction ID.")
    sp.add_argument("--no-header", action="store_true")
    sp.add_argument("txn_id", help="Transaction ID of the income to edit.")
    sp.add_argument("field", choices=["date", "member_id", "category", "amount", "notes"])
    sp.add_argument("value", nargs="+", help="New value for the field.")
    sp.set_defaults(func=cmd_edit_income)

# command: edit-allocation
    sp = sub.add_parser("edit-allocation", help="Command to edit allocations.")
    sp.add_argument("txn_id", help="Allocation ID like A1")
    sp.add_argument("field", choices=["date", "member_id", "kind", "amount", "notes"])
    sp.add_argument("value", nargs='+', help="New value")
    sp.set_defaults(func=cmd_edit_allocation)

# command: add-expense
    expense_categories=["Rent", "Utilities", "Maintenance", "Supplies", "Tithe", "Special Offering", "Pastor's Support", "Miscellaneous"]

    sp = sub.add_parser("add-expense", help="Command to add expenses.")
    sp.add_argument("date", help="Date in YYYY-MM-DD format")
    sp.add_argument("category", choices=expense_categories)
    sp.add_argument("amount", help="Amount of expense")
    sp.add_argument("notes", nargs="*", help="Optional notes")
    sp.set_defaults(func=cmd_add_expense)

# command: list-expense
    sp = sub.add_parser("list-expenses", help="Command to list expenses")
    sp.add_argument("--no-header", action="store_true")
    efilt = sp.add_mutually_exclusive_group()
    efilt.add_argument("--month", help="YYYY-MM")
    efilt.add_argument("--range", nargs=2, metavar=("START", "END"))
    sp.add_argument("--category", choices=expense_categories)
    sp.set_defaults(func=cmd_list_expenses)

# command: edit-expense
    sp = sub.add_parser("edit-expense", help="Command to edit an expense row")
    sp.add_argument("id", help="ID of the expenses to edit.")
    sp.add_argument("field", choices=["date","category","amount","notes"])
    sp.add_argument("value", nargs="+", help="New value for the field.")
    sp.set_defaults(func=cmd_edit_expense)

# command: summary reports
    sp = sub.add_parser("summary", help="Show monthly summary report.")
    sp.add_argument("--start", required=True, help="Start month (YYYY-MM)")
    sp.add_argument("--end", required=True, help="End month (YYYY-MM)")
    sp.add_argument("--member", dest="member_id", help="Optional member ID filter")
    sp.set_defaults(func=cmd_summary_month)

    return p

# =============================== MAIN =================================
def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except UserError as e:
        print(e)
        return 1
    
if __name__ == "__main__":
    import sys
    sys.exit(main())