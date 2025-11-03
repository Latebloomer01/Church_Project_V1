# test_helpers.py
from helpers import (
    require, UserError,
    parse_amount, format_amount, validate_date,
    member_by_id, member_exists, member_active,
    txn_id, write_rows, read_rows,
    MEMBER_FIELDS
)
from decimal import Decimal

# ================== BASIC VALIDATIONS ==================
print("== Testing require ==")
try:
    require(2 > 1, "This should pass")
    print("Pass: require(2 > 1)")
    require(1 > 2, "This should fail")
except UserError as e:
    print("Caught UserError:", e)


print("\n== Testing parse_amount + format_amount ==")
print(parse_amount("10"))      # '10.00'
print(parse_amount("10.5"))    # '10.50'
print(format_amount("1234.5")) # '€1,234.50'


print("\n== Testing validate_date ==")
print(validate_date("2025-10-17"))  # OK
try:
    validate_date("2025-02-30")     # Invalid date
except UserError as e:
    print("Caught UserError:", e)


# ================== MEMBERS (USING TEMP FILE) ==================
print("\n== Testing members ==")
rows = [
    {"id": "1", "name": "Alice", "active": "1"},
    {"id": "2", "name": "Bob", "active": "0"}
]
write_rows("test_members.csv", rows, MEMBER_FIELDS)  # write to temp CSV
print(read_rows("test_members.csv"))

print(member_by_id("1"))          # Alice
print(member_exists("1"))         # Alice
try:
    member_exists("9")            # Not found
except UserError as e:
    print("Caught UserError:", e)

try:
    member_active("2")            # Bob is inactive
except UserError as e:
    print("Caught UserError:", e)


# ================== TRANSACTION IDS ==================
print("\n== Testing txn_id ==")
print(txn_id([]))                                # T1
print(txn_id([{"id": "T1"}, {"id": "T7"}]))      # T8
