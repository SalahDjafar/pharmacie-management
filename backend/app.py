"""PharmaGest - API Flask + SQLite (architecture 3 couches : routes / règles métier / base)."""
import os, sqlite3, datetime as dt
from contextlib import contextmanager
from functools import wraps
from flask import Flask, g, jsonify, request, session, send_from_directory
from werkzeug.security import generate_password_hash, check_password_hash

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.environ.get("PHARMA_DB", os.path.join(ROOT, "database", "pharmacie.db"))
app = Flask(__name__, static_folder=os.path.join(ROOT, "frontend"), static_url_path="")
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-a-changer")
ROLES = ("cashier", "pharmacist", "storekeeper", "customer_manager", "manager")

def now(): return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def today(): return dt.date.today().isoformat()

def connect():
    c = sqlite3.connect(DB_PATH); c.row_factory = sqlite3.Row
    c.isolation_level = None  # transactions gérées explicitement
    c.execute("PRAGMA foreign_keys=ON"); return c

def get_db():
    if "db" not in g: g.db = connect()
    return g.db

@app.teardown_appcontext
def close_db(_):
    db = g.pop("db", None)
    if db: db.close()

@contextmanager
def tx(db):
    db.execute("BEGIN IMMEDIATE")
    try: yield
    except Exception: db.execute("ROLLBACK"); raise
    else: db.execute("COMMIT")

class BizError(Exception): pass

def err(msg, code=400): return jsonify(error=msg), code
def rows(cur): return [dict(r) for r in cur.fetchall()]
def to_int(v):
    try:
        if isinstance(v, bool) or (isinstance(v, float) and v != int(v)): return None
        return int(v)
    except (TypeError, ValueError): return None

def require(*roles):
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            if "uid" not in session: return err("Connexion requise.", 401)
            r = session["role"]
            if roles and r != "manager" and r not in roles: return err("Accès refusé pour votre rôle.", 403)
            return f(*a, **k)
        return w
    return deco

def flags(m):
    out = []
    if m["expiry_date"]:
        d = dt.date.fromisoformat(m["expiry_date"])
        if d < dt.date.today(): out.append("expired")
        elif (d - dt.date.today()).days <= 90: out.append("near_expiry")
    if m["stock"] == 0: out.append("out")
    elif m["stock"] <= m["min_stock"]: out.append("low")
    return out

def med(m): d = dict(m); d["flags"] = flags(d); return d

def init_db():
    db = connect()
    db.executescript(open(os.path.join(ROOT, "database", "schema.sql"), encoding="utf-8").read())
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0: seed(db)
    db.close()

def seed(db):
    for u, p, n, r in [("caissiere", "caisse123", "Aïcha Caissière", "cashier"),
        ("pharmacien", "pharma123", "Dr Pharmacien", "pharmacist"),
        ("magasinier", "stock123", "Moussa Magasinier", "storekeeper"),
        ("clients", "clients123", "Fatima Clients", "customer_manager"),
        ("gerant", "gerant123", "Gérant Principal", "manager")]:
        db.execute("INSERT INTO users(username,password_hash,full_name,role,created_at) VALUES(?,?,?,?,?)",
                   (u, generate_password_hash(p), n, r, now()))
    D = lambda n: (dt.date.today() + dt.timedelta(days=n)).isoformat()
    meds = [("MED001","Paracétamol 500 mg","Paracétamol","500 mg","Comprimé",500,120,20,D(400)),
        ("MED002","Amoxicilline 500 mg","Amoxicilline","500 mg","Gélule",1500,60,15,D(250)),
        ("MED003","Ibuprofène 400 mg","Ibuprofène","400 mg","Comprimé",1000,8,15,D(300)),
        ("MED004","Artéméther-Luméfantrine","Artéméther/Luméfantrine","20/120 mg","Comprimé",2500,40,10,D(60)),
        ("MED005","Sirop de toux Toplexil","Oxomémazine","0,33 mg/ml","Sirop",3000,25,5,D(500)),
        ("MED006","Métronidazole 250 mg","Métronidazole","250 mg","Comprimé",800,0,10,D(200)),
        ("MED007","Oméprazole 20 mg","Oméprazole","20 mg","Gélule",1800,45,10,D(180)),
        ("MED008","SRO sachet","Sels de réhydratation","—","Poudre",300,100,30,D(700)),
        ("MED009","Diclofénac gel","Diclofénac","1 %","Pommade",2200,18,5,D(-20)),
        ("MED010","Vitamine C 500 mg","Acide ascorbique","500 mg","Comprimé",700,70,20,D(30))]
    db.executemany("INSERT INTO medicines(code,name,active_ingredient,dosage,form,price,stock,min_stock,expiry_date) VALUES(?,?,?,?,?,?,?,?,?)", meds)
    db.execute("INSERT INTO suppliers(name,phone) VALUES('Laborex Cameroun','+237 600 00 00 01'),('Ubipharm','+237 600 00 00 02')")
    db.execute("INSERT INTO customers(name,phone,address) VALUES('Hamadou Bello','+237 677 00 00 01','Maroua'),('Mariam Oumarou','+237 699 00 00 02','Maroua')")

