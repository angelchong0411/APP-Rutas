from functools import wraps

from flask import abort
from flask_login import current_user

# RBAC: each role gets a set of permissions, and each screen asks for a permission (not a role)
PERMISOS = {
    "admin": {"escanear", "ver_rutas", "editar_rutas", "ver_guias", "gestionar_usuarios"},
    "user": {"escanear", "ver_rutas", "ver_guias"},
}


def tiene_permiso(permiso):
    if not current_user.is_authenticated:
        return False
    return permiso in PERMISOS.get(current_user.rol, set())


def requiere_permiso(permiso):
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if not tiene_permiso(permiso):
                abort(403)
            return vista(*args, **kwargs)

        return envoltura

    return decorador
