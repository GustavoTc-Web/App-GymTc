# Desenvolvimento remoto e Codex na nuvem

Atualização em **14/11/2026**: grupos privados de amigos em branch dependente do PR #5; 193 testes com todos os apps aprovados. Configure `APP_PUBLIC_ORIGIN` com a origem real do frontend para gerar links; o padrão Compose é `http://localhost:5173`. O ambiente remoto continua exigindo PostgreSQL isolado, sem dados/mídias do notebook. Isto não configura hospedagem pública. Nesta entrega, o host de navegador está indisponível: não houve revisão visual/interativa. Veja [groups.md](groups.md) e [validation.md](validation.md).

Atualização em **13/11/2026**: agrupamento visual de exercícios e demonstrações foram validados com **123 testes**, build, Chromium em desktop/celular simulado e volume persistente de mídia. A branch depende do PR #1. Consulte [validation.md](validation.md) e [o guia de mídia/atualização no Admin](exercise-demonstrations.md). Os registros abaixo preservam as etapas anteriores.

Atualização em **12/11/2026**: a etapa de sessões foi implementada e validada no ambiente Cloud anexado, usando o Compose existente e PostgreSQL isolado. A suíte completa passou com **110 testes**, e Chromium validou desktop/celular simulado. Resultados e limites estão em [validation.md](validation.md). As seções de preparação abaixo registram a receita e o estado da preparação original de 11/11/2026; não representam um bloqueio para a execução atual.

## Estado desta preparação

O código e as migrações podem ser obtidos pelo GitHub privado. Isso **não significa que um ambiente Codex Cloud já esteja configurado**. Nesta sessão não há ferramenta conectada para criar/configurar um ambiente Cloud; a consulta de sessões documentais também não encontrou sessão conectada. Nenhum banco, volume, conta de teste ou dado do notebook deve ser enviado.