# ---------- Authentification ----------
@app.post("/api/login")
def login():
    d = request.get_json(silent=True) or {}
    u = get_db().execute("SELECT * FROM users WHERE username=? AND active=1", (str(d.get("username", "")).strip(),)).fetchone()
    if not u or not check_password_hash(u["password_hash"], str(d.get("password", ""))):
        return err("Identifiant ou mot de passe incorrect.", 401)
    session.update(uid=u["id"], role=u["role"], name=u["full_name"])
    return jsonify(user=dict(id=u["id"], name=u["full_name"], role=u["role"]))

@app.post("/api/logout")
def logout(): session.clear(); return jsonify(ok=True)

@app.get("/api/me")
@require()
def me(): return jsonify(user=dict(id=session["uid"], name=session["name"], role=session["role"]))

# ---------- Médicaments ----------
def read_medicine(d, partial=False):
    name = str(d.get("name", "")).strip(); code = str(d.get("code", "")).strip()
    price = to_int(d.get("price")); mins = to_int(d.get("min_stock", 10))
    if not name or not code: raise BizError("Le code et le nom sont obligatoires.")
    if price is None or price < 0: raise BizError("Prix invalide.")
    if mins is None or mins < 0: raise BizError("Seuil minimal invalide.")
    exp = (d.get("expiry_date") or "").strip() or None
    if exp:
        try: dt.date.fromisoformat(exp)
        except ValueError: raise BizError("Date de péremption invalide (AAAA-MM-JJ).")
    return dict(code=code, name=name, price=price, min_stock=mins, expiry_date=exp,
                active_ingredient=d.get("active_ingredient"), dosage=d.get("dosage"), form=d.get("form"))

@app.get("/api/medicines")
@require("cashier", "pharmacist", "storekeeper")
def list_medicines():
    q = f"%{request.args.get('q', '').strip()}%"
    cur = get_db().execute("SELECT * FROM medicines WHERE active=1 AND (name LIKE ? OR code LIKE ? OR active_ingredient LIKE ?) ORDER BY name", (q, q, q))
    items = [med(m) for m in cur.fetchall()]
    st = request.args.get("status")
    if st: items = [m for m in items if st in m["flags"]]
    return jsonify(items=items)

@app.post("/api/medicines")
@require("pharmacist")
def add_medicine():
    d = request.get_json(silent=True) or {}; db = get_db()
    try:
        v = read_medicine(d); stock = to_int(d.get("stock", 0))
        if stock is None or stock < 0: raise BizError("Stock initial invalide.")
        with tx(db):
            cur = db.execute("INSERT INTO medicines(code,name,active_ingredient,dosage,form,price,stock,min_stock,expiry_date) VALUES(:code,:name,:active_ingredient,:dosage,:form,:price,0,:min_stock,:expiry_date)", v)
            if stock: db.execute("INSERT INTO stock_movements(medicine_id,type,quantity,reason,user_id,created_at) VALUES(?,?,?,?,?,?)", (cur.lastrowid, "IN", stock, "Stock initial", session["uid"], now())); db.execute("UPDATE medicines SET stock=? WHERE id=?", (stock, cur.lastrowid))
    except BizError as e: return err(str(e))
    except sqlite3.IntegrityError: return err("Ce code médicament existe déjà.")
    return jsonify(id=cur.lastrowid), 201

@app.put("/api/medicines/<int:mid>")
@require("pharmacist")
def edit_medicine(mid):
    db = get_db()
    try:
        v = read_medicine(request.get_json(silent=True) or {}); v["id"] = mid
        cur = db.execute("UPDATE medicines SET code=:code,name=:name,active_ingredient=:active_ingredient,dosage=:dosage,form=:form,price=:price,min_stock=:min_stock,expiry_date=:expiry_date WHERE id=:id", v)
    except BizError as e: return err(str(e))
    except sqlite3.IntegrityError: return err("Ce code médicament existe déjà.")
    return jsonify(ok=True) if cur.rowcount else err("Médicament introuvable.", 404)

