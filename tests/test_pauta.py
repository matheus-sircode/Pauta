"""Testes automatizados. Rodam só com a biblioteca padrão: python -m unittest -v"""
import os
import tempfile
import unittest
from datetime import timedelta

from app import create_app
from app.db import get_db
from app.utils import hoje

SENHA = "senha-segura-123"


class BaseTeste(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "chave-de-teste",
            "DATABASE": os.path.join(self.pasta.name, "teste.sqlite"),
        })
        self.cliente = self.app.test_client()

    def tearDown(self):
        self.pasta.cleanup()

    # ---- ajudantes ----
    def post(self, url, dados=None, cliente=None, **extra):
        """POST já com o token CSRF válido da sessão do cliente."""
        cliente = cliente or self.cliente
        with cliente.session_transaction() as sessao:
            token = sessao.setdefault("csrf_token", "token-de-teste")
        corpo = dict(dados or {})
        corpo["csrf_token"] = token
        return cliente.post(url, data=corpo, **extra)

    def cadastrar(self, nome="ana", senha=SENHA, cliente=None):
        return self.post("/cadastro", {"nome_usuario": nome, "senha": senha, "confirmacao": senha}, cliente)

    def entrar(self, nome="ana", senha=SENHA, cliente=None, **extra):
        return self.post("/entrar", {"nome_usuario": nome, "senha": senha}, cliente, **extra)

    def usuario_logado(self, nome="ana"):
        """Cria a conta e devolve um cliente já autenticado."""
        cliente = self.app.test_client()
        self.cadastrar(nome, cliente=cliente)
        self.entrar(nome, cliente=cliente)
        return cliente

    def nova_tarefa(self, cliente, titulo="Estudar Flask", **campos):
        dados = {"titulo": titulo, "prioridade": "media", **campos}
        return self.post("/tarefas", dados, cliente, follow_redirects=True)

    def consulta(self, sql, parametros=()):
        with self.app.app_context():
            return get_db().execute(sql, parametros).fetchall()

    def pagina(self, cliente, url="/"):
        return cliente.get(url).get_data(as_text=True)


class TestAutenticacao(BaseTeste):
    def test_rotas_exigem_login(self):
        resposta = self.cliente.get("/")
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/entrar", resposta.headers["Location"])
        self.assertEqual(self.cliente.get("/tarefas/1/editar").status_code, 302)

    def test_cadastro_login_e_logout(self):
        resposta = self.cadastrar()
        self.assertEqual(resposta.status_code, 302)
        resposta = self.entrar()
        self.assertEqual(resposta.headers["Location"], "/")
        self.assertEqual(self.cliente.get("/").status_code, 200)
        self.post("/sair")
        self.assertEqual(self.cliente.get("/").status_code, 302)

    def test_senha_nao_e_guardada_em_texto(self):
        self.cadastrar()
        senha_hash = self.consulta("SELECT senha_hash FROM usuarios")[0]["senha_hash"]
        self.assertNotIn(SENHA, senha_hash)
        self.assertTrue(senha_hash.startswith(("scrypt:", "pbkdf2:")))

    def test_cadastro_valida_os_dados(self):
        casos = {
            "usuário curto": ("ab", SENHA, SENHA),
            "caracteres inválidos": ("ana silva!", SENHA, SENHA),
            "senha curta": ("ana", "curta", "curta"),
            "senhas diferentes": ("ana", SENHA, SENHA + "x"),
        }
        for descricao, (nome, senha, confirmacao) in casos.items():
            with self.subTest(descricao):
                resposta = self.post("/cadastro", {"nome_usuario": nome, "senha": senha, "confirmacao": confirmacao})
                self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.consulta("SELECT COUNT(*) AS n FROM usuarios")[0]["n"], 0)

    def test_nome_de_usuario_repetido_ignora_maiusculas(self):
        self.cadastrar("ana")
        resposta = self.cadastrar("ANA", cliente=self.app.test_client())
        self.assertIn("já está em uso", resposta.get_data(as_text=True))
        self.assertEqual(self.consulta("SELECT COUNT(*) AS n FROM usuarios")[0]["n"], 1)

    def test_login_com_senha_errada(self):
        self.cadastrar()
        resposta = self.entrar(senha="senha-errada-123")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("incorretos", resposta.get_data(as_text=True))

    def test_login_com_usuario_inexistente(self):
        resposta = self.entrar(nome="fantasma")
        self.assertIn("incorretos", resposta.get_data(as_text=True))

    def test_redirecionamento_pos_login_so_para_caminhos_internos(self):
        self.cadastrar()
        for externo in ("//evil.com", "https://evil.com", "/\\evil.com"):
            with self.subTest(externo):
                cliente = self.app.test_client()
                resposta = self.entrar(cliente=cliente, query_string={"proximo": externo})
                self.assertEqual(resposta.headers["Location"], "/")

    def test_post_sem_token_csrf_e_rejeitado(self):
        resposta = self.cliente.post("/cadastro", data={"nome_usuario": "ana", "senha": SENHA, "confirmacao": SENHA})
        self.assertEqual(resposta.status_code, 400)
        resposta = self.cliente.post("/entrar", data={"csrf_token": "errado"})
        self.assertEqual(resposta.status_code, 400)

    def test_cabecalhos_de_seguranca(self):
        resposta = self.cliente.get("/entrar")
        self.assertIn("default-src 'self'", resposta.headers["Content-Security-Policy"])
        self.assertEqual(resposta.headers["X-Frame-Options"], "DENY")
        self.assertEqual(resposta.headers["X-Content-Type-Options"], "nosniff")


