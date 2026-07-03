class Config:

    SECRET_KEY = "ticket_booking_secret"

    DATABASE = "database/ticket_booking.db"

    HOLD_MINUTES = 10

    WAITLIST_OFFER_MINUTES = 15

    
    MAIL_SERVER = "smtp.gmail.com"
MAIL_PORT = 587
MAIL_USE_TLS = True

MAIL_USERNAME = "yourgmail@gmail.com"
MAIL_PASSWORD = "your_app_password"