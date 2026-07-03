
from flask import Flask, render_template, session
from config import Config

from routes.auth import auth
from routes.event import event

app = Flask(__name__)
app.config.from_object(Config)

from flask_mail import Mail

mail = Mail()
mail.init_app(app)

print(app.config["SECRET_KEY"]) 

app.register_blueprint(auth)
app.register_blueprint(event)

print(app.url_map)

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return "Please Login"

    html = f"""
    <h2>Welcome {session['name']}</h2>
    <p>Role: {session['role']}</p>

    <br><br>

    <a href='/events'>View Events</a>
    <br><br>

    <a href='/my_bookings'>My Bookings</a>
    <br><br>

    <a href='/my_offers'>My Seat Offers</a>
    <br><br>
    """

    # ONLY organiser/admin sees this
    if session.get("role") == "organiser":
        html += """
    <hr>
    <h3>Organiser Panel</h3>

    <a href='/create_venue'>
        Create Venue
    </a>

    <br><br>

    <a href='/venues'>
        View Venues
    </a>

    <br><br>

    <a href='/create_event'>
        Create Event
    </a>

    <br><br>

    <a href='/events'>
        Manage Events
    </a>

    <br><br>

    <a href='/organiser_dashboard'>
        📊 View Revenue Dashboard
    </a>

    <br><br>
    """

    if session.get("role") == "admin":
        html += """
        <h3>Admin Panel</h3>

        <a href='/admin_dashboard'>
            Admin Dashboard
        </a>

        <br><br>

        <a href='/admin_users'>
            Manage Users
        </a>

        <br><br>
        """

    html += """
    <a href='/logout'>Logout</a>
    """

    return html

@app.route("/")
def home():
    return """
    <h1>Ticket Booking System</h1>
    <a href='/register'>Register</a><br>
    <a href='/login'>Login</a>
    """
@app.route("/waitlist_test")
def waitlist_test():
    return "WAITLIST ROUTE WORKING"

@app.route("/delete_test")
def delete_test():
    return "DELETE ROUTE WORKING"
    


if __name__ == "__main__":
    app.run(debug=True)