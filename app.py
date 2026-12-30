from flask import Flask, request, jsonify, session, send_from_directory
from flask_cors import CORS
import sqlite3, os, re, hashlib, random
from functools import wraps
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE, 'truthlens.db')
ALLOWED = {'png','jpg','jpeg','webp'}
FRONTEND_DIST = os.path.abspath(os.path.join(BASE, '..', 'frontend', 'dist'))
app = Flask(__name__, static_folder=None)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'truthlens-local-development-key-change-before-deploy')
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('FLASK_ENV') == 'production'
CORS(app, resources={r"/api/*": {"origins": ["http://localhost:5173", "http://127.0.0.1:5173"]}}, supports_credentials=True)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify(error='Please sign in to continue.'), 401
        with db() as c:
            exists = c.execute('SELECT id FROM users WHERE id=?', (session['user_id'],)).fetchone()
        if not exists:
            session.clear()
            return jsonify(error='Your session is no longer valid. Please sign in again.'), 401
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify(error='Please sign in to continue.'), 401
        if session.get('role') != 'admin':
            return jsonify(error='Administrator access is required.'), 403
        return fn(*args, **kwargs)
    return wrapper


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# Strategy Pattern: each detector implements the same analysis interface.
class DetectionStrategy(ABC):
    @abstractmethod
    def analyze(self, content):
        raise NotImplementedError

class TextDetectionStrategy(DetectionStrategy):
    def analyze(self, content):
        # Transparent placeholder heuristic; replace with XLM-RoBERTa inference.
        flags=['فوری','یقین کریں','شیئر کریں','حیران کن','مفت','ابھی','100%','breaking','share immediately','forward']
        hits=sum(1 for term in flags if term.lower() in content.lower())
        prediction='Needs verification' if hits else 'No obvious demo warning'
        score=round(min(.91,.58+hits*.075),2) if hits else .62
        return {'prediction':prediction,'confidence':score}

class ImageDetectionStrategy(DetectionStrategy):
    def analyze(self, content):
        # Placeholder score only; replace with trained CNN/forensic inference.
        digest=hashlib.sha256(content).hexdigest()
        score=round(.55+(int(digest[:4],16)%3500)/10000,2)
        return {'prediction':'Review recommended' if score>=.72 else 'No demo flag raised','confidence':score}

# Factory Pattern: choose a strategy based on submitted content type.
class DetectorFactory:
    @staticmethod
    def create(content_type):
        if content_type == 'text': return TextDetectionStrategy()
        if content_type == 'image': return ImageDetectionStrategy()
        raise ValueError('Unsupported content type')

def init_db():
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user', created_at TEXT NOT NULL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS detections (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL, input_name TEXT, preview TEXT, prediction TEXT NOT NULL, confidence REAL NOT NULL, mode TEXT NOT NULL, created_at TEXT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id))''')
        count = c.execute('SELECT COUNT(*) n FROM users').fetchone()['n']
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            c.execute('INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)', ('Demo User','user@truthlens.ai',generate_password_hash('user123'), 'user', now))
            c.execute('INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)', ('System Admin','admin@truthlens.ai',generate_password_hash(os.environ.get('DEMO_ADMIN_PASSWORD') or 'admin123'), 'admin', now))

@app.get('/api/health')
def health(): return jsonify(status='ok', app='TruthLens AI', detection_mode='demonstration')

@app.post('/api/register')
def register():
    data = request.get_json(silent=True) or {}
    name, email, password = (data.get('name') or '').strip(), (data.get('email') or '').strip().lower(), data.get('password') or ''
    if not name or not email or len(password) < 6: return jsonify(error='Enter a name, valid email and password of at least 6 characters.'), 400
    try:
        with db() as c:
            cur = c.execute('INSERT INTO users(name,email,password,role,created_at) VALUES(?,?,?,?,?)', (name,email,generate_password_hash(password),'user',datetime.now(timezone.utc).isoformat()))
            uid = cur.lastrowid
        return jsonify(user={'id':uid,'name':name,'email':email,'role':'user'}), 201
    except sqlite3.IntegrityError: return jsonify(error='An account with this email already exists.'), 409

@app.post('/api/login')
def login():
    data = request.get_json(silent=True) or {}; email=(data.get('email') or '').strip().lower(); password=data.get('password') or ''
    with db() as c: row=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    if not row or not check_password_hash(row['password'],password): return jsonify(error='Email or password is incorrect.'), 401
    session.clear()
    session['user_id'] = row['id']
    session['role'] = row['role']
    return jsonify(user={'id':row['id'],'name':row['name'],'email':row['email'],'role':row['role']})

@app.post('/api/logout')
def logout():
    session.clear()
    return jsonify(message='Signed out.')

