import sqlite3

conn = sqlite3.connect("database/ticket_booking.db")

cursor = conn.cursor()

# USERS
cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role TEXT NOT NULL
)
""")

# VENUES
cursor.execute("""
CREATE TABLE IF NOT EXISTS venues(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    venue_name TEXT NOT NULL,
    rows_count INTEGER,
    cols_count INTEGER
)
""")

# EVENTS
cursor.execute("""
CREATE TABLE IF NOT EXISTS events(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    event_type TEXT,
    venue_id INTEGER,
    event_date TEXT,
    event_time TEXT,
    premium_price REAL,
    standard_price REAL,
    created_by INTEGER
)
""")

# SEATS
cursor.execute("""
CREATE TABLE IF NOT EXISTS seats(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER,
    seat_number TEXT,
    category TEXT,
    status TEXT DEFAULT 'available',
    hold_until TEXT,
    held_by INTEGER
)
""")

# BOOKINGS
cursor.execute("""
CREATE TABLE IF NOT EXISTS bookings(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_reference TEXT,
    user_id INTEGER,
    event_id INTEGER,
    seat_id INTEGER,
    booking_time TEXT,
    payment_status TEXT,
    ticket_status TEXT,
    refund_status TEXT,
    qr_path TEXT
)
""")

# WAITLIST
cursor.execute("""
CREATE TABLE IF NOT EXISTS waitlist(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    event_id INTEGER,
    category TEXT,
    joined_at TEXT,
    offer_expiry TEXT,
    status TEXT DEFAULT 'waiting'
)
               

""")

# ANALYTICS
cursor.execute("""
CREATE TABLE IF NOT EXISTS seat_analytics(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id INTEGER,
    seat_id INTEGER,
    booking_count INTEGER DEFAULT 0
)
""")

conn.commit()
conn.close()

print("Database Tables Created Successfully")