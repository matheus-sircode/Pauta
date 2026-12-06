# Modelagem do banco de dados

A Pauta usa duas entidades: **usuários** e **tarefas**. Cada usuário tem várias tarefas, e cada tarefa pertence a exatamente um usuário.

## Diagrama Entidade-Relacionamento (DER)

```mermaid
erDiagram
    USUARIOS ||--o{ TAREFAS : "possui"

    USUARIOS {
        integer id PK
        text nome_usuario UK "3 a 30 caracteres, único sem diferenciar maiúsculas"
        text senha_hash "nunca a senha em texto"
        text criado_em
    }

    TAREFAS {
        integer id PK
        integer usuario_id FK
        text titulo "1 a 120 caracteres"
        text descricao "até 500 caracteres"
        text prioridade "baixa, media ou alta"
        text prazo "AAAA-MM-DD, opcional"
        integer concluida "0 ou 1"
        text concluida_em "preenchido ao concluir"
        text criada_em
    }
```

## Cardinalidade

| Relacionamento | Cardinalidade | Leitura |
|---|---|---|
| USUARIOS — TAREFAS | 1 : N | Um usuário possui zero ou muitas tarefas. Uma tarefa pertence a um único usuário. |

A chave estrangeira `tarefas.usuario_id` usa `ON DELETE CASCADE`: ao excluir um usuário, as tarefas dele também são excluídas.

## Dicionário de dados

### usuarios

| Coluna | Tipo | Restrições | Descrição |
|---|---|---|---|
| id | INTEGER | PK, autoincremento | Identificador do usuário |
| nome_usuario | TEXT | NOT NULL, UNIQUE, NOCASE | Nome de login. `Ana` e `ana` contam como o mesmo nome |
| senha_hash | TEXT | NOT NULL | Hash da senha gerado com `werkzeug.security` |
| criado_em | TEXT | NOT NULL, padrão `datetime('now')` | Data e hora do cadastro (UTC) |

### tarefas

| Coluna | Tipo | Restrições | Descrição |
|---|---|---|---|
| id | INTEGER | PK, autoincremento | Identificador da tarefa |
| usuario_id | INTEGER | NOT NULL, FK → usuarios.id | Dono da tarefa |
| titulo | TEXT | NOT NULL, 1 a 120 caracteres | O que precisa ser feito |
| descricao | TEXT | NOT NULL, padrão vazio, até 500 caracteres | Detalhes opcionais |
| prioridade | TEXT | NOT NULL, `baixa`, `media` ou `alta` | Importância da tarefa |
| prazo | TEXT | opcional | Data limite no formato `AAAA-MM-DD` |
| concluida | INTEGER | NOT NULL, 0 ou 1 | 1 quando a tarefa foi concluída |
| concluida_em | TEXT | opcional | Data e hora da conclusão (UTC) |
| criada_em | TEXT | NOT NULL, padrão `datetime('now')` | Data e hora da criação (UTC) |

## Índice

`idx_tarefas_usuario (usuario_id, concluida, prazo)` acelera a consulta mais comum do sistema: listar as tarefas abertas de um usuário ordenadas por prazo.

## Regras de negócio

1. Toda consulta a `tarefas` filtra por `usuario_id`. Um usuário nunca vê nem altera tarefas de outro.
2. O prazo é opcional. Tarefas abertas com prazo anterior a hoje aparecem como atrasadas.
3. Ao concluir uma tarefa, `concluida_em` recebe a data atual. Ao reabrir, volta a ficar vazio.
4. Datas são guardadas em texto ISO (`AAAA-MM-DD`), que ordena corretamente como texto no SQLite.

## Script SQL

O esquema completo está em [`app/schema.sql`](../app/schema.sql).
