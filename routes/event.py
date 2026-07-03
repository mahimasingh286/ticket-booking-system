from flask import Blueprint, flash, render_template, request, redirect, session
from database import get_db_connection
from datetime import datetime, timedelta
from flask import current_app
from flask_mail import Mail
from utils.email_service import send_ticket_email
import qrcode
import os

event = Blueprint("event", __name__)


def process_expired_offers():

    conn = get_db_connection()

    current_time = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    expired_offers = conn.execute(
        """
        SELECT *
        FROM waitlist
        WHERE status='offered'
        AND offer_until <= ?
        """,
        (current_time,)
    ).fetchall()

    for offer in expired_offers:

        # mark old offer expired
        conn.execute(
            """
            UPDATE waitlist
            SET status='expired'
            WHERE id=?
            """,
            (offer["id"],)
        )

        # find seat currently held for this user
        seat = conn.execute(
            """
            SELECT *
            FROM seats
            WHERE held_by=?
            AND event_id=?
            AND status='held'
            """,
            (
                offer["user_id"],
                offer["event_id"]
            )
        ).fetchone()

        if not seat:
            continue

        # find next waiting user
        next_user = conn.execute(
            """
            SELECT *
            FROM waitlist
            WHERE event_id=?
            AND status='waiting'
            ORDER BY id
            LIMIT 1
            """,
            (offer["event_id"],)
        ).fetchone()

        if next_user:

            offer_until = (
                datetime.now() +
                timedelta(minutes=10)
            ).strftime("%Y-%m-%d %H:%M:%S")

            conn.execute(
                """
                UPDATE seats
                SET held_by=?
                WHERE id=?
                """,
                (
                    next_user["user_id"],
                    seat["id"]
                )
            )

            conn.execute(
                """
                UPDATE waitlist
                SET
                    status='offered',
                    offer_until=?
                WHERE id=?
                """,
                (
                    offer_until,
                    next_user["id"]
                )
            )

        else:

            conn.execute(
                """
                UPDATE seats
                SET
                    status='available',
                    held_by=NULL,
                    hold_until=NULL
                WHERE id=?
                """,
                (seat["id"],)
            )

    conn.commit()
    conn.close()
# ==========================
# CREATE VENUE
# ==========================

