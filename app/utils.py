"""Funções de data e filtros usados nos templates."""
from datetime import date, datetime, timedelta, timezone

from flask import current_app

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
ROTULOS_PRIORIDADE = {"baixa": "baixa", "media": "média", "alta": "alta"}


def hoje():
    """Data de hoje no fuso configurado (Brasília por padrão), não no do servidor."""
    fuso = timezone(timedelta(hours=current_app.config["FUSO_UTC_HORAS"]))
    return datetime.now(fuso).date()


def formatar_prazo(texto):
    """Transforma '2026-12-08' em 'amanhã', 'ter, 8 dez' etc."""
    if not texto:
        return ""
    data = date.fromisoformat(texto)
    atual = hoje()
    diferenca = (data - atual).days
    if diferenca == 0:
        return "hoje"
    if diferenca == 1:
        return "amanhã"
    if diferenca == -1:
        return "ontem"
    resultado = f"{DIAS[data.weekday()]}, {data.day} {MESES[data.month - 1]}"
    if data.year != atual.year:
        resultado += f" {data.year}"
    return resultado


def contar(numero, singular, plural):
    return f"{numero} {singular if numero == 1 else plural}"


def init_app(app):
    app.jinja_env.filters["prazo"] = formatar_prazo
    app.jinja_env.filters["contar"] = contar
    app.jinja_env.filters["rotulo_prioridade"] = lambda chave: ROTULOS_PRIORIDADE.get(chave, chave)
