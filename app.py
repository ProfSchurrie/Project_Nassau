from flask import Flask, jsonify, request, g, send_from_directory, render_template
import sqlite3, json, os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH  = os.path.join(BASE_DIR, "database", "database.sqlite")
POSTERS   = "posters/"
BACKDROPS = "backdrops/"
VIDEOS    = "videos/"
BRANDS_DIR = "brands/"
BANNERS_DIR = "banner/"

def pref(val: str | None, base: str) -> str | None:
    if not val:
        return val
    if val.startswith(("http://", "https://", "/")) or val.startswith(base):
        return val
    return base + val

# Serve index.html and assets from the project directory
app = Flask(__name__, static_folder=BASE_DIR, static_url_path="")

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_=None):
    db = g.pop("db", None)
    if db: db.close()


@app.get("/api/brands")
def list_brands():
    db = get_db()
    rows = db.execute("SELECT * FROM brands ORDER BY sort ASC, title ASC").fetchall()
    items = []
    for r in rows:
        it = dict(r)
        it["logo"]   = pref(it.get("logo", ""),   BRANDS_DIR)
        it["banner"] = pref(it.get("banner", ""), BANNERS_DIR)
        items.append(it)
    return jsonify(items)



# Optional: filter videos by brand (?brand=disney)
@app.get("/api/content")
def list_content():
    q = (request.args.get("q") or "").strip().lower()
    brand = (request.args.get("brand") or "").strip().lower()

    db = get_db()
    sql = "SELECT * FROM videos"
    params = []
    if brand:
        # add brand_id column once: ALTER TABLE videos ADD COLUMN brand_id TEXT;
        sql += " WHERE brand_id = ?"
        params.append(brand)
    rows = db.execute(sql, params).fetchall()

    items = []
    for r in rows:
        it = dict(r)
        # parse tags once
        tags_val = it.get("tags")
        if isinstance(tags_val, str):
            try: it["tags"] = json.loads(tags_val or "[]")
            except json.JSONDecodeError: it["tags"] = []
        elif isinstance(tags_val, (list, tuple)):
            it["tags"] = list(tags_val)
        else:
            it["tags"] = []

        it["poster"]   = pref(it.get("poster",""),   POSTERS)
        it["backdrop"] = pref(it.get("backdrop",""), BACKDROPS)
        it["src"]      = pref(it.get("src",""),      VIDEOS)
        items.append(it)

    if q:
        items = [i for i in items if q in i.get("title","").lower()
                 or q in " ".join(i.get("tags",[])).lower()
                 or q in str(i.get("year",""))]

    items.sort(key=lambda x: x.get("added",""), reverse=True)
    return jsonify(items)

# Optional: add new items via JSON POST (handy later)
@app.post("/api/content")
def add_content():
    data = request.get_json(force=True)
    data.setdefault("tags", [])
    db = get_db()
    db.execute("""
        INSERT INTO videos(id,title,year,tags,poster,backdrop,src,added,duration)
        VALUES(?,?,?,?,?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET
          title=excluded.title, year=excluded.year, tags=excluded.tags,
          poster=excluded.poster, backdrop=excluded.backdrop,
          src=excluded.src, added=excluded.added, duration=excluded.duration
    """, (
        data["id"], data["title"], data.get("year"),
        json.dumps(data.get("tags", [])),
        data.get("poster"), data.get("backdrop"), data["src"],
        data.get("added"), data.get("duration"),
    ))
    db.commit()
    return {"ok": True}, 201

# Serve index.html at /
@app.get("/")
def home():
    return render_template("index.html")  # template version of your current page

@app.get("/collections/<brand_id>")
def brand_page(brand_id):
    db = get_db()
    row = db.execute("SELECT * FROM brands WHERE id = ?", (brand_id,)).fetchone()
    if not row:
        return ("Brand not found", 404)
    brand = dict(row)
    # prefix banner/logo
    # prefix banner/logo with their own bases
    brand["logo"]   = pref(brand.get("logo", ""),   BRANDS_DIR)
    brand["banner"] = pref(brand.get("banner", ""), BANNERS_DIR)


    return render_template("collection.html", brand=brand)

if __name__ == "__main__":
    # 5173 is a nice dev port; change if you like
    app.run(host="127.0.0.1", port=5173, debug=True)
