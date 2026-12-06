"""Pauta: gerenciador de tarefas feito com Flask e SQLite."""
import os

from flask import Flask, render_template

from . import auth, db, seguranca, tarefas, utils

MENSAGENS_DE_ERRO = {
    400: ("Pedido inválido", "A sessão expirou ou o formulário não é válido. Volte e tente de novo."),
    404: ("Página não encontrada", "Esse endereço não existe ou a tarefa não é sua."),
    405: ("Ação não permitida", "Esse endereço não aceita esse tipo de pedido."),
    500: ("Algo deu errado", "Houve um erro inesperado. Tente novamente em instantes."),
}


def create_app(config_teste=None):
    """Fábrica da aplicação. `config_teste` permite sobrescrever a configuração nos testes."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        DATABASE=os.path.join(app.instance_path, "pauta.sqlite"),
        FUSO_UTC_HORAS=int(os.environ.get("FUSO_UTC_HORAS", "-3")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
    )
    if config_teste:
        app.config.update(config_teste)

    if not app.config["SECRET_KEY"]:
        if app.debug or app.testing:
            app.config["SECRET_KEY"] = "chave-de-desenvolvimento-nao-usar-em-producao"
        else:
            raise RuntimeError("Defina a variável de ambiente SECRET_KEY.")

    os.makedirs(app.instance_path, exist_ok=True)

    db.init_app(app)
    seguranca.init_app(app)
    utils.init_app(app)
    app.register_blueprint(auth.bp)
    app.register_blueprint(tarefas.bp)

    for codigo in MENSAGENS_DE_ERRO:
        app.register_error_handler(codigo, _pagina_de_erro)

    with app.app_context():
        db.init_db()

    return app


def _pagina_de_erro(erro):
    codigo = getattr(erro, "code", 500) or 500
    titulo, mensagem = MENSAGENS_DE_ERRO.get(codigo, MENSAGENS_DE_ERRO[500])
    return render_template("erro.html", codigo=codigo, titulo=titulo, mensagem=mensagem), codigo
