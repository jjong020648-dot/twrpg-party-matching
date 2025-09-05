from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import os
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "fallback_secret_key")

def get_conn():
    DATABASE_URL = os.environ.get("DATABASE_URL")
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)

def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    username TEXT UNIQUE,
                    password TEXT
                 );''')
    c.execute('''CREATE TABLE IF NOT EXISTS party (
                    id SERIAL PRIMARY KEY,
                    title TEXT,
                    max_players INTEGER,
                    owner TEXT
                 );''')
    c.execute('''CREATE TABLE IF NOT EXISTS applications (
                    id SERIAL PRIMARY KEY,
                    party_id INTEGER REFERENCES party(id),
                    user_name TEXT,
                    status TEXT DEFAULT 'pending'
                 );''')
    conn.commit()
    conn.close()

init_db()

# ========================
# 라우트
# ========================

@app.route("/")
def home():
    if 'user' in session:
        return render_template("index.html", username=session['user'])
    else:
        return redirect(url_for("login_page"))

@app.route("/login_page")
def login_page():
    return render_template("login.html")

@app.route("/register", methods=["POST"])
def register():
    data = request.json
    username = data.get("username")
    password = data.get("password")
    conn = get_conn()
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, password))
        conn.commit()
    except Exception:
        conn.rollback()
        conn.close()
        return jsonify({"status":"fail","msg":"이미 존재하는 아이디"})
    conn.close()
    return jsonify({"status":"success"})

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username")
    password = data.get("password")
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
    user = c.fetchone()
    conn.close()
    if user:
        session['user'] = username
        return jsonify({"status":"success"})
    return jsonify({"status":"fail","msg":"아이디 또는 비밀번호 오류"})

@app.route("/logout")
def logout():
    session.pop('user', None)
    return redirect(url_for("login_page"))

# ========================
# 파티 관련
# ========================

@app.route("/create_party", methods=["POST"])
def create_party():
    if 'user' not in session:
        return jsonify({"status":"fail","msg":"로그인 필요"})
    data = request.json
    title = data.get("title")
    max_players = data.get("max_players")
    owner = session['user']
    conn = get_conn()
    c = conn.cursor()
    c.execute("INSERT INTO party (title, max_players, owner) VALUES (%s, %s, %s)", (title, max_players, owner))
    conn.commit()
    conn.close()
    return jsonify({"status":"success"})

@app.route("/list_party")
def list_party():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM party ORDER BY id DESC")
    parties = c.fetchall()
    conn.close()
    return jsonify(parties)

@app.route("/apply_party", methods=["POST"])
def apply_party():
    if 'user' not in session:
        return jsonify({"status":"fail","msg":"로그인 필요"})
    data = request.json
    party_id = data.get("party_id")
    user_name = session['user']
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM applications WHERE party_id=%s AND user_name=%s", (party_id, user_name))
    if c.fetchone():
        conn.close()
        return jsonify({"status":"fail","msg":"이미 신청함"})
    c.execute("INSERT INTO applications (party_id, user_name) VALUES (%s, %s)", (party_id, user_name))
    conn.commit()
    conn.close()
    return jsonify({"status":"success"})

@app.route("/applications/<int:party_id>")
def view_applications(party_id):
    if 'user' not in session:
        return jsonify([])
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM party WHERE id=%s", (party_id,))
    party = c.fetchone()
    if not party or party['owner'] != session['user']:
        conn.close()
        return jsonify([])
    c.execute("SELECT * FROM applications WHERE party_id=%s ORDER BY id", (party_id,))
    apps = c.fetchall()
    conn.close()
    return jsonify(apps)

@app.route("/applications/<int:app_id>/decide", methods=["POST"])
def decide_application(app_id):
    if 'user' not in session:
        return jsonify({"status":"fail"})
    data = request.json
    status = data.get("status")
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM applications WHERE id=%s", (app_id,))
    app_data = c.fetchone()
    if not app_data:
        conn.close()
        return jsonify({"status":"fail"})
    c.execute("SELECT * FROM party WHERE id=%s", (app_data['party_id'],))
    party = c.fetchone()
    if not party or party['owner'] != session['user']:
        conn.close()
        return jsonify({"status":"fail"})
    c.execute("UPDATE applications SET status=%s WHERE id=%s", (status, app_id))
    conn.commit()
    conn.close()
    return jsonify({"status":"success"})

# ========================
# 배포용 실행
# ========================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
