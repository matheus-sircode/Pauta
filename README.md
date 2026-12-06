# Pauta

Gerenciador de tarefas com login, prazos, prioridades e filtros. Feito com **Python, Flask e SQLite**, sem ORM: todas as consultas são SQL escrito à mão.

Cada pessoa cria a própria conta e vê só as próprias tarefas. As tarefas abertas aparecem agrupadas por prazo (atrasadas, hoje, próximas e sem prazo), com a prioridade indicada por cor e por texto.

**Demonstração online:** https://pauta-cpoz.onrender.com

O site roda no plano gratuito do Render: se ficar parado, o primeiro acesso pode levar cerca de um minuto para acordar, e os dados de teste podem ser apagados quando o serviço reinicia.

## Telas

![Lista de tarefas, com filtros e agrupamento por prazo](docs/tela-principal.png)

| Edição de tarefa | Login |
|---|---|
| ![Tela de edição de tarefa](docs/tela-editar.png) | ![Tela de login](docs/tela-login.png) |

## Funcionalidades

- Cadastro, login e logout, com senhas protegidas por hash
- Criar, editar, concluir, reabrir e excluir tarefas
- Prioridade (baixa, média, alta) e prazo opcional
- Grupos automáticos: atrasadas, hoje, próximas e sem prazo
- Filtros por status (abertas, concluídas, todas) e por prioridade
- Busca por título e descrição
- Ordenação por prazo, prioridade ou mais recentes
- Resumo no topo (quantas abertas, atrasadas e concluídas)
- Layout responsivo, navegação por teclado e foco visível

## Tecnologias

| Camada | O que foi usado |
|---|---|
| Back-end | Python 3.10+ e Flask |
| Banco de dados | SQLite com o módulo `sqlite3` da biblioteca padrão (SQL puro) |
| Front-end | HTML, CSS e um pequeno JavaScript (templates Jinja2) |
| Testes | `unittest` da biblioteca padrão |
| Deploy | Gunicorn |

## Como rodar

Pré-requisito: Python 3.10 ou superior e Git.

```bash
git clone https://github.com/matheus-sircode/pauta.git
cd pauta

# Ambiente virtual
python -m venv venv
source venv/bin/activate        # Windows (PowerShell): venv\Scripts\Activate.ps1

# Dependências
pip install -r requirements.txt

# Servidor de desenvolvimento
flask --app app run --debug
```

Abra http://127.0.0.1:5000, crie uma conta e comece a usar. O banco (`instance/pauta.sqlite`) é criado automaticamente na primeira execução.

## Testes

```bash
python -m unittest -v
```

São 26 testes que cobrem cadastro e login, validação de dados, isolamento entre usuários, filtros, busca, agrupamento por prazo e proteções de segurança.

## Variáveis de ambiente

Veja [`.env.example`](.env.example).

| Variável | Para que serve | Padrão |
|---|---|---|
| `SECRET_KEY` | Assina a sessão. **Obrigatória em produção** | chave fixa só em modo debug |
| `SESSION_COOKIE_SECURE` | Use `1` quando o site estiver em HTTPS | `0` |
| `FUSO_UTC_HORAS` | Fuso usado para decidir o que é "hoje" | `-3` (Brasília) |

## Estrutura do projeto

```
pauta/
├── app/
│   ├── __init__.py        # fábrica da aplicação (create_app) e páginas de erro
│   ├── db.py              # conexão com o SQLite
│   ├── schema.sql         # tabelas e índice
│   ├── seguranca.py       # CSRF, login obrigatório, cabeçalhos de segurança
│   ├── auth.py            # cadastro, login e logout
│   ├── tarefas.py         # listar, criar, editar, concluir e excluir
│   ├── utils.py           # datas e filtros dos templates
│   ├── templates/         # páginas HTML (Jinja2)
│   └── static/            # CSS e JavaScript
├── docs/der.md            # modelagem do banco: DER e dicionário de dados
├── tests/test_pauta.py    # testes automatizados
├── requirements.txt
├── Procfile / render.yaml # configuração de deploy
└── .env.example
```

## Modelagem do banco

Duas tabelas, ligadas por uma relação 1 para N: um usuário possui várias tarefas.

```mermaid
erDiagram
    USUARIOS ||--o{ TAREFAS : "possui"
    USUARIOS {
        integer id PK
        text nome_usuario UK
        text senha_hash
        text criado_em
    }
    TAREFAS {
        integer id PK
        integer usuario_id FK
        text titulo
        text descricao
        text prioridade
        text prazo
        integer concluida
        text concluida_em
        text criada_em
    }
```

O dicionário de dados completo e as regras de negócio estão em [`docs/der.md`](docs/der.md).

## Decisões técnicas

- **SQL puro em vez de ORM.** Escolhi escrever as consultas à mão para praticar SQL (filtros dinâmicos, agregações, índices, chaves estrangeiras) e entender o que acontece por baixo. Em um projeto maior, um ORM como o SQLAlchemy seria o próximo passo.
- **Consultas parametrizadas.** Nenhum dado digitado pelo usuário é concatenado no SQL, o que previne SQL injection. A ordenação usa apenas fragmentos fixos escolhidos de uma lista permitida.
- **Isolamento por usuário.** Toda busca e alteração de tarefa filtra por `usuario_id`. Acessar a tarefa de outra pessoa devolve 404.
- **Senhas com hash.** `generate_password_hash` e `check_password_hash`, do Werkzeug. A senha nunca é guardada em texto.
- **Proteção CSRF.** Todo formulário POST carrega um token da sessão, validado a cada requisição.
- **Cabeçalhos de segurança.** Content-Security-Policy, `X-Frame-Options`, `X-Content-Type-Options` e `Referrer-Policy`.
- **Redirecionamento seguro.** O parâmetro `proximo` do login só aceita caminhos internos.
- **XSS.** O Jinja2 escapa todo texto digitado pelo usuário; há teste para isso.
- **Fuso horário.** "Hoje" é calculado no fuso configurado e não no do servidor, para as tarefas não aparecerem atrasadas à noite em hospedagens que usam UTC.

## Deploy

O projeto já vem com `Procfile` e `render.yaml` para hospedagens como o Render:

1. Suba o repositório no GitHub.
2. No Render, crie um *Web Service* a partir do repositório (ou use *Blueprint* com o `render.yaml`).
3. Comando de build: `pip install -r requirements.txt`. Comando de start: `gunicorn "app:create_app()"`.
4. Defina `SECRET_KEY` (valor longo e aleatório) e `SESSION_COOKIE_SECURE=1`.

Atenção: em planos gratuitos o disco é temporário, então o arquivo SQLite pode ser apagado a cada novo deploy. Para uso real, use um disco persistente ou migre para um banco gerenciado (veja o roadmap).

## Roadmap

- [ ] Migrar para MySQL ou PostgreSQL
- [ ] Categorias e etiquetas para as tarefas
- [ ] Limite de tentativas de login
- [ ] Recuperação de senha
- [ ] Paginação da lista
- [ ] API REST com autenticação por token
- [ ] Modo escuro

## Licença

Distribuído sob a licença MIT. Veja [`LICENSE`](LICENSE).

## Autor

Matheus von Mühlen, estudante de Técnico em TI.
