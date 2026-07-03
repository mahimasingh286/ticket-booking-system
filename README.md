You can directly put this in your System Design Write-up (under 800 words):

System Design – Ticket Booking System
1. Seat Hold and TTL Mechanism

To prevent seat conflicts during booking, the system uses a seat hold mechanism. When a customer selects a seat, its status changes from available to held and the user ID is stored in the held_by field. A timestamp is stored in hold_until, typically 10 minutes from the time of selection.

While a seat is held, other users cannot select or book it. Before displaying the seat map, the system checks for expired holds. If the current time exceeds hold_until, the seat is automatically released by updating its status back to available and clearing the hold information. This ensures abandoned checkouts do not block seat availability.

2. Concurrency Prevention

The system prevents multiple users from booking the same seat simultaneously using database-level seat status validation.

Before creating a booking, the application checks whether the seat is still in a valid state (held by the current user). If the seat has already been booked or held by another user, the booking request is rejected.

Booking flow:

User selects seat.
Seat status changes to held.
System verifies seat ownership during payment.
Booking record is created.
Seat status changes to booked.

This approach ensures that two customers cannot successfully book the same seat at the same time.

3. Waitlist Auto-Assignment Flow

When all seats for an event or category are occupied, customers can join a waitlist. The waitlist stores:

User ID
Event ID
Seat Category
Join Time
Status

Waitlist entries follow a First-In-First-Out (FIFO) order.

When a customer cancels a booking:

The booking is removed.
The system searches for the earliest waitlisted customer.
The cancelled seat is temporarily assigned to that customer.
Seat status changes to held.
Waitlist status changes from waiting to offered.

This automatically reallocates cancelled seats instead of leaving them unused.