def save_result(user_id, kind, input_name, preview, prediction, confidence):
    with db() as c:
        cur=c.execute('INSERT INTO detections(user_id,kind,input_name,preview,prediction,confidence,mode,created_at) VALUES(?,?,?,?,?,?,?,?)', (user_id,kind,input_name,preview,prediction,confidence,'DEMO',datetime.now(timezone.utc).isoformat()))
        return cur.lastrowid

@app.post('/api/analyze/text')
@login_required
def analyze_text():
    data=request.get_json(silent=True) or {}; text=(data.get('text') or '').strip(); uid=data.get('user_id')
    if not text: return jsonify(error='Please enter Urdu text before analysis.'), 400
    if len(text)<12: return jsonify(error='Please enter at least 12 characters so the demonstration can inspect the content.'), 400
    if not uid or str(uid) != str(session.get('user_id')): return jsonify(error='Please sign in again.'), 401
    # Strategy is selected through the factory; current implementation is DEMO only.
    output=DetectorFactory.create('text').analyze(text)
    prediction, confidence=output['prediction'], output['confidence']
    rid=save_result(uid,'Urdu text','Urdu text',text[:240],prediction,confidence)
    return jsonify(id=rid,kind='Urdu text',prediction=prediction,confidence=confidence,mode='DEMO',notice='Demonstration heuristic only. This is not an XLM-RoBERTa prediction and does not establish whether a claim is true.',created_at=datetime.now(timezone.utc).isoformat())

@app.post('/api/analyze/image')
@login_required
def analyze_image():
    f=request.files.get('image'); uid=request.form.get('user_id')
    if not f or not f.filename: return jsonify(error='Choose an image to continue.'), 400
    ext=f.filename.rsplit('.',1)[-1].lower() if '.' in f.filename else ''
    if ext not in ALLOWED: return jsonify(error='Unsupported format. Upload PNG, JPG, JPEG or WEBP.'), 400
    raw=f.read()
    if not raw: return jsonify(error='The selected image is empty.'), 400
    if not uid or str(uid) != str(session.get('user_id')): return jsonify(error='Please sign in again.'), 401
    output=DetectorFactory.create('image').analyze(raw)
    prediction, score=output['prediction'], output['confidence']
    rid=save_result(uid,'Image',secure_filename(f.filename),None,prediction,score)
    return jsonify(id=rid,kind='Image',filename=secure_filename(f.filename),prediction=prediction,confidence=score,mode='DEMO',notice='Demonstration placeholder only. No CNN or forensic image analysis was performed.',created_at=datetime.now(timezone.utc).isoformat())

@app.get('/api/history')
@login_required
def history():
    uid=request.args.get('user_id')
    if not uid or str(uid) != str(session.get('user_id')): return jsonify(error='You can only view your own history.'),403
    with db() as c: rows=c.execute('SELECT id,kind,input_name,preview,prediction,confidence,mode,created_at FROM detections WHERE user_id=? ORDER BY id DESC',(uid,)).fetchall()
    return jsonify(items=[dict(r) for r in rows])

@app.get('/api/admin/users')
@admin_required
def users():
    with db() as c: rows=c.execute('SELECT id,name,email,role,created_at FROM users ORDER BY id DESC').fetchall()
    return jsonify(items=[dict(r) for r in rows])

@app.delete('/api/admin/users/<int:user_id>')
@admin_required
def delete_user(user_id):
    with db() as c:
        row=c.execute('SELECT role FROM users WHERE id=?',(user_id,)).fetchone()
        if not row: return jsonify(error='User not found.'),404
        if row['role']=='admin': return jsonify(error='Admin accounts cannot be deleted from this demo.'),400
        c.execute('DELETE FROM detections WHERE user_id=?',(user_id,)); c.execute('DELETE FROM users WHERE id=?',(user_id,))
    return jsonify(message='User account deleted.')

@app.get('/')
def frontend_index():
    index_file = os.path.join(FRONTEND_DIST, 'index.html')
    if not os.path.isfile(index_file):
        return jsonify(error='Frontend build not found. Run the frontend build command first.'), 503
    return send_from_directory(FRONTEND_DIST, 'index.html')


@app.get('/<path:path>')
def frontend_assets(path):
    if path == 'api' or path.startswith('api/'):
        return jsonify(error='API route not found.'), 404
    requested = os.path.join(FRONTEND_DIST, path)
    if os.path.isfile(requested):
        return send_from_directory(FRONTEND_DIST, path)
    index_file = os.path.join(FRONTEND_DIST, 'index.html')
    if os.path.isfile(index_file):
        return send_from_directory(FRONTEND_DIST, 'index.html')
    return jsonify(error='Frontend build not found.'), 503


@app.errorhandler(413)
def too_large(_): return jsonify(error='Image is larger than the 8 MB limit.'),413

init_db()
if __name__ == '__main__': app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=os.environ.get('FLASK_DEBUG') == '1')
