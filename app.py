import random
import string
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, session, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "secret123"

# ================= DATABASE CONNECTION =================
def get_db():
    db = sqlite3.connect("bookease.db")
    db.row_factory = sqlite3.Row
    return db

# ================= CREATE TABLES =================
def init_db():
    db = sqlite3.connect("bookease.db")
    cursor = db.cursor()

    # USERS TABLE
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        phone TEXT,
        email TEXT,
        password TEXT,
        is_admin INTEGER DEFAULT 0
    )
    """)

    # HOTEL BOOKINGS TABLE
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS hotel_bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        order_id TEXT,
        name TEXT,
        email TEXT,
        phone TEXT,
        room_type TEXT,
        check_in TEXT,
        check_out TEXT,
        payment_method TEXT
    )
    """)

    # RESTAURANT BOOKINGS TABLE
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS restaurant_bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        order_id TEXT,
        restaurant_name TEXT,
        name TEXT,
        email TEXT,
        phone TEXT,
        seater TEXT,
        time TEXT
    )
    """)

    # ✅ CONTACT MESSAGES TABLE (FIXED)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS contact_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        message TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # AUTO CREATE ADMIN
    cursor.execute("SELECT * FROM users WHERE phone=?", ('9999999999',))
    admin = cursor.fetchone()

    if not admin:
        hashed_pwd = generate_password_hash('admin123')
        cursor.execute("""
        INSERT INTO users (username, phone, email, password, is_admin)
        VALUES (?, ?, ?, ?, ?)
        """, ('Admin', '9999999999', 'admin@bookease.com', hashed_pwd, 1))

    db.commit()
    db.close()

# ================= DECORATORS =================
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user" not in session:
            session["next_page"] = request.path
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "user" not in session or session.get("is_admin") != 1:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

# ================= ORDER ID GENERATOR =================
def generate_order_id():
    return "BE-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=7))

# ================= HOME =================
@app.route("/")
def home():
    return render_template("index.html")

# ================= TRACK BOOKING =================
@app.route("/track-booking", methods=["GET", "POST"])
def track_booking():
    booking = None
    booking_type = None

    if request.method == "POST":
        order_id = request.form.get("order_id")
        db = get_db()
        cursor = db.cursor()

        cursor.execute("SELECT * FROM hotel_bookings WHERE order_id=?", (order_id,))
        booking = cursor.fetchone()

        if booking:
            booking_type = "hotel"
        else:
            cursor.execute("SELECT * FROM restaurant_bookings WHERE order_id=?", (order_id,))
            booking = cursor.fetchone()
            if booking:
                booking_type = "restaurant"

        db.close()

    return render_template("track_booking.html", booking=booking, booking_type=booking_type)

# ================= LOGIN =================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        phone = request.form.get("phone")
        password = request.form.get("password")

        db = get_db()
        cursor = db.cursor()

        cursor.execute("SELECT * FROM users WHERE phone=?", (phone,))
        user = cursor.fetchone()
        db.close()

        if user and check_password_hash(user["password"], password):
            session["user"] = user["id"]
            session["is_admin"] = user["is_admin"]

            next_page = session.pop("next_page", None)
            if next_page:
                return redirect(next_page)

            return redirect(url_for("home"))

        flash("Invalid phone number or password.", "error")

    return render_template("login.html")

# ================= SIGNUP =================
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username")
        phone = request.form.get("phone")
        email = request.form.get("email")
        password = request.form.get("password")
        
        db = get_db()
        cursor = db.cursor()

        cursor.execute("SELECT * FROM users WHERE phone=?", (phone,))
        if cursor.fetchone():
            flash("Account with this phone number already exists.", "error")
            db.close()
            return redirect(url_for("signup"))

        hashed_pwd = generate_password_hash(password)

        cursor.execute(
            "INSERT INTO users (username, phone, email, password) VALUES (?,?,?,?)",
            (username, phone, email, hashed_pwd)
        )

        db.commit()
        db.close()
        flash("Account created successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")

# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

# ================= HOTELS =================
@app.route("/hotels")
def hotels():
    return render_template("hotel.html")

# ================= BOOK HOTEL =================
@app.route("/book-hotel/<room_type>", methods=["GET", "POST"])
def book_hotel(room_type):

    if request.method == "POST":

        order_id = generate_order_id()

        name = request.form.get("name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        check_in = request.form.get("check_in")
        check_out = request.form.get("check_out")
        payment_method = request.form.get("payment_method")

        db = get_db()
        cursor = db.cursor()

        cursor.execute("""
            INSERT INTO hotel_bookings
            (user_id, order_id, name, email, phone, room_type, check_in, check_out, payment_method)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session.get("user"),
            order_id,
            name,
            email,
            phone,
            room_type,
            check_in,
            check_out,
            payment_method
        ))

        db.commit()
        db.close()

        return render_template("booking_success.html", order_id=order_id)

    return render_template("booking_hotel.html", room_type=room_type)

# ================= RESTAURANTS =================
@app.route("/restaurants")
def restaurants():
    return render_template("restaurant.html")

# ================= BOOK RESTAURANT =================


@app.route("/book-restaurant/<restaurant_name>", methods=["GET", "POST"])
def book_restaurant(restaurant_name):

    if request.method == "POST":

        order_id = generate_order_id()

        name = request.form.get("name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        seater = request.form.get("seater")
        time = request.form.get("time")

        db = get_db()
        cursor = db.cursor()

        cursor.execute("""
            INSERT INTO restaurant_bookings
            (user_id, order_id, restaurant_name, name, email, phone, seater, time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            session.get("user"),
            order_id,
            restaurant_name,
            name,
            email,
            phone,
            seater,
            time
        ))

        db.commit()
        db.close()

        return render_template("booking_success.html", order_id=order_id)

    return render_template("booking_restaurant.html", restaurant_name=restaurant_name)

# ================= ADMIN =================
@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    cursor = db.cursor()

    cursor.execute("SELECT * FROM users")
    users = cursor.fetchall()

    cursor.execute("SELECT * FROM hotel_bookings")
    hotels = cursor.fetchall()

    cursor.execute("SELECT * FROM restaurant_bookings")
    restaurants = cursor.fetchall()

    cursor.execute("SELECT * FROM contact_messages")
    contacts = cursor.fetchall()

    db.close()

    return render_template(
        "admin.html",
        users=users,
        hotels=hotels,
        restaurants=restaurants,
        contacts=contacts
    )

# ================= CONTACT =================
@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        message = request.form.get("message")

        db = get_db()
        cursor = db.cursor()

        cursor.execute("""
        INSERT INTO contact_messages (name, email, message)
        VALUES (?, ?, ?)
        """, (name, email, message))

        db.commit()
        db.close()

        return redirect(url_for("contact_success"))

    return render_template("contact.html")

@app.route("/contact-success")
def contact_success():
    return render_template("contact_success.html")

# ================= RUN APP =================
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
