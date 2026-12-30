import os, secrets, sqlite3
from flask import (Flask, Response, abort, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
DB = os.path.join(app.root_path, "glowup.db")
CATEGORIES = ["Face Wash", "Moisturizer", "Sunscreen", "Serum"]
COLORS = {"Face Wash": "#f7a8c4", "Moisturizer": "#c9b6f2",
          "Sunscreen": "#ffc9a3", "Serum": "#a98be0"}
SEED = [
    ("Rose Dew Face Wash", "Face Wash", 299, "Gentle rose-water gel that cleans without tightness."),
    ("Green Tea Foam Cleanser", "Face Wash", 349, "Light foam for oily and combination skin."),
    ("Cloud Cream Moisturizer", "Moisturizer", 449, "Soft ceramide cream for all-day comfort."),
    ("Aloe Water Gel", "Moisturizer", 379, "Weightless hydration with aloe vera."),
    ("Daily Veil SPF 50", "Sunscreen", 499, "Broad-spectrum sunscreen with a sheer finish."),
    ("Matte Shield SPF 30", "Sunscreen", 399, "Non-greasy daily protection."),
    ("Vitamin C Glow Serum", "Serum", 599, "Helps skin look brighter and more even."),
    ("Niacinamide Serum", "Serum", 549, "Helps balance oil and refine the look of pores."),
]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_):
    if "db" in g:
        g.pop("db").close()

def init_db():
    con = sqlite3.connect(DB)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL,
      email TEXT UNIQUE NOT NULL, password TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT, category TEXT,
      price INTEGER, description TEXT);
    CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, name TEXT, email TEXT,
      message TEXT, created TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    """)
    if not con.execute("SELECT 1 FROM products").fetchone():
        con.executemany("INSERT INTO products(name,category,price,description) VALUES(?,?,?,?)", SEED)
    con.commit()
    con.close()

def cart_items():
    items = []
    for pid, qty in session.get("cart", {}).items():
        p = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if p:
            items.append(dict(p, qty=qty, subtotal=p["price"] * qty))
    return items

@app.before_request
def csrf_protect():
    session.setdefault("csrf", secrets.token_hex(16))
    if request.method == "POST":
        sent = request.form.get("csrf") or request.headers.get("X-CSRF")
        if sent != session["csrf"]:
            abort(400, "Session expired. Reload the page and try again.")

@app.context_processor
def shared():
    return {"cart_count": sum(session.get("cart", {}).values())}

@app.route("/")
def home():
    featured = db().execute("SELECT * FROM products WHERE id IN (1,3,5,7)").fetchall()
    return render_template("index.html", products=featured)

@app.route("/products")
def products():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", "")
    sort = request.args.get("sort", "")
    sql, args = "SELECT * FROM products WHERE name LIKE ?", [f"%{q}%"]
    if cat in CATEGORIES:
        sql += " AND category=?"
        args.append(cat)
    sql += {"low": " ORDER BY price", "high": " ORDER BY price DESC"}.get(sort, "")
    return render_template("products.html", products=db().execute(sql, args).fetchall(),
                           categories=CATEGORIES, q=q, cat=cat, sort=sort)

@app.route("/image/<int:pid>.svg")
def image(pid):
    p = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone() or abort(404)
    c, kind = COLORS[p["category"]], p["category"]
    cap = '<rect x="132" y="42" width="36" height="52" rx="8" fill="#5b4b72"/>'
    if kind == "Serum":
        body = '<rect x="105" y="105" width="90" height="140" rx="24"'
    elif kind == "Moisturizer":
        body = '<rect x="70" y="140" width="160" height="105" rx="28"'
        cap = '<rect x="78" y="105" width="144" height="35" rx="10" fill="#5b4b72"/>'
    else:
        body = '<rect x="95" y="90" width="110" height="155" rx="30"'
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 280">
<rect width="300" height="280" fill="#fbf0f7"/><circle cx="150" cy="150" r="110" fill="{c}" opacity=".25"/>
<ellipse cx="150" cy="250" rx="90" ry="10" fill="#5b4b72" opacity=".12"/>{cap}{body} fill="{c}"/>
<rect x="115" y="168" width="70" height="48" rx="8" fill="#fff"/>
<text x="150" y="190" text-anchor="middle" font-family="Georgia" font-size="16" fill="#5b4b72">GlowUp</text>
<text x="150" y="207" text-anchor="middle" font-family="sans-serif" font-size="9" fill="#5b4b72">{kind}</text></svg>'''
    return Response(svg, mimetype="image/svg+xml")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        pw = request.form["password"]
        if not name or "@" not in email or len(pw) < 8:
            flash("Enter your name, a valid email and a password of 8+ characters.")
        else:
            try:
                db().execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",
                             (name, email, generate_password_hash(pw)))
                db().commit()
                flash("Account created. Please log in.")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email already has an account. Try logging in.")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE email=?",
                         (request.form["email"].strip().lower(),)).fetchone()
        if u and check_password_hash(u["password"], request.form["password"]):
            session["user"] = u["name"]
            flash(f"Welcome, {u['name']}!")
            return redirect(url_for("home"))
        flash("Wrong email or password.")
    return render_template("auth.html", mode="login")

@app.post("/logout")
def logout():
    session.clear()
    flash("Logged out.")
    return redirect(url_for("home"))

@app.post("/cart/add/<int:pid>")
def add_to_cart(pid):
    db().execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone() or abort(404)
    cart = session.get("cart", {})
    cart[str(pid)] = cart.get(str(pid), 0) + 1
    session["cart"] = cart
    return jsonify(count=sum(cart.values()))

@app.post("/cart/remove/<int:pid>")
def remove_from_cart(pid):
    cart = session.get("cart", {})
    cart.pop(str(pid), None)
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.route("/cart")
def cart():
    items = cart_items()
    return render_template("cart.html", items=items, total=sum(i["subtotal"] for i in items))

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        data = [request.form.get(k, "").strip() for k in ("name", "email", "message")]
        if all(data):
            db().execute("INSERT INTO messages(name,email,message) VALUES(?,?,?)", data)
            db().commit()
            flash("Message sent. Thank you!")
            return redirect(url_for("contact"))
        flash("Please fill in all three fields.")
    return render_template("contact.html")

init_db()

if __name__ == "__main__":
    app.run(debug=True)