class TestTarefas(BaseTeste):
    def setUp(self):
        super().setUp()
        self.ana = self.usuario_logado("ana")

    def test_criar_e_listar(self):
        resposta = self.nova_tarefa(self.ana, "Estudar Flask", prazo="2030-01-15", descricao="Capítulo 3")
        html = resposta.get_data(as_text=True)
        self.assertIn("Tarefa adicionada.", html)
        self.assertIn("Estudar Flask", html)
        self.assertIn("Capítulo 3", html)
        self.assertIn("1 aberta", html)

    def test_validacao_ao_criar(self):
        casos = {
            "título vazio": {"titulo": "   "},
            "título longo": {"titulo": "x" * 121},
            "prioridade inválida": {"titulo": "ok", "prioridade": "urgentissima"},
            "prazo inválido": {"titulo": "ok", "prazo": "31/02/2030"},
            "descrição longa": {"titulo": "ok", "descricao": "x" * 501},
        }
        for descricao, dados in casos.items():
            with self.subTest(descricao):
                self.post("/tarefas", {"prioridade": "media", **dados}, self.ana)
        self.assertEqual(self.consulta("SELECT COUNT(*) AS n FROM tarefas")[0]["n"], 0)

    def test_html_do_usuario_e_escapado(self):
        self.nova_tarefa(self.ana, "<script>alert(1)</script>")
        html = self.pagina(self.ana)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)

    def test_concluir_e_reabrir(self):
        self.nova_tarefa(self.ana)
        tarefa_id = self.consulta("SELECT id FROM tarefas")[0]["id"]

        self.post(f"/tarefas/{tarefa_id}/alternar", cliente=self.ana)
        linha = self.consulta("SELECT concluida, concluida_em FROM tarefas")[0]
        self.assertEqual(linha["concluida"], 1)
        self.assertIsNotNone(linha["concluida_em"])
        self.assertNotIn("Estudar Flask", self.pagina(self.ana))  # some de "Abertas"
        self.assertIn("Estudar Flask", self.pagina(self.ana, "/?status=concluidas"))

        self.post(f"/tarefas/{tarefa_id}/alternar", cliente=self.ana)
        linha = self.consulta("SELECT concluida, concluida_em FROM tarefas")[0]
        self.assertEqual(linha["concluida"], 0)
        self.assertIsNone(linha["concluida_em"])

    def test_editar(self):
        self.nova_tarefa(self.ana)
        tarefa_id = self.consulta("SELECT id FROM tarefas")[0]["id"]
        self.assertIn("Estudar Flask", self.pagina(self.ana, f"/tarefas/{tarefa_id}/editar"))

        self.post(f"/tarefas/{tarefa_id}/editar",
                  {"titulo": "Estudar SQL", "descricao": "JOINs", "prioridade": "alta", "prazo": "2030-02-01"}, self.ana)
        linha = self.consulta("SELECT * FROM tarefas")[0]
        self.assertEqual((linha["titulo"], linha["prioridade"], linha["prazo"]), ("Estudar SQL", "alta", "2030-02-01"))

    def test_editar_com_erro_mantem_o_que_foi_digitado(self):
        self.nova_tarefa(self.ana)
        tarefa_id = self.consulta("SELECT id FROM tarefas")[0]["id"]
        resposta = self.post(f"/tarefas/{tarefa_id}/editar", {"titulo": "", "descricao": "texto novo", "prioridade": "media"}, self.ana)
        html = resposta.get_data(as_text=True)
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Dê um título", html)
        self.assertIn("texto novo", html)
        self.assertEqual(self.consulta("SELECT titulo FROM tarefas")[0]["titulo"], "Estudar Flask")

    def test_excluir(self):
        self.nova_tarefa(self.ana)
        tarefa_id = self.consulta("SELECT id FROM tarefas")[0]["id"]
        self.post(f"/tarefas/{tarefa_id}/excluir", cliente=self.ana)
        self.assertEqual(self.consulta("SELECT COUNT(*) AS n FROM tarefas")[0]["n"], 0)

    def test_um_usuario_nao_acessa_tarefas_de_outro(self):
        self.nova_tarefa(self.ana, "Segredo da Ana")
        tarefa_id = self.consulta("SELECT id FROM tarefas")[0]["id"]
        beto = self.usuario_logado("beto")

        self.assertNotIn("Segredo da Ana", self.pagina(beto))
        self.assertEqual(beto.get(f"/tarefas/{tarefa_id}/editar").status_code, 404)
        self.assertEqual(self.post(f"/tarefas/{tarefa_id}/editar", {"titulo": "invadida", "prioridade": "media"}, beto).status_code, 404)
        self.assertEqual(self.post(f"/tarefas/{tarefa_id}/alternar", cliente=beto).status_code, 404)
        self.assertEqual(self.post(f"/tarefas/{tarefa_id}/excluir", cliente=beto).status_code, 404)

        linha = self.consulta("SELECT titulo, concluida FROM tarefas")[0]
        self.assertEqual((linha["titulo"], linha["concluida"]), ("Segredo da Ana", 0))

    def test_filtros_de_prioridade_e_busca(self):
        self.nova_tarefa(self.ana, "Prova de banco de dados", prioridade="alta")
        self.nova_tarefa(self.ana, "Lavar a louça", prioridade="baixa")
        self.nova_tarefa(self.ana, "Ler artigo", prioridade="baixa", descricao="sobre banco de dados")

        html = self.pagina(self.ana, "/?prioridade=alta")
        self.assertIn("Prova de banco de dados", html)
        self.assertNotIn("Lavar a louça", html)

        html = self.pagina(self.ana, "/?q=banco")
        self.assertIn("Prova de banco de dados", html)
        self.assertIn("Ler artigo", html)  # achou pela descrição
        self.assertNotIn("Lavar a louça", html)

        self.assertIn("Nenhuma tarefa encontrada", self.pagina(self.ana, "/?q=inexistente"))

    def test_busca_trata_curingas_do_sql_como_texto(self):
        self.nova_tarefa(self.ana, "Tarefa comum")
        self.assertIn("Nenhuma tarefa encontrada", self.pagina(self.ana, "/?q=%25"))
        self.assertIn("Nenhuma tarefa encontrada", self.pagina(self.ana, "/?q=_"))

    def test_parametros_invalidos_voltam_ao_padrao(self):
        self.nova_tarefa(self.ana)
        resposta = self.ana.get("/?status=xxx&prioridade=yyy&ordem=1;DROP TABLE tarefas")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(self.consulta("SELECT COUNT(*) AS n FROM tarefas")[0]["n"], 1)

    def test_ordenacao_por_prioridade(self):
        self.nova_tarefa(self.ana, "baixa-um", prioridade="baixa")
        self.nova_tarefa(self.ana, "alta-um", prioridade="alta")
        self.nova_tarefa(self.ana, "media-um", prioridade="media")
        html = self.pagina(self.ana, "/?ordem=prioridade")
        self.assertLess(html.index("alta-um"), html.index("media-um"))
        self.assertLess(html.index("media-um"), html.index("baixa-um"))

    def test_agrupamento_por_prazo(self):
        with self.app.app_context():
            hoje_data = hoje()
        ontem = (hoje_data - timedelta(days=1)).isoformat()
        amanha = (hoje_data + timedelta(days=1)).isoformat()
        self.nova_tarefa(self.ana, "tarefa-atrasada", prazo=ontem)
        self.nova_tarefa(self.ana, "tarefa-de-hoje", prazo=hoje_data.isoformat())
        self.nova_tarefa(self.ana, "tarefa-futura", prazo=amanha)
        self.nova_tarefa(self.ana, "tarefa-sem-prazo")

        html = self.pagina(self.ana)
        posicoes = [html.index(texto) for texto in
                    ("tarefa-atrasada", "tarefa-de-hoje", "tarefa-futura", "tarefa-sem-prazo")]
        self.assertEqual(posicoes, sorted(posicoes))
        self.assertIn("1 atrasada", html)
        self.assertIn("prazo--atrasado", html)

    def test_tarefa_concluida_nao_conta_como_atrasada(self):
        with self.app.app_context():
            ontem = (hoje() - timedelta(days=1)).isoformat()
        self.nova_tarefa(self.ana, "velha", prazo=ontem)
        tarefa_id = self.consulta("SELECT id FROM tarefas")[0]["id"]
        self.post(f"/tarefas/{tarefa_id}/alternar", cliente=self.ana)
        self.assertNotIn("atrasada", self.pagina(self.ana))

    def test_limpar_concluidas(self):
        self.nova_tarefa(self.ana, "feita")
        self.nova_tarefa(self.ana, "pendente")
        feita = self.consulta("SELECT id FROM tarefas WHERE titulo = 'feita'")[0]["id"]
        self.post(f"/tarefas/{feita}/alternar", cliente=self.ana)
        self.post("/tarefas/concluidas/limpar", cliente=self.ana)
        titulos = [linha["titulo"] for linha in self.consulta("SELECT titulo FROM tarefas")]
        self.assertEqual(titulos, ["pendente"])

    def test_pagina_inexistente_mostra_erro_amigavel(self):
        resposta = self.ana.get("/nao-existe")
        self.assertEqual(resposta.status_code, 404)
        self.assertIn("Página não encontrada", resposta.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
