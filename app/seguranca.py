"""Sessão, proteção CSRF, login obrigatório e cabeçalhos de segurança."""
import functools
import hmac
import secrets

from flask import abort, g, redirect, request, session, url_for
from markupsafe import Markup

from .db import get_db

CSP = (
    "default-src 'self'; "
    "style-src 'self' https://fonts.googleapis.com; "
    "font-src https://fonts.gstatic.com; "
    "img-src 'self' data:; "
    "script-src 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'"
)


def token_csrf():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def campo_csrf():
    """Campo oculto que deve existir em todo formulário POST."""
    return Markup('<input type="hidden" name="csrf_token" value="{}">').format(token_csrf())


def validar_csrf():
    if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
        return
    enviado = request.form.get("csrf_token", "").encode()
    esperado = session.get("csrf_token", "").encode()
    if not esperado or not hmac.compare_digest(enviado, esperado):
        abort(400)


def carregar_usuario():
    g.usuario = None
    if request.endpoint == "static":
        return
    usuario_id = session.get("usuario_id")
    if usuario_id is None:
        return
    g.usuario = get_db().execute(
        "SELECT id, nome_usuario FROM usuarios WHERE id = ?", (usuario_id,)
    ).fetchone()
    if g.usuario is None:  # conta removida: derruba a sessão antiga
        session.clear()


def login_obrigatorio(view):
    @functools.wraps(view)
    def envolvida(**kwargs):
        if g.usuario is None:
            proximo = request.path if request.method == "GET" else None
            return redirect(url_for("auth.entrar", proximo=proximo))
        return view(**kwargs)

    return envolvida


def destino_seguro(destino, padrao):
    """Só aceita caminhos internos, evitando redirecionamento para sites externos."""
    if destino and destino.startswith("/") and not destino.startswith("//") and "\\" not in destino:
        return destino
    return padrao


def cabecalhos_seguranca(resposta):
    resposta.headers.setdefault("X-Content-Type-Options", "nosniff")
    resposta.headers.setdefault("X-Frame-Options", "DENY")
    resposta.headers.setdefault("Referrer-Policy", "same-origin")
    resposta.headers.setdefault("Content-Security-Policy", CSP)
    if request.endpoint != "static":
        resposta.headers.setdefault("Cache-Control", "no-store")
    return resposta


def init_app(app):
    app.before_request(carregar_usuario)
    app.before_request(validar_csrf)
    app.after_request(cabecalhos_seguranca)
    app.jinja_env.globals["campo_csrf"] = campo_csrf
