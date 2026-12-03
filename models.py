from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class Usuario(UserMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    nombre = db.Column(db.String(120), nullable=False)
    rol = db.Column(db.String(10), nullable=False, default="user")  # "admin" or "user"
    password_hash = db.Column(db.String(255), nullable=False)
    debe_cambiar_password = db.Column(db.Boolean, nullable=False, default=True)

    def set_password(self, password):
        # Only a salted scrypt hash is stored, never the password itself
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Ruta(db.Model):
    __tablename__ = "rutas"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    descripcion = db.Column(db.String(255))

    # One route has many locations
    locations = db.relationship("Location", back_populates="ruta", order_by="Location.nombre")


class Location(db.Model):
    __tablename__ = "locations"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), unique=True, nullable=False)
    zona = db.Column(db.String(50))
    ruta_id = db.Column(db.Integer, db.ForeignKey("rutas.id"), nullable=False)

    ruta = db.relationship("Ruta", back_populates="locations")
    guias = db.relationship("Guia", back_populates="location")


class Guia(db.Model):
    """Simulates the waybill data that would come from GLC's systems."""

    __tablename__ = "guias"

    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True, nullable=False)
    contacto_nombre = db.Column(db.String(150), nullable=False)
    contacto_telefono = db.Column(db.String(30))
    direccion = db.Column(db.String(255))
    location_id = db.Column(db.Integer, db.ForeignKey("locations.id"), nullable=False)

    location = db.relationship("Location", back_populates="guias")
