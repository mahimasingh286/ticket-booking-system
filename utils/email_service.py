from flask_mail import Message

def send_ticket_email(mail,
                      recipient,
                      booking_reference,
                      qr_path):

    msg = Message(
        subject="Ticket Booking Confirmed",
        sender="yourgmail@gmail.com",
        recipients=[recipient]
    )

    msg.body = f"""
Booking Confirmed

Reference:
{booking_reference}

Your QR ticket is attached.
"""

    with open(qr_path, "rb") as fp:

        msg.attach(
            filename="ticket.png",
            content_type="image/png",
            data=fp.read()
        )

    mail.send(msg)