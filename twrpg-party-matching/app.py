from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import sqlite3

app = Flask(__name__)
app.secret_key = "secret_key_for_session"

# =======================
# DB 초기화
# =======================
def init_db():
    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    
    # 회원 테이블
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE,
                  password TEXT)''')
    
    # 파티 테이블
    c.execute('''CREATE TABLE IF NOT EXISTS party
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  title TEXT,
                  max_players INTEGER,
                  owner TEXT)''')  # owner = 생성한 username
    
    # 참가 신청 테이블
    c.execute('''CREATE TABLE IF NOT EXISTS applications
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  party_id INTEGER,
                  user_name TEXT,
                  status TEXT DEFAULT 'pending')''')
    
    conn.commit()
    conn.close()

init_db()

# =======================
# 화면
# =======================
@app.route("/")
def home():
    if 'user' in session:
        return render_template("index.html", username=session['user'])
    else:
        return redirect(url_for("login_page"))

@app.route("/login_page")
def login_page():
    return render_template("login.html")

# =======================
# 회원가입
# =======================
@app.route("/register", methods=["POST"])
def register():
    data = request.json
    username = data.get("username")
    password = data.get("password")
    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"status":"fail","msg":"이미 존재하는 아이디"})
    conn.close()
    return jsonify({"status":"success"})

# =======================
# 로그인
# =======================
@app.route("/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username")
    password = data.get("password")
    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
    user = c.fetchone()
    conn.close()
    if user:
        session['user'] = username
        return jsonify({"status":"success"})
    return jsonify({"status":"fail","msg":"아이디 또는 비밀번호 오류"})

# =======================
# 로그아웃
# =======================
@app.route("/logout")
def logout():
    session.pop('user', None)
    return redirect(url_for("login_page"))

# =======================
# 파티 만들기 API
# =======================
@app.route("/create_party", methods=["POST"])
def create_party():
    if 'user' not in session:
        return jsonify({"status":"fail","msg":"로그인 필요"})
    data = request.json
    title = data.get("title")
    max_players = data.get("max_players")
    owner = session['user']

    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    c.execute("INSERT INTO party (title, max_players, owner) VALUES (?, ?, ?)", (title, max_players, owner))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

# =======================
# 파티 목록 API
# =======================
@app.route("/list_party", methods=["GET"])
def list_party():
    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    c.execute("SELECT * FROM party")
    rows = c.fetchall()
    conn.close()
    parties = [{"id": r[0], "title": r[1], "max_players": r[2], "owner": r[3]} for r in rows]
    return jsonify(parties)

# =======================
# 참가 신청 API
# =======================
@app.route("/apply_party", methods=["POST"])
def apply_party():
    if 'user' not in session:
        return jsonify({"status":"fail","msg":"로그인 필요"})
    data = request.json
    party_id = data.get("party_id")
    user_name = session['user']

    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    # 이미 신청했는지 확인
    c.execute("SELECT * FROM applications WHERE party_id=? AND user_name=?", (party_id, user_name))
    exists = c.fetchone()
    if exists:
        conn.close()
        return jsonify({"status":"fail","msg":"이미 신청한 파티"})
    c.execute("INSERT INTO applications (party_id, user_name) VALUES (?, ?)", (party_id, user_name))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

# =======================
# 신청 목록 확인 (파티장용)
# =======================
@app.route("/applications/<int:party_id>", methods=["GET"])
def view_applications(party_id):
    if 'user' not in session:
        return jsonify([])
    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    c.execute("SELECT owner FROM party WHERE id=?", (party_id,))
    party = c.fetchone()
    if not party or party[0] != session['user']:
        conn.close()
        return jsonify([])
    c.execute("SELECT id, user_name, status FROM applications WHERE party_id=?", (party_id,))
    rows = c.fetchall()
    conn.close()
    apps = [{"id": r[0], "user_name": r[1], "status": r[2]} for r in rows]
    return jsonify(apps)

# =======================
# 신청 수락/거절
# =======================
@app.route("/applications/<int:app_id>/decide", methods=["POST"])
def decide_application(app_id):
    if 'user' not in session:
        return jsonify({"status":"fail","msg":"로그인 필요"})
    data = request.json
    new_status = data.get("status")
    conn = sqlite3.connect("party.db")
    c = conn.cursor()
    # 파티장 확인
    c.execute("SELECT party_id FROM applications WHERE id=?", (app_id,))
    row = c.fetchone()
    if not row:
        conn.close()
        return jsonify({"status":"fail","msg":"존재하지 않는 신청"})
    party_id = row[0]
    c.execute("SELECT owner FROM party WHERE id=?", (party_id,))
    party = c.fetchone()
    if not party or party[0] != session['user']:
        conn.close()
        return jsonify({"status":"fail","msg":"권한 없음"})
    c.execute("UPDATE applications SET status=? WHERE id=?", (new_status, app_id))
    conn.commit()
    conn.close()
    return jsonify({"status": "success"})

# =======================
# 서버 실행
# =======================
if __name__ == "__main__":
    app.run(debug=True)