A documentação oficial consultada em 11/11/2026 distingue criação de ambiente, revisão da preparação e publicação desse ambiente. Publicar um ambiente de desenvolvimento não é fazer deploy público da aplicação. Consulte [Codex Cloud](https://learn.chatgpt.com/docs/cloud) e [Cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments).

## Requisitos do projeto

| Componente | Versão esperada | Fonte no repositório |
| --- | --- | --- |
| Python | 3.13.18 | `backend/Dockerfile` |
| Django / DRF / Psycopg | 5.2.20 / 3.18.3 / 3.3.8 | `backend/requirements.in` e lock com hashes em `requirements.txt` |
| Node / npm | 22.23.4 / 10.x | `frontend/Dockerfile` e engines de `package.json` |
| React / TypeScript / Vite | 19.3.1 / 7.0.2 / 8.3.7 | `frontend/package.json` e `package-lock.json` |
| PostgreSQL | 17.11 | `compose.yaml` |

As imagens Docker também têm digests fixados. Não troque o banco por SQLite: a reordenação usa restrição de unicidade adiável do PostgreSQL. Não regenere locks nem remova hashes para contornar problemas de instalação. Se a plataforma não fornecer os runtimes necessários, registre a limitação e prepare-os antes de executar a aplicação.

Para instalar dependências, o ambiente precisa alcançar PyPI (`pypi.org`, `files.pythonhosted.org`) e npm (`registry.npmjs.org`), além de GitHub para obter o código. Se usar Docker, também precisa acessar os registros das imagens. Configure somente os destinos necessários na preparação remota. Não há dependência de chave OpenAI, IA ou serviço externo da aplicação.

## Opção com Docker Compose disponível no ambiente remoto

Use o fluxo do README numa cópia remota do repositório. O Compose deve ter seu próprio daemon e volumes; nunca conectar ao Docker do notebook. Gere `.env` e segredos **novos nesse ambiente**, sem copiar o `.env` local. O `.env.example` contém apenas placeholders; o Compose recebe as variáveis, mas iniciar o Django diretamente não carrega esse arquivo automaticamente.

```bash
test -f .env || cp .env.example .env
# Edite o .env remoto: substitua os placeholders por valores novos.
# Mantenha POSTGRES_HOST=db e o proxy interno http://backend:8000.
docker compose build
docker compose up -d db
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py test
docker compose exec -T frontend npm run build
```

O banco começa vazio. As migrações criam a estrutura; não importam usuários, fichas ou exercícios do notebook. Não há preenchimento automático do catálogo. Os fixtures da suíte existem somente no banco de testes.

## Opção nativa em Linux, sem presumir suporte a Docker

Os comandos abaixo são uma receita do **projeto**, não uma promessa de serviços instalados pela plataforma. Execute na raiz do checkout remoto, com Python 3.13.18, Node 22.23.4/npm 10 e binários PostgreSQL 17.11 (`initdb`, `pg_ctl`, `createdb`, `pg_isready`) disponíveis no PATH. `initdb` precisa rodar como usuário sem privilégios de root. Não instale serviços no notebook para usar esta receita.

### Dependências

```bash
python3.13 --version
node --version
npm --version
pg_ctl --version
python3.13 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r backend/requirements.txt
(cd frontend && npm ci)
```

### Variáveis novas, exclusivas do ambiente remoto

Este exemplo cria um arquivo ignorado pelo Git, com permissão restrita, sem imprimir os valores e sem substituir um arquivo existente. O arquivo precisa ser carregado em **cada shell** que executa o Django; ativar a venv não carrega variáveis. Não reutilize nenhum segredo do notebook.

```bash
umask 077
mkdir -p .local
.venv/bin/python - <<'PY'
import os
import secrets
from pathlib import Path

path = Path('.local/cloud.env')
values = {
    'DJANGO_SECRET_KEY': secrets.token_urlsafe(64),
    'DJANGO_DEBUG': 'true',
    'DJANGO_ALLOWED_HOSTS': 'localhost,127.0.0.1',
    'DJANGO_CSRF_TRUSTED_ORIGINS': 'http://localhost:5173,http://127.0.0.1:5173',
    'POSTGRES_DB': 'gymtc_cloud',
    'POSTGRES_USER': 'gymtc_cloud',
    'POSTGRES_PASSWORD': secrets.token_urlsafe(32),
    'POSTGRES_HOST': '127.0.0.1',
    'POSTGRES_PORT': '55432',
    'BACKEND_PROXY_TARGET': 'http://127.0.0.1:8000',
}
try:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
except FileExistsError:
    print('Arquivo remoto existente preservado.')
else:
    with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
        stream.write(''.join(f'{key}={value}\n' for key, value in values.items()))
PY
set -a
. ./.local/cloud.env
set +a
```

Esses valores aleatórios são seguros para a sintaxe simples de shell usada acima. Se trocar a geração por valores manuais, faça o escape apropriado. O papel PostgreSQL deste exemplo administra **somente o cluster descartável de desenvolvimento**; não é uma configuração de produção.

### PostgreSQL isolado no próprio ambiente

Use um diretório exclusivo do checkout remoto e a porta local 55432. O `if` impede reinicializar um cluster já existente. Preserve `.local/cloud.env` junto ao cluster remoto enquanto quiser reutilizá-lo; gerar outra senha não altera um banco já inicializado.

```bash
umask 077
export PGDATA="$PWD/.local/remote-postgres/data"
mkdir -p .local/remote-postgres
if [ ! -s "$PGDATA/PG_VERSION" ]; then
  printf '%s\n' "$POSTGRES_PASSWORD" > .local/remote-postgres/password
  initdb -D "$PGDATA" -U "$POSTGRES_USER" \
    --pwfile="$PWD/.local/remote-postgres/password" \
    --auth-host=scram-sha-256 --auth-local=peer --encoding=UTF8
fi
if ! pg_ctl -D "$PGDATA" status >/dev/null 2>&1; then
  pg_ctl -D "$PGDATA" -l "$PWD/.local/remote-postgres/server.log" \
    -o '-h 127.0.0.1 -p 55432' -w start
fi
pg_isready -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER"
# Execute createdb somente na primeira preparação do banco remoto.
PGPASSWORD="$POSTGRES_PASSWORD" createdb -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" \
  -U "$POSTGRES_USER" "$POSTGRES_DB"
```

Se o banco já existir, preserve-o e pule `createdb`; não apague o cluster para resolver o aviso. O usuário inicial possui a permissão CREATEDB necessária ao test runner. Nunca aponte essas variáveis para um banco de produção ou para o notebook.

### Migrações, verificações e build

Depois de carregar `.local/cloud.env` e iniciar o PostgreSQL:

```bash
.venv/bin/python backend/manage.py migrate --noinput
.venv/bin/python backend/manage.py check --database default
.venv/bin/python backend/manage.py makemigrations --check --dry-run
.venv/bin/python backend/manage.py migrate --check
.venv/bin/python backend/manage.py test
(cd frontend && npm run build)
```

Todos os aplicativos permanecem instalados. Os testes criam/removem apenas `test_gymtc_cloud`; o banco de desenvolvimento remoto é separado. O último resultado **local** registrado foi 89 testes aprovados, mas isso não comprova execução na nuvem. A preparação atual para envio não repete a suíte; os resultados anteriores estão em `validation.md`.

### Execução para desenvolvimento

Em dois terminais do ambiente remoto, carregue as variáveis em ambos antes dos comandos:

```bash
# Terminal 1, na raiz do checkout
set -a; . ./.local/cloud.env; set +a
.venv/bin/python backend/manage.py runserver 127.0.0.1:8000
```

```bash
# Terminal 2, na raiz do checkout
set -a; . ./.local/cloud.env; set +a
cd frontend
npm run dev -- --host 127.0.0.1
```

O React usa `/api/` relativo; o Vite encaminha para o Django local ao ambiente remoto. Não é deploy público. Se a plataforma oferecer preview por outro domínio/HTTPS, confirme seu funcionamento e configure **o host e a origem exatos** no Vite/Django, cookies e proxy conforme o README; a configuração atual permite localhost/127.0.0.1 e não garante esse preview. Não habilite curingas ou desative CSRF para contornar erros.

Encerre os servidores com Ctrl+C. Para parar somente o cluster remoto nativo, preservando arquivos: `pg_ctl -D "$PGDATA" -m fast -w stop`. No Compose, use `docker compose stop`. Não use remoção de volumes como procedimento normal.

## Próxima ação no Codex Cloud

Conforme a documentação oficial atual, abra **Work in → Cloud → Select environment → Create environment** ou **Settings → Codex Cloud → Environments → Create environment**. Selecione o repositório privado `GustavoTc-Web/App-GymTc`; conecte/autorize o GitHub se a interface solicitar. Essa conexão é distinta da credencial Git já disponível no notebook.

Peça a preparação usando este documento, a branch `main`, os runtimes fixados e PostgreSQL isolado. Revise o relatório de instalação, os resultados e os controles de privacidade, mantendo o acesso somente para você. Depois da confirmação **Environment published**, inicie uma nova tarefa. Esse fluxo é descrito em [Cloud environments](https://learn.chatgpt.com/docs/environments/cloud-environments); não foi executado por esta sessão.

Mensagem sugerida para a primeira tarefa:

> Leia README.md, docs/architecture.md, docs/cloud-development.md e docs/validation.md. Prepare e valide o projeto com todos os módulos instalados, dependências fixadas e PostgreSQL isolado deste ambiente. Use a branch main como base. Não conecte ao notebook, não importe dados, não altere funcionalidades, não faça deploy e não envie commits sem minha revisão. Informe os comandos executados e eventuais limitações.
