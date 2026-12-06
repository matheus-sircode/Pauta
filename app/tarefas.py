"""Rotas das tarefas: listar com filtros, criar, editar, concluir e excluir."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import get_db
from .seguranca import destino_seguro, login_obrigatorio
from .utils import hoje

bp = Blueprint("tarefas", __name__)

PRIORIDADES = {"baixa": "Baixa", "media": "Média", "alta": "Alta"}
STATUS = {"abertas": "Abertas", "concluidas": "Concluídas", "todas": "Todas"}
ORDENS = {"prazo": "Prazo", "prioridade": "Prioridade", "recentes": "Mais recentes"}

_PESO_PRIORIDADE = "CASE prioridade WHEN 'alta' THEN 3 WHEN 'media' THEN 2 ELSE 1 END"
# Só fragmentos fixos daqui entram no SQL; o que vem do usuário vai sempre como parâmetro (?).
ORDEM_SQL = {
    "prazo": f"prazo IS NULL, prazo, {_PESO_PRIORIDADE} DESC, id",
    "prioridade": f"{_PESO_PRIORIDADE} DESC, prazo IS NULL, prazo, id",
    "recentes": "id DESC",
}


def validar_tarefa(form):
    """Valida os campos do formulário. Devolve (dados, lista_de_erros)."""
    erros = []
    titulo = form.get("titulo", "").strip()
    descricao = form.get("descricao", "").strip()
    prioridade = form.get("prioridade", "media")
    prazo = form.get("prazo", "").strip() or None

    if not titulo:
        erros.append("Dê um título para a tarefa.")
    elif len(titulo) > 120:
        erros.append("O título pode ter no máximo 120 caracteres.")
    if len(descricao) > 500:
        erros.append("A descrição pode ter no máximo 500 caracteres.")
    if prioridade not in PRIORIDADES:
        erros.append("Escolha uma prioridade válida.")
    if prazo:
        try:
            prazo = date.fromisoformat(prazo).isoformat()
        except ValueError:
            erros.append("O prazo precisa ser uma data válida.")

    dados = {"titulo": titulo, "descricao": descricao, "prioridade": prioridade, "prazo": prazo}
    return dados, erros


def buscar_tarefa(tarefa_id):
    """Busca uma tarefa do usuário logado; tarefas de outras contas dão 404."""
    tarefa = get_db().execute(
        "SELECT * FROM tarefas WHERE id = ? AND usuario_id = ?", (tarefa_id, g.usuario["id"])
    ).fetchone()
    if tarefa is None:
        abort(404)
    return tarefa


def _escapar_like(texto):
    return texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _agrupar_por_prazo(tarefas, hoje_iso):
    grupos = [
        {"chave": "atrasadas", "titulo": "Atrasadas", "itens": []},
        {"chave": "hoje", "titulo": "Hoje", "itens": []},
        {"chave": "proximas", "titulo": "Próximas", "itens": []},
        {"chave": "sem-prazo", "titulo": "Sem prazo", "itens": []},
    ]
    for tarefa in tarefas:
        if tarefa["prazo"] is None:
            posicao = 3
        elif tarefa["prazo"] < hoje_iso:
            posicao = 0
        elif tarefa["prazo"] == hoje_iso:
            posicao = 1
        else:
            posicao = 2
        grupos[posicao]["itens"].append(tarefa)
    return [grupo for grupo in grupos if grupo["itens"]]


@bp.route("/")
@login_obrigatorio
def index():
    status = request.args.get("status", "abertas")
    if status not in STATUS:
        status = "abertas"
    prioridade = request.args.get("prioridade", "")
    if prioridade not in PRIORIDADES:
        prioridade = ""
    ordem = request.args.get("ordem", "prazo")
    if ordem not in ORDENS:
        ordem = "prazo"
    busca = request.args.get("q", "").strip()[:80]

    condicoes = ["usuario_id = ?"]
    parametros = [g.usuario["id"]]
    if status == "abertas":
        condicoes.append("concluida = 0")
    elif status == "concluidas":
        condicoes.append("concluida = 1")
    if prioridade:
        condicoes.append("prioridade = ?")
        parametros.append(prioridade)
    if busca:
        condicoes.append("(titulo LIKE ? ESCAPE '\\' OR descricao LIKE ? ESCAPE '\\')")
        padrao = f"%{_escapar_like(busca)}%"
        parametros += [padrao, padrao]

    db = get_db()
    tarefas = db.execute(
        f"SELECT * FROM tarefas WHERE {' AND '.join(condicoes)} ORDER BY {ORDEM_SQL[ordem]}",
        parametros,
    ).fetchall()

    hoje_iso = hoje().isoformat()
    resumo = db.execute(
        """
        SELECT COUNT(*) AS total,
               COALESCE(SUM(concluida = 0), 0) AS abertas,
               COALESCE(SUM(concluida = 1), 0) AS concluidas,
               COALESCE(SUM(concluida = 0 AND prazo < ?), 0) AS atrasadas
        FROM tarefas WHERE usuario_id = ?
        """,
        (hoje_iso, g.usuario["id"]),
    ).fetchone()

    return render_template(
        "tarefas/index.html",
        tarefas=tarefas,
        grupos=_agrupar_por_prazo(tarefas, hoje_iso) if status == "abertas" else None,
        resumo=resumo,
        filtros={"status": status, "prioridade": prioridade, "ordem": ordem, "q": busca},
        filtros_ativos=bool(prioridade or busca),
        prioridades=PRIORIDADES,
        status_opcoes=STATUS,
        ordens=ORDENS,
        hoje_iso=hoje_iso,
    )


@bp.post("/tarefas")
@login_obrigatorio
def criar():
    dados, erros = validar_tarefa(request.form)
    if erros:
        for erro in erros:
            flash(erro, "erro")
        return redirect(url_for("tarefas.index"))

    db = get_db()
    db.execute(
        "INSERT INTO tarefas (usuario_id, titulo, descricao, prioridade, prazo) VALUES (?, ?, ?, ?, ?)",
        (g.usuario["id"], dados["titulo"], dados["descricao"], dados["prioridade"], dados["prazo"]),
    )
    db.commit()
    flash("Tarefa adicionada.", "sucesso")
    return redirect(url_for("tarefas.index"))


@bp.route("/tarefas/<int:tarefa_id>/editar", methods=("GET", "POST"))
@login_obrigatorio
def editar(tarefa_id):
    tarefa = buscar_tarefa(tarefa_id)
    valores = tarefa

    if request.method == "POST":
        valores, erros = validar_tarefa(request.form)
        if erros:
            for erro in erros:
                flash(erro, "erro")
        else:
            db = get_db()
            db.execute(
                "UPDATE tarefas SET titulo = ?, descricao = ?, prioridade = ?, prazo = ? "
                "WHERE id = ? AND usuario_id = ?",
                (valores["titulo"], valores["descricao"], valores["prioridade"], valores["prazo"],
                 tarefa_id, g.usuario["id"]),
            )
            db.commit()
            flash("Alterações salvas.", "sucesso")
            return redirect(url_for("tarefas.index"))

    return render_template("tarefas/editar.html", tarefa=tarefa, valores=valores, prioridades=PRIORIDADES)


@bp.post("/tarefas/<int:tarefa_id>/alternar")
@login_obrigatorio
def alternar(tarefa_id):
    tarefa = buscar_tarefa(tarefa_id)
    concluir = 0 if tarefa["concluida"] else 1
    db = get_db()
    db.execute(
        "UPDATE tarefas SET concluida = ?, "
        "concluida_em = CASE WHEN ? = 1 THEN datetime('now') ELSE NULL END "
        "WHERE id = ? AND usuario_id = ?",
        (concluir, concluir, tarefa_id, g.usuario["id"]),
    )
    db.commit()
    return redirect(destino_seguro(request.form.get("proximo"), url_for("tarefas.index")))


@bp.post("/tarefas/<int:tarefa_id>/excluir")
@login_obrigatorio
def excluir(tarefa_id):
    buscar_tarefa(tarefa_id)
    db = get_db()
    db.execute("DELETE FROM tarefas WHERE id = ? AND usuario_id = ?", (tarefa_id, g.usuario["id"]))
    db.commit()
    flash("Tarefa excluída.", "sucesso")
    return redirect(destino_seguro(request.form.get("proximo"), url_for("tarefas.index")))


@bp.post("/tarefas/concluidas/limpar")
@login_obrigatorio
def limpar_concluidas():
    db = get_db()
    cursor = db.execute("DELETE FROM tarefas WHERE usuario_id = ? AND concluida = 1", (g.usuario["id"],))
    db.commit()
    flash(f"{cursor.rowcount} tarefa(s) concluída(s) removida(s).", "sucesso")
    return redirect(url_for("tarefas.index", status="concluidas"))
