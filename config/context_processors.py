from .permissoes import usuario_pode_acessar_alertas


def acessos(request):
    return {
        "pode_acessar_alertas": usuario_pode_acessar_alertas(request.user),
    }