@event.route("/create_venue", methods=["GET", "POST"])
def create_venue():

    if request.method == "POST":

        venue_name = request.form["venue_name"]
        rows_count = request.form["rows_count"]
        cols_count = request.form["cols_count"]

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO venues
            (venue_name, rows_count, cols_count)
            VALUES (?, ?, ?)
            """,
            (venue_name, rows_count, cols_count)
        )

        conn.commit()
        conn.close()

        return redirect("/venues")

    return render_template("create_venue.html")


# ==========================
# VIEW VENUES
# ==========================

@event.route("/venues")
def venues():

    conn = get_db_connection()

    venues = conn.execute(
        "SELECT * FROM venues"
    ).fetchall()

    conn.close()

    return render_template(
        "venues.html",
        venues=venues
    )


# ==========================
# CREATE EVENT
# ==========================

@event.route("/create_event", methods=["GET", "POST"])
def create_event():

    conn = get_db_connection()

    venues = conn.execute(
        "SELECT * FROM venues"
    ).fetchall()

    if request.method == "POST":

        title = request.form["title"]
        event_type = request.form["event_type"]
        venue_id = request.form["venue_id"]
        event_date = request.form["event_date"]
        event_time = request.form["event_time"]
        premium_price = request.form["premium_price"]
        standard_price = request.form["standard_price"]

        conn.execute(
            """
            INSERT INTO events(
                title,
                event_type,
                venue_id,
                event_date,
                event_time,
                premium_price,
                standard_price,
                created_by
            )
            VALUES(?,?,?,?,?,?,?,?)
            """,
            (
                title,
                event_type,
                venue_id,
                event_date,
                event_time,
                premium_price,
                standard_price,
                session["user_id"]
            )
        )

        conn.commit()

        # ==========================
        # AUTO GENERATE SEATS
        # ==========================

        event_id = conn.execute(
            "SELECT last_insert_rowid()"
        ).fetchone()[0]

        venue = conn.execute(
            """
            SELECT *
            FROM venues
            WHERE id=?
            """,
            (venue_id,)
        ).fetchone()

        rows_count = venue["rows_count"]
        cols_count = venue["cols_count"]

        for row in range(rows_count):

            row_letter = chr(65 + row)

            for col in range(1, cols_count + 1):

                seat_number = f"{row_letter}{col}"

                category = "Premium"

                if row > rows_count // 2:
                    category = "Standard"

                conn.execute(
                    """
                    INSERT INTO seats(
                        event_id,
                        seat_number,
                        category
                    )
                    VALUES(?,?,?)
                    """,
                    (
                        event_id,
                        seat_number,
                        category
                    )
                )

        conn.commit()

        conn.close()

        return redirect("/events")

    conn.close()

    return render_template(
        "create_event.html",
        venues=venues
    )


# ==========================
# VIEW EVENTS
# ==========================

@event.route("/events")
def events():

    conn = get_db_connection()

    search = request.args.get("search", "")
    event_type = request.args.get("event_type", "")

    query = """
    SELECT events.*,
           venues.venue_name
    FROM events
    JOIN venues
    ON events.venue_id = venues.id
    WHERE 1=1
    """

    params = []

    if search:

        query += """
        AND events.title LIKE ?
        """

        params.append(
            f"%{search}%"
        )

    if event_type:

        query += """
        AND events.event_type=?
        """

        params.append(
            event_type
        )

    events = conn.execute(
        query,
        params
    ).fetchall()

    conn.close()

    return render_template(
        "events.html",
        events=events
    )

# ==========================
# DELETE EVENT
# ==========================

@event.route("/delete_event/<int:event_id>", methods=["POST"])
def delete_event(event_id):

    conn = get_db_connection()

    conn.execute(
        "DELETE FROM seats WHERE event_id=?",
        (event_id,)
    )

    conn.execute(
        "DELETE FROM bookings WHERE event_id=?",
        (event_id,)
    )

    conn.execute(
        "DELETE FROM events WHERE id=?",
        (event_id,)
    )

    conn.commit()
    conn.close()

    return redirect("/events")


# ==========================
# SEAT MAP
# ==========================

@event.route("/event_seats/<int:event_id>")
def event_seats(event_id):

    conn = get_db_connection()

    current_time = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn.execute(
        """
        UPDATE seats
        SET
            status='available',
            hold_until=NULL,
            held_by=NULL
        WHERE status='held'
        AND hold_until <= ?
        """,
        (current_time,)
    )

    conn.commit()

    seats = conn.execute(
        """
        SELECT *
        FROM seats
        WHERE event_id=?
        ORDER BY seat_number
        """,
        (event_id,)
    ).fetchall()

    conn.close()

    return render_template(
        "seat_map.html",
        seats=seats
    )
# ==========================
# HOLD SEAT
# ==========================

# ==========================
# HOLD SEAT
# ==========================

@event.route("/hold_seat/<int:seat_id>", methods=["POST"])
def hold_seat(seat_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    seat = conn.execute(
        """
        SELECT *
        FROM seats
        WHERE id=?
        """,
        (seat_id,)
    ).fetchone()

    if seat["status"] != "available":

        conn.close()

        return "Seat Not Available"

    hold_until = (
        datetime.now() +
        timedelta(minutes=10)
    ).strftime("%Y-%m-%d %H:%M:%S")

    print("HOLD UNTIL =", hold_until)

    result = conn.execute(
    """
    UPDATE seats
    SET
        status='held',
        hold_until=?,
        held_by=?
    WHERE id=?
    AND status='available'
    """,
    (
        hold_until,
        session["user_id"],
        seat_id
    )
)

    if result.rowcount == 0:
        conn.commit()
        conn.close()

        return """
        <h2>Seat already selected by another user</h2>
        <a href='/events'>Back</a>
        """

    event_id = seat["event_id"]

    conn.close()

    return redirect(
        f"/event_seats/{event_id}"
    )
    
@event.route("/test_hold")
def test_hold():
    return "HOLD ROUTE WORKING"


# ==========================
# CONFIRM BOOKING
# ==========================

@event.route("/book_seat/<int:seat_id>", methods=["POST"])
def book_seat(seat_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    seat = conn.execute(
        """
        SELECT *
        FROM seats
        WHERE id=?
        """,
        (seat_id,)
    ).fetchone()

    if seat["status"] != "held":

        conn.close()

        return "Seat must be held first"

    booking_reference = f"BK{seat_id}{session['user_id']}"
    qr_filename = f"{booking_reference}.png"

    qr_path = os.path.join(
        "static",
        "qrcodes",
        qr_filename
    )
    os.makedirs("static/qrcodes", exist_ok=True)
    img = qrcode.make(booking_reference)

    img.save(qr_path)

    conn.execute(
        """
        INSERT INTO bookings(
            booking_reference,
            user_id,
            event_id,
            seat_id,
            booking_time,
            payment_status,
            ticket_status,
            refund_status,
            qr_path
        )
        VALUES(?,?,?,?,datetime('now'),?,?,?,?)
        """,
        (
            booking_reference,
            session["user_id"],
            seat["event_id"],
            seat_id,
            "Paid",
            "Confirmed",
            "Not Applicable",
            qr_path
        )
    )

    conn.execute(
        """
        UPDATE seats
        SET
            status='booked',
            hold_until=NULL,
            held_by=NULL
        WHERE id=?
        """,
        (seat_id,)
    )

    conn.commit()
   
    user = conn.execute(
        """
        SELECT *
        FROM users
        WHERE id=?
        """,
        (session["user_id"],)
    ).fetchone()
    mail = Mail(current_app)
    try:
        send_ticket_email(
            mail,
            user["email"],
            booking_reference,
            qr_path
        )
    except Exception as e:
        print("EMAIL ERROR:", e)
    finally:
        conn.close()

    flash("Booking Successful")
    return redirect("/my_bookings")


# ==========================
# JOIN WAITLIST
# ==========================

@event.route("/join_waitlist/<int:event_id>", methods=["GET", "POST"])
def join_waitlist(event_id):

    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        category = request.form["category"]

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO waitlist(
                user_id,
                event_id,
                category,
                joined_at,
                status
            )
            VALUES(?,?,?,?,?)
            """,
            (
                session["user_id"],
                event_id,
                category,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "waiting"
            )
        )

        conn.commit()
        conn.close()

        return "Successfully Added To Waitlist"

    return render_template("waitlist.html")


