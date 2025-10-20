import csv
import argparse
from helpers import (
    # CSV + schemas
    MEMBERS_CSV, INCOME_CSV, EXPENSES_CSV, LIABILITIES_CSV,
    MEMBER_FIELDS, INCOME_FIELDS, EXPENSE_FIELDS, LIAB_FIELDS,
    # I/O
    read_rows, write_rows, load, save,
    # validators/parsers
    parse_amount, format_amount, validate_date,
    # members helpers
    member_by_id, member_exists, member_active,
    # misc
    txn_id, require, UserError
)

parser = argparse.ArgumentParser(description="Church Finance CLI")
sub = parser.add_subparsers(dest="cmd", required=True)

# command: add-member
m_add = sub.add_parser("add-member", help="Command for adding a member")
m_add.add_argument("name")

# command: list-member
m_list = sub.add_parser("list-members", help="Command for listing members")
m_list.add_argument("--all", action="store_true")
m_list.add_argument("--active", action="store_true")
m_list.add_argument("--inactive", action="store_true")

# command: archive-member
m_archive = sub.add_parser("archive-member", help="Command to archive a member.")
m_archive.add_argument("member_id")

# command: reactivate-member
m_reactivate = sub.add_parser("reactivate-member", help="Command to reactivate a member.")
m_reactivate.add_argument("member_id")

# command: rename-member
m_rename = sub.add_parser("rename-member", help= "Command for renaming members.")
m_rename.add_argument("member_id")
m_rename.add_argument("new_name", nargs='*', help="New full name")

# command: add-income
m_add_income = sub.add_parser("add-income", help="Command to add income.")
m_add_income.add_argument("date", help="Date in YYYY-MM-DD format")
m_add_income.add_argument("member_id", help="Member ID")
m_add_income.add_argument("category", help="Income category (Tithe, Offering, Mission, Vision)")
m_add_income.add_argument("amount", help="Amount of income")
m_add_income.add_argument("notes", nargs="*", help="Optional notes")

# command: list-income
m_list_income = sub.add_parser("list-income", help="Command to see the list of income.")
m_list_income.add_argument("--member", help="List income by member")
m_list_income.add_argument("--category", help="List income by category")
g = m_list_income.add_mutually_exclusive_group()
g.add_argument("--month", metavar="YYYY-MM")
g.add_argument("--range", nargs=2, metavar=("FROM", "TO"))

# command: edit-income
m_edit_income = sub.add_parser("edit-income", help="Command to edit an income by transaction ID.")
m_edit_income.add_argument("txn_id", help="Transaction ID of the income to edit.")
m_edit_income.add_argument("field", choices=["date", "category", "amount", "notes"])
m_edit_income.add_argument("value", nargs="*", help="New value for the field.")

# command: add-expense
m_add_expense = sub.add_parser("add-expense", help="Command to add expenses.")
m_add_expense.add_argument("date", help="Date in YYYY-MM-DD format")
m_add_expense.add_argument("category", help="Expense category (Rent, Utilities, Maintenance, Supplies, Tithes, Miscellaneous)")
m_add_expense.add_argument("amount", help="Amount of expense")
m_add_expense.add_argument("notes", nargs="*", help="Optional notes")

# command: list-expense
m_list_expenses = sub.add_parser("list-expenses", help="Command to list expenses")
m_list_expenses.add_argument("--category", help="Filter expenses by category.")
g = m_list_expenses.add_mutually_exclusive_group()
g.add_argument("--month", metavar="YYYY-MM")
g.add_argument("--range", nargs=2, metavar=("FROM", "TO"))

# command: edit-expense
m_edit_expense = sub.add_parser("edit-expense", help="Command to edit expenses by ID")
m_edit_expense.add_argument("id", help="ID of the expenses to edit.")
m_edit_expense.add_argument("field", choices=["date", "category", "amount", "notes"], help="Field to edit")
m_edit_expense.add_argument("value", nargs="*", help="New value for the field.")

# command: show-allocations
m_show_allocations = sub.add_parser("show-allocations", help="Command to show current amount of allocations by kind.")
m_show_allocations.add_argument("--kind", choices=["all", "tithe", "mission", "vision"], default="all", help="Which allocations to show(default: all)")

# command: summary reports
m_summary = sub.add_parser("summary-month", help="Show monthly summary report.")
m_summary.add_argument("month", metavar="YYYY-MM", help="Month to summarize (YYYY-MM)")

args = parser.parse_args()

# ================== ALL CMD MEMBER ==================
def cmd_add_member(name: str):
    name = name.strip()
    require(len(name) > 0, "Name cannot be empty.")
    rows = load(MEMBERS_CSV)

    ids = []
    for r in rows:
        try:
            ids.append(int(r["id"]))
        except (KeyError, ValueError, TypeError):
            pass
    max_id = max(ids, default = 0)
    next_id = str(max_id + 1)

    rows.append({"id": next_id, "name": name, "active": "1"})
    save(MEMBERS_CSV, rows, MEMBER_FIELDS)
    print(f"✅ Added member id = {next_id}: {name}")
    

if args.cmd == "add-member":
    cmd_add_member(args.name)

elif args.cmd == "list-members":
    if args.all:
        print("Listing all members.")
    elif args.active:
        print("Listing active members")
    elif args.inactive:
        print("Listing inactive members")

elif args.cmd == "archive-member":
   print(f"Archived member {args.member_id}.")

elif args.cmd == "reactivate-member":
    print(f"Reactivated member {args.member_id}.")

elif args.cmd == "rename-member":
    print(f"[STUB] Would rename member {args.member_id} to {' '.join(args.new_name)}")

elif args.cmd == "add-income":
    print(f"[STUB] Would add income: date={args.date}, member={args.member_id}, "
          f"category={args.category}, amount={args.amount}, notes={args.notes}")
    
elif args.cmd == "list-income":
    print(f"[STUB] Would list income: month={args.month}, range={args.range}, "
          f"member={args.member}, category={args.category}")
    
elif args.cmd == "edit-income":
    print(f"[STUB] Would edit income {args.txn_id}, field={args.field}, new value={' '.join(args.value)}")
    
elif args.cmd == "add-expense":
    print(f"[STUB] Would add expense: date={args.date}, category={args.category}, "
          f"amount={args.amount}, notes={args.notes}")
    
elif args.cmd == "list-expenses":
    print(f"[STUB] Would list expenses: month={args.month}, range={args.range}, category={args.category}")

elif args.cmd == "edit-expense":
    print(f"[STUB] Would edit expense {args.id}, field={args.field}, new value={' '.join(args.value)}")

elif args.cmd == "show-allocations":
    print(f"[STUB] Would show allocations of kind={args.kind}")

elif args.cmd == "summary-month":
    print(f"[STUB] Would summarize month {args.month}")