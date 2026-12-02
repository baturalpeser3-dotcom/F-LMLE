
import os
import sqlite3
import requests
import html
from flask import (
    Flask, request, redirect, session,
    render_template_string, url_for, flash
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "filmle-gecici-gizli-anahtar")

# TMDB anahtarı Render ortam değişkeninden okunur.
TMDB_API_KEY = os.environ.get("TMDB_API_KEY", "")
TMDB_URL = "https://api.themoviedb.org/3"
IMAGE_URL = "https://image.tmdb.org/t/p/w500"

DB_NAME = "filmle.db"

KATEGORILER = {
    "Ailece": 10751,
    "Komedi": 35,
    "Animasyon": 16,
    "Macera": 12,
    "Fantastik": 14,
    "Bilim Kurgu": 878
}

def veritabani():
    con = sqlite3.connect(DB_NAME)
    con.row_factory = sqlite3.Row
    return con

def tablolar():
    con = veritabani()
    con.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS videos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            film_id INTEGER NOT NULL,
            video_path TEXT NOT NULL
        )
    """)
    con.commit()
    con.close()

tablolar()

def tmdb_get(endpoint, params=None):
    if not TMDB_API_KEY:
        return {"error": "TMDB_API_KEY ayarlanmamış."}

    p = params or {}
    p["api_key"] = TMDB_API_KEY
    p["language"] = "tr-TR"

    try:
        response = requests.get(
            TMDB_URL + endpoint,
            params=p,
            timeout=20
        )
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        return {"error": "Film bilgileri alınamadı. İnternet bağlantısını kontrol edin."}

CSS = """
* { box-sizing: border-box; }
body {
    margin: 0;
    background: #101010;
    color: white;
    font-family: Arial, sans-serif;
}
header {
    background: #181818;
    padding: 18px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
}
.logo {
    color: #ff3030;
    font-size: 29px;
    font-weight: bold;
    text-decoration: none;
}
nav a {
    color: white;
    text-decoration: none;
    margin: 7px;
}
nav a:hover { color: #ff3030; }
.container { padding: 22px; max-width: 1200px; margin: auto; }
h1, h2 { color: white; }
.hero {
    padding: 35px 20px;
    background: linear-gradient(120deg, #330000, #191919);
    border-radius: 12px;
    text-align: center;
}
input, select {
    padding: 13px;
    border: 0;
    border-radius: 7px;
    margin: 5px;
    max-width: 100%;
}
button, .btn {
    background: #e50914;
    color: white;
    padding: 12px 18px;
    border: 0;
    border-radius: 7px;
    cursor: pointer;
    text-decoration: none;
    display: inline-block;
    margin: 5px;
}
button:hover, .btn:hover { background: #b20710; }
.filmler {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(155px, 1fr));
    gap: 18px;
    margin-top: 22px;
}
.film {
    background: #202020;
    border-radius: 9px;
    overflow: hidden;
    text-decoration: none;
    color: white;
}
.film img {
    width: 100%;
    display: block;
    aspect-ratio: 2 / 3;
    object-fit: cover;
}
.film h3 { padding: 0 10px; font-size: 15px; }
.film p { padding: 0 10px; color: #bbb; font-size: 13px; }
.kategoriler {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin: 20px 0;
}
.kategoriler a {
    background: #292929;
    color: white;
    padding: 10px;
    border-radius: 7px;
    text-decoration: none;
}
.detay {
    display: flex;
    gap: 25px;
    flex-wrap: wrap;
}
.detay img { width: 240px; max-width: 100%; border-radius: 10px; }
.aciklama { max-width: 650px; line-height: 1.6; }
.form {
    max-width: 420px;
    margin: 30px auto;
    background: #202020;
    padding: 25px;
    border-radius: 10px;
}
.form input { width: 100%; margin: 8px 0; }
.mesaj { color: #ff7777; }
footer {
    text-align: center;
    color: #888;
    padding: 30px;
}
@media(max-width:600px) {
    header { display: block; }
    nav { margin-top: 15px; }
}
"""

SAYFA = """
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ baslik }} - FİLMLE</title>
<style>""" + CSS + """</style>
</head>
<body>
<header>
<a class="logo" href="/">FİLMLE</a>
<nav>
<a href="/">Ana Sayfa</a>
<a href="/kategori/Ailece">Ailece</a>
<a href="/kategori/Komedi">Komedi</a>
<a href="/kategori/Animasyon">Animasyon</a>
<a href="/kategori/Macera">Macera</a>
<a href="/kategori/Fantastik">Fantastik</a>
{% if session.get('user') %}
<a href="/hesabim">Hesabım</a>
<a href="/cikis">Çıkış</a>
{% else %}
<a href="/giris">Giriş</a>
<a href="/kayit">Kayıt Ol</a>
{% endif %}
</nav>
</header>
<main class="container">
{% with messages = get_flashed_messages() %}
{% for message in messages %}
<p class="mesaj">{{ message }}</p>
{% endfor %}
{% endwith %}
{{ icerik|safe }}
</main>
<footer>FİLMLE © 2026 - Ailece Film Keyfi</footer>
</body>
</html>
"""

def sayfa(baslik, icerik):
    return render_template_string(
        SAYFA,
        baslik=baslik,
        icerik=icerik
    )

def film_kartlari(filmler):
    sonuc = '<div class="filmler">'
    for film in filmler:
        film_id = film.get("id")
        ad = html.escape(film.get("title") or film.get("name") or "İsimsiz")
        tarih = html.escape(film.get("release_date") or "Tarih bilinmiyor")
        puan = film.get("vote_average", 0)
        poster = film.get("poster_path")

        if poster:
            resim = IMAGE_URL + poster
        else:
            resim = "https://placehold.co/300x450?text=F%C4%B0LMLE"

        sonuc += f"""
        <a class="film" href="/film/{film_id}">
            <img src="{resim}" alt="{ad}">
            <h3>{ad}</h3>
            <p>{tarih} | ⭐ {puan}</p>
        </a>
        """
    sonuc += "</div>"
    return sonuc

@app.route("/")
def ana_sayfa():
    populer = tmdb_get("/movie/popular", {"page": 1})

    icerik = """
    <section class="hero">
        <h1>FİLMLE'YE HOŞ GELDİN!</h1>
        <p>Ailece izleyebileceğiniz filmleri keşfet.</p>
        <form action="/ara" method="get">
            <input type="search" name="q"
            placeholder="Film adı yaz..." required>
            <button type="submit">Film Bul</button>
        </form>
    </section>

    <h2>Kategoriler</h2>
    <div class="kategoriler">
    """
    for kategori in KATEGORILER:
        icerik += f'<a href="/kategori/{kategori}">{kategori}</a>'

    icerik += "</div><h2>Popüler Filmler</h2>"

    if "results" in populer:
        icerik += film_kartlari(populer["results"])
    else:
        icerik += "<p>Filmler şu anda yüklenemedi.</p>"

    return sayfa("Ana Sayfa", icerik)

@app.route("/ara")
def ara():
    q = request.args.get("q", "").strip()

    if not q:
        return redirect("/")

    sonuc = tmdb_get("/search/movie", {
        "query": q,
        "include_adult": "false",
        "page": 1
    })

    icerik = f"<h1>Arama Sonuçları: {html.escape(q)}</h1>"

    if "results" in sonuc and sonuc["results"]:
        icerik += film_kartlari(sonuc["results"])
    elif "error" in sonuc:
        icerik += f"<p>{html.escape(sonuc['error'])}</p>"
    else:
        icerik += "<p>Bu isimle film bulunamadı.</p>"

    return sayfa("Arama", icerik)

@app.route("/kategori/<kategori>")
def kategori(kategori):
    if kategori not in KATEGORILER:
        return redirect("/")

    sonuc = tmdb_get("/discover/movie", {
        "with_genres": KATEGORILER[kategori],
        "include_adult": "false",
        "sort_by": "popularity.desc",
        "page": 1
    })

    icerik = f"<h1>{html.escape(kategori)} Filmleri</h1>"

    if "results" in sonuc:
        icerik += film_kartlari(sonuc["results"])
    else:
        icerik += "<p>Filmler yüklenemedi.</p>"

    return sayfa(kategori, icerik)

@app.route("/film/<int:film_id>")
def film_detay(film_id):
    film = tmdb_get(f"/movie/{film_id}")

    if "error" in film:
        return sayfa("Hata", "<h2>Film bilgisi alınamadı.</h2>")

    ad = html.escape(film.get("title", "Film"))
    aciklama = html.escape(
        film.get("overview") or "Bu film için açıklama bulunmuyor."
    )
    tarih = html.escape(film.get("release_date") or "Bilinmiyor")
    puan = film.get("vote_average", 0)
    poster = film.get("poster_path")

    resim = IMAGE_URL + poster if poster else ""

    video = video_bul(film_id)

    icerik = f"""
    <div class="detay">
        <div>
            {"<img src='" + resim + "' alt='" + ad + "'>" if resim else ""}
        </div>
        <div class="aciklama">
            <h1>{ad}</h1>
            <p>Çıkış tarihi: {tarih}</p>
            <p>TMDB puanı: ⭐ {puan}</p>
            <h3>Film hakkında</h3>
            <p>{aciklama}</p>
    """

    if video:
        icerik += f'<a class="btn" href="/oynat/{film_id}">Filmi İzle</a>'
    else:
        icerik += """
        <p>Bu film için henüz yetkili bir video kaynağı eklenmemiş.
        Film bilgileri ve afişi TMDB'den alınmaktadır.</p>
        """

    icerik += "</div></div>"
    return sayfa(ad, icerik)

def video_bul(film_id):
    con = veritabani()
    video = con.execute(
        "SELECT video_path FROM videos WHERE film_id=?",
        (film_id,)
    ).fetchone()
    con.close()
    return video["video_path"] if video else None

@app.route("/oynat/<int:film_id>")
def oynat(film_id):
    video = video_bul(film_id)

    if not video:
        return sayfa("Video", "<h2>Bu film için video bulunamadı.</h2>")

    # Video dosyaları bu örnekte statik klasöründen sunulur.
    guvenli_yol = html.escape(video, quote=True)

    icerik = f"""
    <h1>Film Oynatıcı</h1>
    <video controls style="width:100%;max-width:900px">
        <source src="/static/videos/{guvenli_yol}">
        Tarayıcınız video oynatmayı desteklemiyor.
    </video>
    """
    return sayfa("Film Oynatıcı", icerik)

@app.route("/kayit", methods=["GET", "POST"])
def kayit():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3 or len(password) < 6:
            flash("Kullanıcı adı en az 3, şifre en az 6 karakter olmalı.")
            return redirect("/kayit")

        con = veritabani()
        try:
            con.execute(
                "INSERT INTO users (username,password) VALUES (?,?)",
                (username, generate_password_hash(password))
            )
            con.commit()
            flash("Kayıt başarılı. Giriş yapabilirsin.")
            return redirect("/giris")
        except sqlite3.IntegrityError:
            flash("Bu kullanıcı adı zaten kullanılıyor.")
        finally:
            con.close()

    icerik = """
    <div class="form">
    <h1>Kayıt Ol</h1>
    <form method="post">
        <input name="username" placeholder="Kullanıcı adı" required>
        <input name="password" type="password" placeholder="Şifre" required>
        <button type="submit">Kayıt Ol</button>
    </form>
    </div>
    """
    return sayfa("Kayıt", icerik)

@app.route("/giris", methods=["GET", "POST"])
def giris():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        con = veritabani()
        user = con.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()
        con.close()

        if user and check_password_hash(user["password"], password):
            session["user"] = username
            flash("Giriş başarılı.")
            return redirect("/hesabim")

        flash("Kullanıcı adı veya şifre yanlış.")

    icerik = """
    <div class="form">
    <h1>Giriş Yap</h1>
    <form method="post">
        <input name="username" placeholder="Kullanıcı adı" required>
        <input name="password" type="password" placeholder="Şifre" required>
        <button type="submit">Giriş Yap</button>
    </form>
    </div>
    """
    return sayfa("Giriş", icerik)

@app.route("/cikis")
def cikis():
    session.clear()
    return redirect("/")

@app.route("/hesabim")
def hesabim():
    if not session.get("user"):
        return redirect("/giris")

    icerik = f"""
    <h1>Hoş geldin, {html.escape(session['user'])}!</h1>
    <p>FİLMLE hesabına giriş yaptın.</p>
    <a class="btn" href="/cikis">Çıkış Yap</a>
    """
    return sayfa("Hesabım", icerik)

@app.route("/pro")
def pro():
    icerik = """
    <h1>FİLMLE PRO</h1>
    <p>PRO üyelik sayfası.</p>
    <p>Üyelik ve ödeme sistemi henüz etkin değildir.</p>
    """
    return sayfa("PRO", icerik)

@app.errorhandler(404)
def bulunamadi(error):
    return sayfa("Bulunamadı", "<h1>Aradığın sayfa bulunamadı.</h1>"), 404

@app.errorhandler(413)
def dosya_buyuk(error):
    return sayfa("Hata", "<h1>Dosya çok büyük.</h1>"), 413

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
