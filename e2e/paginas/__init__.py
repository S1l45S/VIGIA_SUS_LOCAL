"""Page objects: um por tela, com seletores por papel e rótulo (spec, seção 4.4).

Se o Playwright não acha um campo pelo rótulo, um leitor de tela também não acha.
"""

from playwright.sync_api import Page, expect

JS_GRAFICO = "() => window.Chart && Chart.getChart(document.getElementById('grafico-serie'))"


class Login:
    def __init__(self, page: Page, url):
        self.page, self.url = page, url

    def abrir(self, proximo=None):
        caminho = "/admin/login/" + (f"?next={proximo}" if proximo else "")
        self.page.goto(self.url(caminho))
        return self

    def entrar(self, usuario, senha):
        self.page.get_by_label("Username").fill(usuario)
        self.page.get_by_label("Password").fill(senha)
        self.page.get_by_role("button", name="Log in").click()


class Dashboard:
    def __init__(self, page: Page, url):
        self.page, self.url = page, url
        self.municipio = page.get_by_label("Município")
        self.agravo = page.get_by_label("Agravo")
        self.inicio = page.get_by_label("De")
        self.fim = page.get_by_label("Até")
        self.titulo_serie = page.get_by_role("heading", level=2)
        self.canvas = page.locator("#grafico-serie")
        self.falha = page.locator("#grafico-falha")

    def abrir(self, consulta=""):
        self.page.goto(self.url(f"/dashboard/{consulta}"))
        return self

    def aplicar(self):
        self.page.get_by_role("button", name="Aplicar filtros").click()

    def esperar_grafico(self):
        self.page.wait_for_function(JS_GRAFICO)

    def dados_do_grafico(self):
        """Cores das barras e quantidade de pontos, lidas do Chart.js desenhado."""
        return self.page.evaluate("""() => {
            const g = Chart.getChart(document.getElementById('grafico-serie'));
            return {
                barras: g.data.datasets[0].data.length,
                cores: g.data.datasets[0].backgroundColor,
                media: g.data.datasets[1].data,
            };
        }""")

    def linhas_da_tabela(self):
        self.page.get_by_text("Ver dados em tabela").click()
        return self.page.locator("details.tabela-dados tbody tr")


class PainelAlertas:
    def __init__(self, page: Page, url):
        self.page, self.url = page, url
        self.cards = page.locator("article.alerta-card")

    def abrir(self, consulta=""):
        self.page.goto(self.url(f"/alertas/{consulta}"))
        return self


class DetalheAlerta:
    def __init__(self, page: Page, url):
        self.page, self.url = page, url
        self.situacao = page.get_by_label("Nova situação")
        self.observacao = page.get_by_label("Observação (opcional)")
        self.registrar = page.get_by_role("button", name="Registrar situação")
        self.selo = page.locator("span.selo").first
        self.historico = page.locator("table.historico tbody tr")
        self.mensagem = page.locator(".sucesso, .erro")

    def abrir(self, alerta):
        self.page.goto(self.url(f"/alertas/{alerta.pk}/"))
        return self

    def alterar(self, situacao, observacao=""):
        self.situacao.select_option(situacao)
        if observacao:
            self.observacao.fill(observacao)
        self.registrar.click()


class StatusCargas:
    def __init__(self, page: Page, url):
        self.page, self.url = page, url
        self.linhas = page.locator("table tbody tr")

    def abrir(self):
        self.page.goto(self.url("/cargas/"))
        return self


__all__ = ["Dashboard", "DetalheAlerta", "Login", "PainelAlertas", "StatusCargas", "expect"]
