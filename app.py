import sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'teacher_demo_key'
DB_NAME = "shop.db"

# --- HELPERS ---
def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def db_fetch_product_by_id(product_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()
    return row

def current_user():
    uid = session.get("user_id")
    if not uid: return None
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    conn.close()
    return user

# --- DECORATORS (SECURITY) ---
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in first.")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return wrapper

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user["is_admin"] != 1:
            flash("Admins only.")
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return wrapper

# --- USER ROUTES ---
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name, email, password = request.form.get("name"), request.form.get("email").lower(), request.form.get("password")
        conn = get_db_connection()
        if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            flash("Email already exists.")
            conn.close()
            return redirect(url_for("login"))
        conn.execute("INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                     (name, email, generate_password_hash(password), datetime.now().isoformat()))
        conn.commit(); conn.close()
        flash("Account created! Log in now.")
        return redirect(url_for("login"))
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email, password = request.form.get("email").lower(), request.form.get("password")
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            flash("Welcome back!")
            return redirect(url_for("index"))
        flash("Invalid credentials.")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user_id", None)
    flash("Logged out.")
    return redirect(url_for("index"))

# --- STORE ROUTES ---
@app.route('/')
def index():
    # We use our helper function current_user() to get the logged-in user's data
    return render_template('index.html', user=current_user())


# Function 2: The Single Item (Singular)
@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = db_fetch_product_by_id(product_id)
    if not product:
        abort(404)
    return render_template("product_detail.html", product=product)

@app.route("/products")
def products():
    conn = get_db_connection()
    items = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return render_template("products.html", products=items)


@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    pid = request.form.get("product_id")
    cart = session.get("cart", {})
    cart[str(pid)] = cart.get(str(pid), 0) + 1
    session["cart"] = cart
    flash("Added to cart")
    return redirect(url_for("products"))

@app.route('/cart')
def cart():
    cart_dict = session.get("cart", {})
    items, total = [], 0
    for pid, qty in cart_dict.items():
        p = db_fetch_product_by_id(int(pid))
        if p:
            subtotal = p["price"] * qty
            items.append({"product": p, "qty": qty, "subtotal": subtotal})
            total += subtotal
    return render_template("cart.html", items=items, total=total)

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    cart_dict = session.get("cart", {})
    if not cart_dict: return redirect(url_for("products"))
    
    if request.method == "POST":
        name, email, phone = request.form.get("name"), request.form.get("email"), request.form.get("phone")
        address, city = request.form.get("address"), request.form.get("city")
        
        items, total = [], 0
        for pid, qty in cart_dict.items():
            p = db_fetch_product_by_id(int(pid))
            if p:
                sub = p["price"] * qty
                total += sub
                items.append((p["id"], p["name"], p["price"], qty, sub))
        
        conn = get_db_connection()
        cur = conn.execute("INSERT INTO orders (user_id, customer_name, customer_email, customer_phone, address, city, total, created_at) VALUES (?,?,?,?,?,?,?,?)",
                           (session.get("user_id"), name, email, phone, address, city, total, datetime.now().isoformat()))
        order_id = cur.lastrowid
        conn.executemany("INSERT INTO order_items (order_id, product_id, product_name, price, qty, subtotal) VALUES (?,?,?,?,?,?)",
                         [(order_id, i[0], i[1], i[2], i[3], i[4]) for i in items])
        conn.commit(); conn.close()
        session["cart"] = {}
        return render_template("order_success.html", order_id=order_id)
    return render_template("checkout.html")


# --- OFFICIAL CART ACTIONS (Matching your HTML Forms) ---

@app.route('/cart/increase', methods=['POST'])
def cart_increase():
    pid = request.form.get("product_id")
    cart = session.get("cart", {})
    # IDs in sessions are stored as strings, so we check for 'pid'
    if pid in cart:
        cart[pid] += 1
    session["cart"] = cart
    session.modified = True
    return redirect(url_for("cart"))

@app.route('/cart/decrease', methods=['POST'])
def cart_decrease():
    pid = request.form.get("product_id")
    cart = session.get("cart", {})
    if pid in cart:
        if cart[pid] > 1:
            cart[pid] -= 1
        else:
            cart.pop(pid) # Remove if it hits zero
    session["cart"] = cart
    session.modified = True
    return redirect(url_for("cart"))

@app.route('/cart/remove-item', methods=['POST'])
def cart_remove_item():
    pid = request.form.get("product_id")
    cart = session.get("cart", {})
    if pid in cart:
        cart.pop(pid)
    session["cart"] = cart
    session.modified = True
    return redirect(url_for("cart"))

@app.route('/clear', methods=['POST'])
def cart_clear():
    session.pop("cart", None)
    flash("Cart cleared!")
    return redirect(url_for("cart"))


# --- ADMIN ROUTES ---
@app.route("/admin/products")
@admin_required
def admin_products():
    conn = get_db_connection()
    products = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return render_template("admin_products.html", products=products)

@app.route("/admin/orders")
@admin_required
def admin_orders():
    conn = get_db_connection()
    orders = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("admin_orders.html", orders=orders)

# --- ADMIN CRUD ROUTES ---

@app.route("/admin/products/new", methods=["GET", "POST"])
@admin_required
def admin_product_new():
    if request.method == "POST":
        name = request.form.get("name").strip()
        price = int(request.form.get("price") or 0)
        desc = request.form.get("desc").strip()
        image = request.form.get("image").strip()
        
        conn = get_db_connection()
        conn.execute("INSERT INTO products (name, price, desc, image) VALUES (?, ?, ?, ?)",
                     (name, price, desc, image))
        conn.commit()
        conn.close()
        flash("Product added successfully!")
        return redirect(url_for("admin_products"))
    return render_template("admin_product_form.html", mode="new", product=None)

@app.route("/admin/products/<int:pid>/edit", methods=["GET", "POST"])
@admin_required
def admin_product_edit(pid):
    conn = get_db_connection()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (pid,)).fetchone()
    
    if request.method == "POST":
        name = request.form.get("name").strip()
        price = int(request.form.get("price") or 0)
        desc = request.form.get("desc").strip()
        image = request.form.get("image").strip()
        
        conn.execute("UPDATE products SET name=?, price=?, desc=?, image=? WHERE id=?",
                     (name, price, desc, image, pid))
        conn.commit()
        conn.close()
        flash("Product updated!")
        return redirect(url_for("admin_products"))
    
    conn.close()
    return render_template("admin_product_form.html", mode="edit", product=product)

@app.route("/admin/products/<int:pid>/delete", methods=["POST"])
@admin_required
def admin_product_delete(pid):
    conn = get_db_connection()
    conn.execute("DELETE FROM products WHERE id = ?", (pid,))
    conn.commit()
    conn.close()
    flash("Product deleted.")
    return redirect(url_for("admin_products"))


# --- DATABASE INITIALIZATION FUNCTION ---
def init_db():
    conn = get_db_connection()
    
    # 1. Creates tables safely
    conn.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password_hash TEXT,
        is_admin INTEGER DEFAULT 0,
        created_at TEXT
    )''')
    
    conn.execute('''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        price REAL NOT NULL,
        desc TEXT,
        image TEXT
    )''')
    
    # 2. AUTOMATICALLY INJECT YOUR ORIGINAL PRODUCTS
    cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM products')
    if cur.fetchone()[0] == 0:
        conn.executemany(
            'INSERT INTO products (name, price, desc, image) VALUES (?, ?, ?, ?)',
            [
                ('Keyboard', 50.00, 'Mechanical gaming keyboard.', 'keyboard.png'), 
                ('Mouse', 30.00, 'High-precision optical gaming mouse.', 'mouse.png'), 
                ('Headphones', 60.00, 'Studio quality over-ear headphones.', 'headphones.png'),
                ('Headset', 75.00, 'Gaming headset with a built-in noise-canceling mic.', 'headset.png')
            ]
        )
    
    conn.commit()
    conn.close()


@app.route('/contact')
def contact():
    return render_template('contact.html')

if __name__ == '__main__':
    # Initialize the database layout smoothly
    init_db()
    
    # host='0.0.0.0' tells Render to let the internet in
    app.run(host='0.0.0.0', port=5000, debug=False)