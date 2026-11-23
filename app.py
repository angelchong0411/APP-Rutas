import os
import secrets

from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, current_user, login_required, login_user, logout_user

from models import Guia, Location, Ruta, Usuario, db
from rbac import requiere_permiso, tiene_permiso
from seed import init_db

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # Blocks cross-site form posts (basic CSRF protection)

db_url = os.environ.get("DATABASE_URL", "sqlite:///local.db")
# Railway gives "postgres://..."; SQLAlchemy needs the dialect + driver spelled out
if db_url.startswith(("postgres://", "postgresql://")):
    db_url = "postgresql+psycopg://" + db_url.split("://", 1)[1]
app.config["SQLALCHEMY_DATABASE_URI"] = db_url

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Inicia sesión para continuar."


@login_manager.user_loader
def cargar_usuario(user_id):
    return db.session.get(Usuario, int(user_id))


@app.context_processor
def helpers_para_templates():
    return {"tiene_permiso": tiene_permiso}


@app.before_request
def forzar_cambio_password():
    # A user with a temporary password can't use anything until they change it
    if (
        current_user.is_authenticated
        and current_user.debe_cambiar_password
        and request.endpoint not in ("cambiar_password", "logout", "static")
    ):
        return redirect(url_for("cambiar_password"))


@app.errorhandler(403)
def prohibido(_error):
    return render_template("403.html"), 403


# ---------- Auth ----------

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("escanear"))

    if request.method == "POST":
        email = request.form["email"].strip().lower()
        usuario = Usuario.query.filter_by(email=email).first()
        # Same message for wrong email or wrong password, so nobody can guess which emails exist
        if usuario is None or not usuario.check_password(request.form["password"]):
            flash("Email o contraseña incorrectos.", "error")
            return render_template("login.html", email=email)
        login_user(usuario)
        return redirect(url_for("escanear"))

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada.", "ok")
    return redirect(url_for("login"))


@app.route("/cambiar-password", methods=["GET", "POST"])
@login_required
def cambiar_password():
    if request.method == "POST":
        actual = request.form["actual"]
        nueva = request.form["nueva"]

        if not current_user.check_password(actual):
            flash("La contraseña actual no es correcta.", "error")
        elif len(nueva) < 8:
            flash("La nueva contraseña debe tener al menos 8 caracteres.", "error")
        elif nueva != request.form["confirmar"]:
            flash("Las contraseñas no coinciden.", "error")
        elif nueva == actual:
            flash("La nueva contraseña debe ser distinta a la actual.", "error")
        else:
            current_user.set_password(nueva)
            current_user.debe_cambiar_password = False
            db.session.commit()
            flash("Contraseña actualizada.", "ok")
            return redirect(url_for("escanear"))

    return render_template("cambiar_password.html")


# ---------- Scan ----------

@app.route("/")
@login_required
@requiere_permiso("escanear")
def escanear():
    codigo = request.args.get("codigo", "").strip()
    guia = None
    if codigo:
        guia = Guia.query.filter_by(codigo=codigo).first()
        if guia is None:
            flash(f"La guía {codigo} no existe.", "error")
    return render_template("escanear.html", codigo=codigo, guia=guia)


@app.route("/guias")
@login_required
@requiere_permiso("ver_guias")
def guias():
    return render_template("guias.html", guias=Guia.query.order_by(Guia.codigo).all())


# ---------- Routes ----------

@app.route("/rutas")
@login_required
@requiere_permiso("ver_rutas")
def rutas():
    return render_template("rutas.html", rutas=Ruta.query.order_by(Ruta.nombre).all())


@app.route("/rutas/nueva", methods=["GET", "POST"])
@app.route("/rutas/<int:ruta_id>/editar", methods=["GET", "POST"])
@login_required
@requiere_permiso("editar_rutas")
def ruta_form(ruta_id=None):
    ruta = db.get_or_404(Ruta, ruta_id) if ruta_id else Ruta()

    if request.method == "POST":
        nombre = request.form["nombre"].strip()
        repetida = Ruta.query.filter(Ruta.nombre == nombre, Ruta.id != ruta.id).first()
        if repetida:
            flash(f"Ya existe una ruta llamada {nombre}.", "error")
        else:
            ruta.nombre = nombre
            ruta.descripcion = request.form["descripcion"].strip()
            db.session.add(ruta)
            db.session.commit()
            flash("Ruta guardada.", "ok")
            return redirect(url_for("rutas"))

    return render_template("ruta_form.html", ruta=ruta)


@app.route("/rutas/<int:ruta_id>/eliminar", methods=["POST"])
@login_required
@requiere_permiso("editar_rutas")
def ruta_eliminar(ruta_id):
    ruta = db.get_or_404(Ruta, ruta_id)
    # Deleting a route with locations would leave them without a route
    if ruta.locations:
        flash("No se puede eliminar una ruta que tiene locations. Muévelas o elimínalas primero.", "error")
    else:
        db.session.delete(ruta)
        db.session.commit()
        flash("Ruta eliminada.", "ok")
    return redirect(url_for("rutas"))