# ---------- Stock ----------
@app.get("/api/suppliers")
@require("storekeeper", "pharmacist")
def suppliers(): return jsonify(items=rows(get_db().execute("SELECT * FROM suppliers ORDER BY name")))

@app.post("/api/suppliers")
@require("storekeeper")
def add_supplier():
    d = request.get_json(silent=True) or {}
    if not str(d.get("name", "")).strip(): return err("Nom du fournisseur obligatoire.")
    try: cur = get_db().execute("INSERT INTO suppliers(name,phone) VALUES(?,?)", (d["name"].strip(), d.get("phone")))
    except sqlite3.IntegrityError: return err("Ce fournisseur existe déjà.")
    return jsonify(id=cur.lastrowid), 201

@app.get("/api/movements")
@require("storekeeper", "pharmacist")
def movements():
    sql = """SELECT s.*, m.name AS medicine, m.code, u.full_name AS user, f.name AS supplier FROM stock_movements s
      JOIN medicines m ON m.id=s.medicine_id LEFT JOIN users u ON u.id=s.user_id LEFT JOIN suppliers f ON f.id=s.supplier_id
      ORDER BY s.id DESC LIMIT 100"""
    return jsonify(items=rows(get_db().execute(sql)))

@app.post("/api/movements")
@require("storekeeper")
def add_movement():
    d = request.get_json(silent=True) or {}; db = get_db()
    mid, q, typ = to_int(d.get("medicine_id")), to_int(d.get("quantity")), d.get("type")
    if typ not in ("IN", "OUT"): return err("Type de mouvement invalide.")
    if mid is None or q is None or q <= 0: return err("Quantité invalide (entier positif).")
    try:
        with tx(db):
            m = db.execute("SELECT * FROM medicines WHERE id=? AND active=1", (mid,)).fetchone()
            if not m: raise BizError("Médicament introuvable.")
            if typ == "OUT":
                if q > m["stock"]: raise BizError(f"Sortie refusée : stock disponible = {m['stock']}.")
                db.execute("UPDATE medicines SET stock=stock-? WHERE id=?", (q, mid))
            else:
                exp = (d.get("expiry_date") or "").strip() or None
                if exp: dt.date.fromisoformat(exp)
                db.execute("UPDATE medicines SET stock=stock+?, expiry_date=COALESCE(?,expiry_date) WHERE id=?", (q, exp, mid))
            db.execute("INSERT INTO stock_movements(medicine_id,type,quantity,reason,supplier_id,user_id,created_at) VALUES(?,?,?,?,?,?,?)",
                       (mid, typ, q, d.get("reason") or ("Livraison" if typ == "IN" else "Sortie"), to_int(d.get("supplier_id")), session["uid"], now()))
    except ValueError: return err("Date de péremption invalide (AAAA-MM-JJ).")
    except BizError as e: return err(str(e))
    return jsonify(ok=True), 201

# ---------- Clients ----------
@app.get("/api/customers")
@require("customer_manager", "cashier")
def customers():
    q = f"%{request.args.get('q', '').strip()}%"
    return jsonify(items=rows(get_db().execute("SELECT * FROM customers WHERE name LIKE ? OR phone LIKE ? ORDER BY name", (q, q))))

def read_customer(d):
    n = str(d.get("name", "")).strip()
    if not n: raise BizError("Le nom du client est obligatoire.")
    return (n, d.get("phone"), d.get("address"))

@app.post("/api/customers")
@require("customer_manager")
def add_customer():
    try: v = read_customer(request.get_json(silent=True) or {})
    except BizError as e: return err(str(e))
    return jsonify(id=get_db().execute("INSERT INTO customers(name,phone,address) VALUES(?,?,?)", v).lastrowid), 201

@app.put("/api/customers/<int:cid>")
@require("customer_manager")
def edit_customer(cid):
    try: v = read_customer(request.get_json(silent=True) or {})
    except BizError as e: return err(str(e))
    cur = get_db().execute("UPDATE customers SET name=?,phone=?,address=? WHERE id=?", v + (cid,))
    return jsonify(ok=True) if cur.rowcount else err("Client introuvable.", 404)

@app.get("/api/customers/stats")
@require("customer_manager")
def customer_stats():
    db = get_db()
    top = rows(db.execute("""SELECT c.id,c.name,COUNT(s.id) AS purchases,COALESCE(SUM(s.total),0) AS spent FROM customers c
        JOIN sales s ON s.customer_id=c.id GROUP BY c.id ORDER BY spent DESC LIMIT 5"""))
    avg = db.execute("SELECT COALESCE(AVG(total),0) FROM sales WHERE customer_id IS NOT NULL").fetchone()[0]
    return jsonify(total=db.execute("SELECT COUNT(*) FROM customers").fetchone()[0], average_basket=round(avg), top=top)