@event.route("/test_book")
def test_book():
    return "BOOK ROUTE WORKING"

@event.route("/waitlist_test")
def waitlist_test():
    return "WAITLIST ROUTE WORKING"

@event.route("/delete_test")
def delete_test():
    return "DELETE ROUTE WORKING"

# ==========================
# MY BOOKINGS
# ==========================

@event.route("/my_bookings")
def my_bookings():

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    bookings = conn.execute(
        """
        SELECT bookings.*,
               events.title,
               seats.seat_number
        FROM bookings

        JOIN events
        ON bookings.event_id = events.id

        JOIN seats
        ON bookings.seat_id = seats.id

        WHERE bookings.user_id=?
        """,
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return render_template(
        "my_bookings.html",
        bookings=bookings
    )
# ==========================
# CANCEL BOOKING
# ==========================

@event.route("/cancel_booking/<int:booking_id>", methods=["POST"])
def cancel_booking(booking_id):

    conn = get_db_connection()

    booking = conn.execute(
        """
        SELECT *
        FROM bookings
        WHERE id=?
        """,
        (booking_id,)
    ).fetchone()

    if not booking:
        conn.close()
        return "Booking Not Found"

    seat_id = booking["seat_id"]
    event_id = booking["event_id"]

    # Delete booking
    conn.execute(
        """
        DELETE FROM bookings
        WHERE id=?
        """,
        (booking_id,)
    )

    # Find first waiting user
    wait_user = conn.execute(
        """
        SELECT *
        FROM waitlist
        WHERE event_id=?
        AND status='waiting'
        ORDER BY id
        LIMIT 1
        """,
        (event_id,)
    ).fetchone()

    if wait_user:
        offer_until = (
            datetime.now() +
            timedelta(minutes=10)
        ).strftime("%Y-%m-%d %H:%M:%S")

        conn.execute(
            """
            UPDATE seats
            SET
                status='held',
                held_by=?,
                hold_until=?
            WHERE id=?
            """,
            (
                wait_user["user_id"],
                offer_until,
                seat_id
            )
        )
        # set offer_until for the waitlist entry and mark it offered
        offer_until = (
            datetime.now() +
            timedelta(minutes=10)
        ).strftime("%Y-%m-%d %H:%M:%S")

        conn.execute(
            """
            UPDATE waitlist
            SET
                status='offered',
                offer_until=?
            WHERE id=?
            """,
            (
                offer_until,
                wait_user["id"]
            )
        )

    else:
        # No waitlist users -> seat becomes available
        conn.execute(
            """
            UPDATE seats
            SET
                status='available',
                hold_until=NULL,
                held_by=NULL
            WHERE id=?
            """,
            (seat_id,)
        )

    conn.commit()
    conn.close()

    return redirect("/my_bookings")

    # ==========================
# MY WAITLIST OFFERS
# ==========================

@event.route("/my_offers")
def my_offers():
    process_expired_offers()
    if "user_id" not in session:
        return redirect("/login")
    

    conn = get_db_connection()

    offers = conn.execute(
        """
        SELECT *
        FROM waitlist
        WHERE user_id=?
        AND status='offered'
        """,
        (session["user_id"],)
    ).fetchall()

    conn.close()

    return render_template(
        "my_offers.html",
        offers=offers
    )

@event.route("/offers_test")
def offers_test():
    return "OFFERS ROUTE WORKING"

# ==========================
# ORGANISER DASHBOARD
# ==========================

@event.route("/organiser_dashboard")
def organiser_dashboard():

    conn = get_db_connection()

    data = conn.execute(
        """
        SELECT
            events.title,
            COUNT(bookings.id) AS total_bookings,
            SUM(
                CASE
                    WHEN seats.category='Premium'
                    THEN events.premium_price
                    ELSE events.standard_price
                END
            ) AS revenue
        FROM events
        LEFT JOIN bookings
        ON events.id = bookings.event_id
        LEFT JOIN seats
        ON bookings.seat_id = seats.id
        GROUP BY events.id
        """
    ).fetchall()

    total_events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    total_bookings = conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
    total_waitlist = conn.execute("SELECT COUNT(*) FROM waitlist").fetchone()[0]

    total_revenue = conn.execute(
        """
        SELECT SUM(
            CASE
                WHEN seats.category='Premium'
                THEN events.premium_price
                ELSE events.standard_price
            END
        )
        FROM bookings
        JOIN seats ON bookings.seat_id = seats.id
        JOIN events ON bookings.event_id = events.id
        """
    ).fetchone()[0]

    if total_revenue is None:
        total_revenue = 0

    conn.close()

    return render_template(
        "organiser_dashboard.html",
        data=data,
        total_events=total_events,
        total_bookings=total_bookings,
        total_waitlist=total_waitlist,
        total_revenue=total_revenue
    )
def organiser_dashboard():

    conn = get_db_connection()

    data = conn.execute(
        """
        SELECT
            events.title,
            COUNT(bookings.id) AS total_bookings,
            SUM(
                CASE
                    WHEN seats.category='Premium'
                    THEN events.premium_price
                    ELSE events.standard_price
                END
            ) AS revenue
        FROM events
        LEFT JOIN bookings
        ON events.id = bookings.event_id
        LEFT JOIN seats
        ON bookings.seat_id = seats.id
        GROUP BY events.id
        """
    ).fetchall()

    total_events = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    total_bookings = conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
    total_waitlist = conn.execute("SELECT COUNT(*) FROM waitlist").fetchone()[0]

    total_revenue = conn.execute(
        """
        SELECT SUM(
            CASE
                WHEN seats.category='Premium'
                THEN events.premium_price
                ELSE events.standard_price
            END
        )
        FROM bookings
        JOIN seats ON bookings.seat_id = seats.id
        JOIN events ON bookings.event_id = events.id
        """
    ).fetchone()[0]

    if total_revenue is None:
        total_revenue = 0

    conn.close()

    return render_template(
        "organiser_dashboard.html",
        data=data,
        total_events=total_events,
        total_bookings=total_bookings,
        total_waitlist=total_waitlist,
        total_revenue=total_revenue
    )
# =========================
# CLAIM OFFER   
@event.route("/claim_offer/<int:waitlist_id>", methods=["POST"])
def claim_offer(waitlist_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    offer = conn.execute(
        """
        SELECT *
        FROM waitlist
        WHERE id=?
        """,
        (waitlist_id,)
    ).fetchone()

    if not offer:
        conn.close()
        return "Offer Not Found"

    seat = conn.execute(
        """
        SELECT *
        FROM seats
        WHERE held_by=?
        AND event_id=?
        AND status='held'
        """,
        (
            session["user_id"],
            offer["event_id"]
        )
    ).fetchone()

    if not seat:
        conn.close()
        return "Seat Not Found"

    booking_reference = f"WL{seat['id']}{session['user_id']}"

    import os
    import qrcode

    os.makedirs("static/qrcodes", exist_ok=True)

    qr_path = f"qrcodes/{booking_reference}.png"

    img = qrcode.make(booking_reference)
    img.save(f"static/{qr_path}")

    conn.execute(
        """
        INSERT INTO bookings(
            booking_reference,
            user_id,
            event_id,
            seat_id,
            booking_time,
            payment_status,
            ticket_status,
            refund_status
        )
        VALUES(
            ?,?,?,?,
            datetime('now'),
            ?,?,?
        )
        """,
        (
            booking_reference,
            session["user_id"],
            offer["event_id"],
            seat["id"],
            "Paid",
            "Confirmed",
            "Not Applicable"
        )
    )

    conn.execute(
        """
        UPDATE seats
        SET
            status='booked',
            hold_until=NULL,
            held_by=NULL
        WHERE id=?
        """,
        (seat["id"],)
    )

    conn.execute(
        """
        UPDATE waitlist
        SET status='completed'
        WHERE id=?
        """,
        (waitlist_id,)
    )

    conn.commit()
    conn.close()

    flash("Seat Claimed Successfully")

    return redirect("/my_bookings")

# ==========================
# ADMIN DASHBOARD
# ==========================

@event.route("/admin_dashboard")
def admin_dashboard():

    if "user_id" not in session:
        return redirect("/login")

    if session["role"] != "admin":
        return "Access Denied"

    conn = get_db_connection()

    total_users = conn.execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    total_events = conn.execute(
        "SELECT COUNT(*) FROM events"
    ).fetchone()[0]

    total_venues = conn.execute(
        "SELECT COUNT(*) FROM venues"
    ).fetchone()[0]

    total_bookings = conn.execute(
        "SELECT COUNT(*) FROM bookings"
    ).fetchone()[0]

    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_events=total_events,
        total_venues=total_venues,
        total_bookings=total_bookings
    )
# ==========================
# ADMIN USERS
# ==========================

@event.route("/admin_users")
def admin_users():

    if "user_id" not in session:
        return redirect("/login")

    if session["role"] != "admin":
        return "Access Denied"

    conn = get_db_connection()

    users = conn.execute(
        """
        SELECT *
        FROM users
        """
    ).fetchall()

    conn.close()

    return render_template(
        "admin_users.html",
        users=users
    )
# ==========================
# DELETE USER
# ==========================

@event.route("/delete_user/<int:user_id>",
             methods=["POST"])
def delete_user(user_id):

    if "user_id" not in session:
        return redirect("/login")

    if session["role"] != "admin":
        return "Access Denied"

    conn = get_db_connection()

    conn.execute(
        """
        DELETE FROM users
        WHERE id=?
        """,
        (user_id,)
    )

    conn.commit()
    conn.close()

    return redirect("/admin_users")


print("EVENT FILE LOADED - WAITLIST VERSION")