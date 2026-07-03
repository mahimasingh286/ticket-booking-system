

The Ticket Booking System is designed to handle movie and concert ticket reservations with seat selection, seat holding, automatic seat release, waitlist management, QR code ticket generation, and role-based access control. The system supports three roles: Admin, Organiser, and Customer.

The backend is implemented using Flask and SQLite, while the frontend uses HTML, CSS, and Jinja templates. The application focuses on preventing double booking, handling sold-out events through waitlists, and automatically reallocating cancelled seats.

Seat Hold and TTL Mechanism

When a customer selects a seat, the system does not immediately book it. Instead, the seat is placed in a temporary held state.

Each seat record contains:

status
hold_until
held_by

The status can be:

available
held
booked

When a customer clicks "Hold Seat":

The seat status changes from available to held.
The held_by field stores the user ID.
The hold_until field stores the current timestamp plus the configured hold duration (10 minutes).

Example:

hold_until = current_time + 10 minutes

During this period, other users cannot hold or book the same seat.

If the user successfully completes the booking before expiry, the seat status changes to booked.

If the booking is abandoned, the seat is automatically released by the TTL cleanup mechanism.

Auto Release of Expired Holds

A background cleanup process checks for expired holds.

The system identifies seats where:

status='held'
AND hold_until < current_time

These seats are automatically updated:

status = available
hold_until = NULL
held_by = NULL

This prevents seats from remaining locked indefinitely and ensures maximum seat availability.

Concurrency Prevention

A major challenge in ticket booking systems is preventing multiple users from booking the same seat simultaneously.

The application uses database-level validation before any seat hold or booking operation.

Before holding a seat:

SELECT * FROM seats
WHERE id=?
AND status='available'

The seat is only updated if it is still available.

Before booking:

SELECT * FROM seats
WHERE id=?
AND status='held'

The booking succeeds only when the seat is currently held by the requesting user.

This approach ensures that two customers cannot successfully hold or book the same seat at the same time.

Waitlist Auto Assignment Flow

When all seats in a category are sold out, customers can join a waitlist.

The waitlist table stores:

user_id
event_id
category
joined_at
status
offer_until

Customers are processed on a first-come-first-served basis.

Waitlist statuses include:

waiting
offered
completed
expired

When a booking is cancelled:

The cancelled seat becomes available.
The system checks the waitlist for the corresponding event and category.
The earliest waiting customer is selected.
The seat is temporarily assigned to that customer.
Waitlist status changes to offered.
Time-Limited Offer Handling

To prevent waitlisted seats from remaining blocked forever, each offer includes an expiration time.

When a seat is offered:

offer_until = current_time + 15 minutes

The user can view offers in the "My Seat Offers" page.

If the customer claims the seat before expiry:

A booking record is created.
The seat status changes to booked.
Waitlist status changes to completed.

If the offer expires:

The seat is released.
Waitlist status changes to expired.
The next customer in the queue receives the offer.

This guarantees fair seat allocation and efficient utilization of cancelled seats.

QR Code Ticket Generation

After successful booking:

A unique booking reference is generated.

Example:

BK1412
A QR code is generated using the Python QRCode library.
The QR image is stored inside:
static/qrcodes/
The booking record stores the QR image path.

The QR code can later be used for ticket verification during event entry.

Database Design

Main tables:

Users
id
name
email
password
role
Venues
id
venue_name
rows_count
cols_count
Events
id
title
event_type
venue_id
event_date
event_time
premium_price
standard_price
created_by
Seats
id
event_id
seat_number
category
status
hold_until
held_by
Bookings
id
booking_reference
user_id
event_id
seat_id
booking_time
qr_path
Waitlist
id
user_id
event_id
category
joined_at
offer_until
status
