import json
import os

from models import Guia, Location, Ruta, Usuario, db

SEED_FILE = os.path.join(os.path.dirname(__file__), "data", "seed.json")


def init_db():
    db.create_all()

    # First run only: create the admin from env vars
    if Usuario.query.count() == 0:
        admin = Usuario(
            email=os.environ.get("ADMIN_EMAIL", "admin@dhl.local").lower(),
            nombre="Administrador",
            rol="admin",
            debe_cambiar_password=True,
        )
        admin.set_password(os.environ.get("ADMIN_PASSWORD", "Admin12345"))
        db.session.add(admin)
        db.session.commit()

    # First run only: load routes, locations and waybills from the Excel export
    if Ruta.query.count() == 0:
        with open(SEED_FILE, encoding="utf-8") as f:
            data = json.load(f)

        locations_por_nombre = {}
        for r in data["rutas"]:
            ruta = Ruta(nombre=r["nombre"], descripcion=r["descripcion"])
            db.session.add(ruta)
            for nombre in r["locations"]:
                loc = Location(nombre=nombre, zona=r["zona"], ruta=ruta)
                db.session.add(loc)
                locations_por_nombre[nombre] = loc

        for g in data["guias"]:
            db.session.add(Guia(
                codigo=g["codigo"],
                contacto_nombre=g["contacto_nombre"],
                contacto_telefono=g["contacto_telefono"],
                direccion=g["direccion"],
                location=locations_por_nombre[g["location"]],
            ))

        db.session.commit()
