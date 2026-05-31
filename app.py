from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import os
import re
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = 'kunci_rahasia_kampus_kita_123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///kampus.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

UPLOAD_FOLDER = os.path.join('static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- MODEL DATABASE ---
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), default='User')
    barangs = db.relationship('Barang', backref='pelapor', lazy=True, cascade="all, delete-orphan")

class Barang(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama_barang = db.Column(db.String(100), nullable=False)
    tipe = db.Column(db.String(20), nullable=False)
    lokasi = db.Column(db.String(100), nullable=False)
    deskripsi = db.Column(db.Text, nullable=False)
    foto = db.Column(db.String(200), nullable=True, default='no_image.png')
    kontak = db.Column(db.String(50), nullable=False, default='-')
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def home():
    return redirect(url_for('login'))

# --- REGISTRASI DENGAN VALIDASI PASSWORD 8 HURUF + ANGKA ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Validasi: Minimal 8 Karakter & Harus mengandung minimal 1 Angka
        if len(password) < 8 or not re.search(r"\d", password):
            return "<h3>Pendaftaran Gagal! Password harus minimal 8 karakter dan mengandung angka.</h3><a href='/register'>Kembali ke Form</a>"
            
        user_terpakai = User.query.filter_by(username=username).first()
        if user_terpakai:
            return "<h3>Username sudah terdaftar!</h3><a href='/register'>Kembali</a>"
            
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        user_baru = User(username=username, password=hashed_password, role='User')
        db.session.add(user_baru)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            return "<h3>Username/Password Salah!</h3><a href='/login'>Coba Lagi</a>"
    return render_template('login.html')

# --- DASHBOARD DENGAN STATISTIK UNTUK ADMIN ---
@app.route('/dashboard')
@login_required 
def dashboard():
    semua_barang = Barang.query.all()
    if current_user.role == 'Admin':
        semua_user = User.query.filter(User.role != 'Admin').all() # Mengambil mahasiswa saja
        
        # Hitung statistik untuk pajangan Admin
        total_barang = len(semua_barang)
        total_hilang = Barang.query.filter_by(tipe='Hilang').count()
        total_ditemukan = Barang.query.filter_by(tipe='Ditemukan').count()
        
        return render_template('dashboard_admin.html', 
                               semua_barang=semua_barang, 
                               semua_user=semua_user,
                               total_barang=total_barang,
                               total_hilang=total_hilang,
                               total_ditemukan=total_ditemukan)
    else:
        return render_template('dashboard_user.html', semua_barang=semua_barang)

@app.route('/tambah', methods=['GET', 'POST'])
@login_required
def tambah_barang():
    if request.method == 'POST':
        nama = request.form.get('nama_barang')
        tipe = request.form.get('tipe')
        lokasi = request.form.get('lokasi')
        deskripsi = request.form.get('deskripsi')
        kontak = request.form.get('kontak')
        
        file_foto = request.files.get('foto')
        nama_file_save = 'no_image.png'
        if file_foto and allowed_file(file_foto.filename):
            filename = secure_filename(file_foto.filename)
            nama_file_save = "foto_" + filename
            file_foto.save(os.path.join(app.config['UPLOAD_FOLDER'], nama_file_save))
        
        barang_baru = Barang(nama_barang=nama, tipe=tipe, lokasi=lokasi, deskripsi=deskripsi, foto=nama_file_save, kontak=kontak, user_id=current_user.id)
        db.session.add(barang_baru)
        db.session.commit()
        return redirect(url_for('dashboard'))
    return render_template('tambah_barang.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_barang(id):
    barang = Barang.query.get_or_404(id)
    if current_user.role != 'Admin' and barang.user_id != current_user.id:
        return "<h3>Akses Ditolak!</h3>"
        
    if request.method == 'POST':
        barang.nama_barang = request.form.get('nama_barang')
        barang.tipe = request.form.get('tipe')
        barang.lokasi = request.form.get('lokasi')
        barang.deskripsi = request.form.get('deskripsi')
        barang.kontak = request.form.get('kontak')
        
        file_foto = request.files.get('foto')
        if file_foto and allowed_file(file_foto.filename):
            filename = secure_filename(file_foto.filename)
            nama_file_save = "foto_" + filename
            file_foto.save(os.path.join(app.config['UPLOAD_FOLDER'], nama_file_save))
            barang.foto = nama_file_save
            
        db.session.commit()
        return redirect(url_for('dashboard'))
    return render_template('edit_barang.html', barang=barang)

@app.route('/hapus/<int:id>', methods=['POST'])
@login_required
def hapus_barang(id):
    barang = Barang.query.get_or_404(id)
    if current_user.role != 'Admin' and barang.user_id != current_user.id:
        return "<h3>Akses Ditolak!</h3>"
    db.session.delete(barang)
    db.session.commit()
    return redirect(url_for('dashboard'))

# 🌟 FITUR BARU ADMIN: MENGHAPUS / BLOKIR AKUN MAHASISWA NAKAL 🌟
@app.route('/admin/hapus_user/<int:user_id>', methods=['POST'])
@login_required
def admin_hapus_user(user_id):
    if current_user.role != 'Admin':
        return "<h3>Akses Khusus Admin!</h3>"
    user_target = User.query.get_or_404(user_id)
    db.session.delete(user_target)
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        admin_pass = bcrypt.generate_password_hash('admin123').decode('utf-8')
        db.session.add(User(username='admin', password=admin_pass, role='Admin'))
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)