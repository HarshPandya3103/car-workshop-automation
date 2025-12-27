from appointment_logic import get_available_slots, book_slot

date = "2025-01-25"
issue = "brake_issue"

slots = get_available_slots(date, issue)

print("Available slots:")
for i, s in enumerate(slots, 1):
    print(i, s)

# Book first slot
if slots:
    book_slot("Rahul", issue, date, slots[0][0], slots[0][1])
    print("Slot booked successfully")