@app.get("/api/customers/<int:cid>/history")
@require("customer_manager")
def customer_history(cid):
    return jsonify(items=rows(get_db().execute("SELECT id,total,created_at FROM sales WHERE customer_id=? ORDER BY id DESC", (cid,))))

# ---------- Ventes ----------
def get_sale(db, sid):
    s = db.execute("""SELECT s.*, c.name AS customer, u.full_name AS cashier FROM sales s
        LEFT JOIN customers c ON c.id=s.customer_id JOIN users u ON u.id=s.user_id WHERE s.id=?""", (sid,)).fetchone()
    if not s: return None
    s = dict(s)
    s["items"] = rows(db.execute("SELECT i.quantity,i.unit_price,m.name,m.code FROM sale_items i JOIN medicines m ON m.id=i.medicine_id WHERE i.sale_id=?", (sid,)))
    return s

@app.post("/api/sales")
@require("cashier")
def create_sale():
    d = request.get_json(silent=True) or {}; db = get_db(); merged = {}
    for it in d.get("items") or []:
        mid, q = to_int(it.get("medicine_id")), to_int(it.get("quantity"))
        if mid is None or q is None or q <= 0: return err("Quantité invalide (entier positif).")
        merged[mid] = merged.get(mid, 0) + q
    if not merged: return err("La vente est vide.")
    try:
        with tx(db):
            lines, total = [], 0
            for mid, q in merged.items():
                m = db.execute("SELECT * FROM medicines WHERE id=? AND active=1", (mid,)).fetchone()
                if not m: raise BizError("Médicament introuvable.")
                if m["expiry_date"] and m["expiry_date"] < today(): raise BizError(f"{m['name']} est périmé : vente interdite.")
                if q > m["stock"]: raise BizError(f"Stock insuffisant pour {m['name']} : demandé {q}, disponible {m['stock']}.")
                lines.append((mid, q, m["price"])); total += q * m["price"]
            paid = to_int(d.get("paid")); paid = total if paid is None else paid
            if paid < total: raise BizError(f"Montant reçu insuffisant (total : {total}).")
            cid = to_int(d.get("customer_id"))
            if cid is not None and not db.execute("SELECT 1 FROM customers WHERE id=?", (cid,)).fetchone(): raise BizError("Client introuvable.")
            sid = db.execute("INSERT INTO sales(customer_id,user_id,total,paid,change_given,created_at) VALUES(?,?,?,?,?,?)",
                             (cid, session["uid"], total, paid, paid - total, now())).lastrowid
            for mid, q, price in lines:
                db.execute("INSERT INTO sale_items(sale_id,medicine_id,quantity,unit_price) VALUES(?,?,?,?)", (sid, mid, q, price))
                if db.execute("UPDATE medicines SET stock=stock-? WHERE id=? AND stock>=?", (q, mid, q)).rowcount != 1:
                    raise BizError("Stock modifié pendant la vente, veuillez recommencer.")
                db.execute("INSERT INTO stock_movements(medicine_id,type,quantity,reason,user_id,created_at) VALUES(?,?,?,?,?,?)", (mid, "OUT", q, f"Vente n°{sid}", session["uid"], now()))
    except BizError as e: return err(str(e))
    return jsonify(sale=get_sale(db, sid)), 201

@app.get("/api/sales")
@require("cashier", "pharmacist")
def list_sales():
    sql = """SELECT s.id,s.total,s.created_at,c.name AS customer,u.full_name AS cashier,
      (SELECT SUM(quantity) FROM sale_items WHERE sale_id=s.id) AS articles FROM sales s
      LEFT JOIN customers c ON c.id=s.customer_id JOIN users u ON u.id=s.user_id ORDER BY s.id DESC LIMIT 100"""
    return jsonify(items=rows(get_db().execute(sql)))

@app.get("/api/sales/<int:sid>")
@require("cashier", "pharmacist")
def one_sale(sid):
    s = get_sale(get_db(), sid)
    return jsonify(sale=s) if s else err("Vente introuvable.", 404)

