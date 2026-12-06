"""Cadastro, login e logout."""
import re
import sqlite3

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .seguranca import destino_seguro

bp = Blueprint("auth", __name__)

PADRAO_USUARIO = re.compile(r"[A-Za-z0-9_.-]{3,30}")
# Usado para gastar o mesmo tempo quando o usuário não existe (evita descobrir contas pelo tempo de resposta).
HASH_FALSO = generate_password_hash("senha-que-nao-existe")


@bp.route("/cadastro", methods=("GET", "POST"))
def cadastro():
    if g.usuario:
        return redirect(url_for("tarefas.index"))

    nome = ""
    if request.method == "POST":
        nome = request.form.get("nome_usuario", "").strip()
        senha = request.form.get("senha", "")
        confirmacao = request.form.get("confirmacao", "")

        erros = []
        if not PADRAO_USUARIO.fullmatch(nome):
            erros.append("O nome de usuário deve ter de 3 a 30 caracteres: letras, números, ponto, hífen ou sublinhado.")
        if len(senha) < 8:
            erros.append("A senha precisa ter pelo menos 8 caracteres.")
        elif len(senha) > 128:
            erros.append("A senha pode ter no máximo 128 caracteres.")
        if senha != confirmacao:
            erros.append("As senhas não coincidem.")

        if not erros:
            db = get_db()
            try:
                db.execute(
                    "INSERT INTO usuarios (nome_usuario, senha_hash) VALUES (?, ?)",
                    (nome, generate_password_hash(senha)),
                )
                db.commit()
            except sqlite3.IntegrityError:
                erros.append("Esse nome de usuário já está em uso.")
            else:
                flash("Conta criada. Entre para começar.", "sucesso")
                return redirect(url_for("auth.entrar"))

        for erro in erros:
            flash(erro, "erro")

    return render_template("auth/cadastro.html", nome=nome)


@bp.route("/entrar", methods=("GET", "POST"))
def entrar():
    if g.usuario:
        return redirect(url_for("tarefas.index"))

    nome = ""
    if request.method == "POST":
        nome = request.form.get("nome_usuario", "").strip()
        senha = request.form.get("senha", "")
        usuario = get_db().execute(
            "SELECT id, senha_hash FROM usuarios WHERE nome_usuario = ?", (nome,)
        ).fetchone()

        hash_guardado = usuario["senha_hash"] if usuario else HASH_FALSO
        senha_correta = check_password_hash(hash_guardado, senha)

        if usuario is None or not senha_correta:
            flash("Usuário ou senha incorretos.", "erro")
        else:
            session.clear()  # nova sessão a cada login
            session["usuario_id"] = usuario["id"]
            return redirect(destino_seguro(request.args.get("proximo"), url_for("tarefas.index")))

    return render_template("auth/entrar.html", nome=nome)


@bp.post("/sair")
def sair():
    session.clear()
    flash("Você saiu da sua conta.", "sucesso")
    return redirect(url_for("auth.entrar"))