# ---------- Locations ----------

@app.route("/locations")
@login_required
@requiere_permiso("ver_rutas")
def locations():
    q = request.args.get("q", "").strip()
    consulta = Location.query.join(Ruta)
    if q:
        consulta = consulta.filter(Location.nombre.ilike(f"%{q}%"))
    lista = consulta.order_by(Ruta.nombre, Location.nombre).all()
    return render_template("locations.html", locations=lista, q=q)


@app.route("/locations/nueva", methods=["GET", "POST"])
@app.route("/locations/<int:location_id>/editar", methods=["GET", "POST"])
@login_required
@requiere_permiso("editar_rutas")
def location_form(location_id=None):
    location = db.get_or_404(Location, location_id) if location_id else Location()

    if request.method == "POST":
        nombre = request.form["nombre"].strip()
        repetida = Location.query.filter(
            db.func.lower(Location.nombre) == nombre.lower(), Location.id != location.id
        ).first()
        if repetida:
            flash(f"Ya existe la location {repetida.nombre} (ruta {repetida.ruta.nombre}).", "error")
        else:
            location.nombre = nombre
            location.zona = request.form["zona"].strip()
            location.ruta_id = int(request.form["ruta_id"])
            db.session.add(location)
            db.session.commit()
            flash("Location guardada.", "ok")
            return redirect(url_for("locations"))

    return render_template(
        "location_form.html", location=location, rutas=Ruta.query.order_by(Ruta.nombre).all()
    )


@app.route("/locations/<int:location_id>/eliminar", methods=["POST"])
@login_required
@requiere_permiso("editar_rutas")
def location_eliminar(location_id):
    location = db.get_or_404(Location, location_id)
    if location.guias:
        flash("No se puede eliminar: hay guías asignadas a esta location.", "error")
    else:
        db.session.delete(location)
        db.session.commit()
        flash("Location eliminada.", "ok")
    return redirect(url_for("locations"))


# ---------- Users (admin) ----------

@app.route("/admin/usuarios", methods=["GET", "POST"])
@login_required
@requiere_permiso("gestionar_usuarios")
def usuarios():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if Usuario.query.filter_by(email=email).first():
            flash(f"Ya existe un usuario con el email {email}.", "error")
        elif len(password) < 8:
            flash("La contraseña temporal debe tener al menos 8 caracteres.", "error")
        else:
            usuario = Usuario(
                email=email,
                nombre=request.form["nombre"].strip(),
                rol=request.form["rol"],
                debe_cambiar_password=True,
            )
            usuario.set_password(password)
            db.session.add(usuario)
            db.session.commit()
            flash(f"Usuario {email} creado. Deberá cambiar la contraseña en su primer login.", "ok")
            return redirect(url_for("usuarios"))

    return render_template("usuarios.html", usuarios=Usuario.query.order_by(Usuario.email).all())


@app.route("/admin/usuarios/<int:usuario_id>/editar", methods=["GET", "POST"])
@login_required
@requiere_permiso("gestionar_usuarios")
def usuario_editar(usuario_id):
    usuario = db.get_or_404(Usuario, usuario_id)

    if request.method == "POST":
        nuevo_rol = request.form["rol"]
        # An admin removing their own admin role would lock themselves out
        if usuario.id == current_user.id and nuevo_rol != "admin":
            flash("No puedes quitarte el rol de admin a ti mismo.", "error")
        else:
            usuario.nombre = request.form["nombre"].strip()
            usuario.rol = nuevo_rol
            db.session.commit()
            flash("Usuario actualizado.", "ok")
            return redirect(url_for("usuarios"))

    return render_template("usuario_editar.html", usuario=usuario)


@app.route("/admin/usuarios/<int:usuario_id>/reset", methods=["POST"])
@login_required
@requiere_permiso("gestionar_usuarios")
def usuario_reset(usuario_id):
    usuario = db.get_or_404(Usuario, usuario_id)
    temporal = secrets.token_urlsafe(8)  # Random temp password, shown only once
    usuario.set_password(temporal)
    usuario.debe_cambiar_password = True
    db.session.commit()
    # Rendered directly (not flashed) so the temp password never ends up in the session cookie
    return render_template(
        "usuarios.html",
        usuarios=Usuario.query.order_by(Usuario.email).all(),
        reset_email=usuario.email,
        reset_password=temporal,
    )


@app.route("/admin/usuarios/<int:usuario_id>/eliminar", methods=["POST"])
@login_required
@requiere_permiso("gestionar_usuarios")
def usuario_eliminar(usuario_id):
    usuario = db.get_or_404(Usuario, usuario_id)
    if usuario.id == current_user.id:
        flash("No puedes eliminar tu propio usuario.", "error")
    else:
        db.session.delete(usuario)
        db.session.commit()
        flash(f"Usuario {usuario.email} eliminado.", "ok")
    return redirect(url_for("usuarios"))


with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(debug=True)