# ---------- Tableau de bord & rapports ----------
def sales_by_day(db, days):
    start = (dt.date.today() - dt.timedelta(days=days - 1))
    got = {r["d"]: r for r in db.execute("SELECT substr(created_at,1,10) d, SUM(total) total, COUNT(*) n FROM sales WHERE substr(created_at,1,10)>=? GROUP BY d", (start.isoformat(),))}
    out = []
    for i in range(days):
        d = (start + dt.timedelta(days=i)).isoformat()
        out.append(dict(date=d, total=got[d]["total"] if d in got else 0, count=got[d]["n"] if d in got else 0))
    return out

def top_meds(db, days):
    start = (dt.date.today() - dt.timedelta(days=days - 1)).isoformat()
    return rows(db.execute("""SELECT m.name, SUM(i.quantity) AS quantity, SUM(i.quantity*i.unit_price) AS revenue FROM sale_items i
        JOIN sales s ON s.id=i.sale_id JOIN medicines m ON m.id=i.medicine_id WHERE substr(s.created_at,1,10)>=?
        GROUP BY m.id ORDER BY quantity DESC LIMIT 5""", (start,)))

@app.get("/api/dashboard")
@require("cashier", "pharmacist", "storekeeper", "customer_manager")
def dashboard():
    db = get_db(); ms = [med(m) for m in db.execute("SELECT * FROM medicines WHERE active=1")]
    cnt = lambda f: sum(1 for m in ms if f in m["flags"])
    t = db.execute("SELECT COALESCE(SUM(total),0), COUNT(*) FROM sales WHERE substr(created_at,1,10)=?", (today(),)).fetchone()
    return jsonify(sales_today=dict(total=t[0], count=t[1]), medicines_count=len(ms), low_count=cnt("low"), out_count=cnt("out"),
        expired_count=cnt("expired"), near_count=cnt("near_expiry"), last7=sales_by_day(db, 7), top=top_meds(db, 30))

@app.get("/api/reports")
@require("pharmacist")
def reports():
    db = get_db(); days = min(max(to_int(request.args.get("days", 30)) or 30, 1), 365)
    ms = [med(m) for m in db.execute("SELECT * FROM medicines WHERE active=1 ORDER BY name")]
    tot = db.execute("SELECT COALESCE(SUM(total),0), COUNT(*) FROM sales WHERE substr(created_at,1,10)>=?", ((dt.date.today() - dt.timedelta(days=days - 1)).isoformat(),)).fetchone()
    return jsonify(days=days, revenue=tot[0], sales_count=tot[1], by_day=sales_by_day(db, days), top=top_meds(db, days),
        stock_value=sum(m["stock"] * m["price"] for m in ms),
        alerts={k: [m for m in ms if f in m["flags"]] for k, f in [("low", "low"), ("out", "out"), ("expired", "expired"), ("near", "near_expiry")]})

# ---------- Utilisateurs ----------
@app.get("/api/users")
@require()
def users():
    if session["role"] != "manager": return err("Accès refusé pour votre rôle.", 403)
    return jsonify(items=rows(get_db().execute("SELECT id,username,full_name,role,active FROM users ORDER BY id")))

@app.post("/api/users")
@require()
def add_user():
    if session["role"] != "manager": return err("Accès refusé pour votre rôle.", 403)
    d = request.get_json(silent=True) or {}
    if not d.get("username") or not d.get("full_name") or d.get("role") not in ROLES: return err("Identifiant, nom et rôle valide obligatoires.")
    if len(str(d.get("password", ""))) < 6: return err("Mot de passe : 6 caractères minimum.")
    try: cur = get_db().execute("INSERT INTO users(username,password_hash,full_name,role,created_at) VALUES(?,?,?,?,?)",
        (d["username"].strip(), generate_password_hash(d["password"]), d["full_name"].strip(), d["role"], now()))
    except sqlite3.IntegrityError: return err("Cet identifiant existe déjà.")
    return jsonify(id=cur.lastrowid), 201

@app.put("/api/users/<int:uid>")
@require()
def edit_user(uid):
    if session["role"] != "manager": return err("Accès refusé pour votre rôle.", 403)
    d = request.get_json(silent=True) or {}; db = get_db()
    if d.get("role") not in ROLES: return err("Rôle invalide.")
    active = 1 if d.get("active", True) else 0
    if uid == session["uid"] and (not active or d["role"] != "manager"): return err("Vous ne pouvez pas retirer vos propres droits de gérant.")
    db.execute("UPDATE users SET role=?, active=? WHERE id=?", (d["role"], active, uid))
    if d.get("password"):
        if len(d["password"]) < 6: return err("Mot de passe : 6 caractères minimum.")
        db.execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(d["password"]), uid))
    return jsonify(ok=True)

@app.get("/")
def index(): return send_from_directory(app.static_folder, "index.html")

init_db()
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
