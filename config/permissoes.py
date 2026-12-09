from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied

GRUPO_GESTOR = "perfil_gestor"
GRUPO_OPERADOR = "perfil_operador"


def usuario_pode_acessar_alertas(usuario):
    return usuario.is_authenticated and (
        usuario.is_superuser
        or usuario.groups.filter(name=GRUPO_GESTOR).exists()
    )


class GestorRequiredMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not usuario_pode_acessar_alertas(
            request.user
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
