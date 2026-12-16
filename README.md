# IronBook

Aplicação de academia em desenvolvimento, com interface pensada para celular. Já foram implementados cadastro, login por e-mail, edição de nome, logout, catálogo de exercícios, fichas pessoais e registro dos treinos realizados. A autenticação usa sessões do Django com cookies HttpOnly e proteção CSRF. O catálogo consulta os exercícios reais mantidos pelo Admin. Em **Meus treinos**, cada pessoa gerencia suas fichas, inicia uma sessão, registra séries, retoma o progresso salvo e consulta seu histórico de concluídos.

A [revisão do beta](docs/beta-review.md) registra os testes de liberação, as correções de reenvio e recuperação de séries e as verificações pendentes no Render e no aparelho.

**Estado atual:** sessões realizadas têm uma cópia independente da ficha, salvamento no servidor e proteção contra duplicação. A migração aditiva `workouts/0002` preserva as tabelas anteriores. Verificações e testes usam todos os aplicativos, incluindo workouts, sem excluir módulos ou silenciar verificações. Resultados e registros das etapas anteriores estão em [docs/validation.md](docs/validation.md).

Durante o treino, cada exercício pode consultar **Último treino**, uma referência histórica compacta com data, carga e repetições das séries realizadas, pelo ID de origem e somente do próprio usuário. A consulta é em lote e não preenche os campos atuais. Sem histórico elegível aparece **Primeiro registro deste exercício**; sem vínculo de origem ou em falha de rede, a indisponibilidade é explicada. Regras, dependência dos PRs #1/#2 e roteiro estão em [docs/last-performance.md](docs/last-performance.md).

No Admin, demonstrações podem ser organizadas como **Permissão pendente**, sem créditos obrigatórios. No **Compose local**, `DJANGO_DEBUG=true` junto de `DJANGO_ALLOW_PENDING_DEMONSTRATIONS=true` libera essas mídias para usuários autenticados, inclusive nos endpoints de detalhes/arquivos, sem mudar status ou créditos. Fora desse modo, permanece a regra de publicação: **Uso autorizado** com origem e licença/permissão verificadas pelo administrador. O botão **Ver execução** fica sempre visível no catálogo, seletor e treino; sem demonstração disponível ele fica desabilitado com **Demonstração ainda não cadastrada**. Veja [ativação e teste no notebook](docs/local-demonstrations.md). A migração anterior `exercises/0003` continua preservada; esta atualização não tem migração nova.

## Perfil e segurança

Ao escolher uma foto, **Enquadrar foto** permite arrastar, usar zoom/teclado e centralizar antes de salvar. **Ajustar enquadramento** reutiliza a foto já salva, com aviso sobre áreas/qualidade descartadas. O servidor valida o arquivo original e salva o quadrado escolhido; perfil e cabeçalho usam o mesmo resultado. Cancelar não envia e erros preservam o ajuste para nova tentativa. Sem migração nova. Branch `feat/profile-photo-framing`, dependente do PR #9 aberto; veja [atualização e roteiro de fotos](docs/profile-photo-framing.md).

O cabeçalho oferece Meu perfil, Segurança e Sair. Edite o nome existente, envie/substitua/remova foto privada e consulte o e-mail sem alterá-lo. Troca de senha exige a atual; Esqueci minha senha usa link temporário de uso único. No Compose local, mensagens aparecem somente no console do backend, **sem envio de e-mail real**. A migração aditiva `accounts/0002_user_photo` e Pillow 13.0.0 (lock com hashes) preservam contas e mídias existentes. Veja [atualização, sessão, fotos e roteiro](docs/experience-reorganization.md). A reorganização foi separada em três branches/PRs dependentes: perfil/segurança, fichas/progresso e grupos, sobre os PRs #5/#6. Para testar tudo junto, use `feat/groups-navigation`; comandos e roteiros estão no guia.

## Fichas e progresso

Em **Meus treinos → Cardio**, registre e gerencie atividades por data. Em **Progresso**, **Musculação** abre o histórico e a evolução de carga. **Cardio** mostra o total da semana e a evolução dos minutos nas últimas oito semanas. [Guia de cardio e atualização](docs/cardio-progress.md)

Em **Meus treinos → Fichas**, **Rotina semanal** permite montar uma semana de segunda a domingo com fichas existentes, novas fichas ou dias de descanso. Ao abrir a rotina, o dia atual fica destacado. Você pode selecionar qualquer dia para iniciar sua ficha. Veja as regras, a migração e o roteiro no [guia da rotina semanal](docs/weekly-routine.md).

No editor, cada exercício mostra sua meta resumida. Use **Ajustar meta** para abrir séries e repetições. Para compilar e testar o app Android na rede Wi-Fi, siga o [guia do APK de desenvolvimento](docs/android-development.md).

Em **Progresso → Por ficha**, selecione a ficha e o período. **Últimas 4 semanas** inclui a atual e indica semanas sem registro. O agrupamento usa a data de início da sessão em `America/Sao_Paulo`, de segunda a domingo. Cada exercício mostra a primeira série concluída da sessão mais recente daquela semana em que ele foi realizado. A data e o número da sessão acompanham a referência. Abra **Ver sessões e séries** para consultar os registros da semana.

A comparação usa a última semana com referência do mesmo exercício dentro do período. O destaque aparece quando só a carga ou só as repetições aumentam. A ficha mantém seu vínculo com as sessões após edições, e os detalhes mostram o nome, os exercícios e as séries registrados no dia.

Meus treinos separa Fichas de Progresso. Lista resumida, detalhes/editor próprios, retomada por Continuar treino e exclusão confirmada apenas do planejamento, bloqueada durante sessão em andamento. Progresso consulta séries realizadas por ID de origem e sessões paginadas; histórico, Último treino, grupos e cargas permanecem. GET `/api/workouts/sessions/` agora retorna `{count, next, previous, results}`. Veja [regras e roteiro de teste](docs/experience-reorganization.md#entrega-2--fichas-e-progresso).

## Grupos privados

A área **Grupos** reúne **Feed**, **Classificação** e **Membros**. **Fazer check-in** publica uma imagem da galeria ou da câmera, com legenda opcional, mesmo para quem ainda não tem treinos cadastrados. A ação de compartilhar um treino concluído continua disponível a partir do treino. O feed só é acessível a membros e não inclui fichas, cargas, séries ou histórico pessoal. A classificação conta dias distintos no mês em São Paulo, inclui membros com zero e mantém empates.

Em **Configurações**, o responsável administra a foto do grupo, nome, descrição e convites. Convites anteriores ficam recolhidos. Abra um link recebido ou use **Entrar com convite** em **Grupos** para colá-lo e confirmar a entrada. Consulte o [contrato de Grupos](frontend/GROUPS-INTEGRATION.md), a [configuração Wi-Fi do APK](docs/android-development.md) e o [guia de beta online](docs/online-beta.md).

## Requisitos e versões

Instale o Docker Desktop com contêineres Linux e Docker Compose 2.20 ou superior. Não é necessário instalar Python, Node ou PostgreSQL na máquina para usar o Compose.

| Componente | Versão fixada |
| --- | --- |
| Python | 3.13.18 |
| Django | 5.2.20, linha 5.2 LTS |
| Django REST Framework | 3.18.3 |
| Psycopg | 3.3.8, instalação binária |
| Pillow | 13.0.0, validação/normalização das fotos |
| PostgreSQL | 17.11 |
| Node.js | 22.23.4 |
| React / React DOM | 19.3.1 |
| TypeScript | 7.0.2 |
| Vite / plugin React | 8.3.7 / 6.3.0 |

Compatibilidade consultada em 10/11/2026: [Django 5.2 e Python](https://docs.djangoproject.com/en/5.2/releases/5.2/), [DRF](https://www.django-rest-framework.org/#requirements), [PostgreSQL e Psycopg no Django](https://docs.djangoproject.com/en/5.2/ref/databases/#postgresql-notes), [Node exigido pelo Vite](https://vite.dev/guide/). Os metadados dos registros oficiais PyPI e npm também foram conferidos, incluindo os requisitos do plugin React.

As imagens oficiais estão fixadas por versão **e digest**. `backend/requirements.txt` fixa todas as dependências Python, com hashes; o Docker exige esses hashes na instalação. `frontend/package-lock.json` fixa a árvore npm com integridade; o Docker usa `npm ci`. Os arquivos de lock devem ser versionados. Atualizações de segurança exigem atualizar deliberadamente as versões, os locks e os digests.

## Primeira execução

Execute os comandos na raiz deste repositório. No PowerShell:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

No Linux/macOS, o equivalente é `test -f .env || cp .env.example .env`. Esses comandos preservam um `.env` que já exista.

1. Edite `.env` e substitua `POSTGRES_PASSWORD` por uma senha local. Mantenha `POSTGRES_HOST=db`: esse é o nome do serviço na rede do Compose.
2. Construa as imagens:

```powershell
docker compose build
```

3. Gere uma chave e copie a saída para `DJANGO_SECRET_KEY` no `.env`:

```powershell
docker compose run --rm --no-deps backend python -c "import secrets; print(secrets.token_urlsafe(64))"
```

4. Inicie o banco, aplique as migrações e suba os serviços:

```powershell
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d
docker compose ps
```

As migrações são aplicadas explicitamente; iniciar o servidor não altera o esquema automaticamente. O Compose espera o banco ficar saudável antes de iniciar o Django e espera a API ficar saudável antes de iniciar o front-end.

- Página inicial: <http://localhost:5173>
- Saúde da API: <http://localhost:8000/api/health/>
- Administração do Django: <http://localhost:8000/admin/>

A saúde retorna `200 {"status":"ok"}` quando consegue consultar o banco. Se o banco estiver indisponível, retorna `503 {"status":"unavailable"}`. Esse teste não substitui a aplicação de migrações. O diagnóstico continua disponível na API e não aparece na interface do produto.

O `.env` local e os segredos não são versionados. Somente as variáveis necessárias a cada serviço são repassadas pelo Compose; o front-end recebe apenas o endereço interno do proxy. Não coloque segredos em variáveis `VITE_*`, pois elas podem ser incorporadas ao JavaScript público.

## Atualizar uma instalação existente

Preserve o `.env`, o banco e os volumes. A migração `challenges.0002` adiciona dados de check-in e fotos aos grupos existentes. As migrações são aplicadas em ordem e os arquivos e registros existentes são preservados. Com Docker Desktop iniciado, execute na raiz:

```powershell
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d
docker compose ps
```

O rebuild inclui os novos arquivos nas imagens. Caso o autoreload tenha parado durante uma edição que criou módulos novos, `docker compose restart backend` reinicia o servidor usando os arquivos atuais, preservando as sessões no banco. Reabra o terminal se o comando `docker` não for reconhecido após a instalação do Docker Desktop.

## Autenticação e navegação

Quando o Django estiver inicializando, abra <http://localhost:5173>. O React verifica a sessão antes de decidir a tela e usa rotas por hash, sem dependência adicional de roteamento: `#/cadastro`, `#/login`, `#/meus-treinos`, `#/exercicios`, `#/grupos` e links `#/convite/<token>`. O cadastro leva ao login com uma mensagem de sucesso; não inicia sessão automaticamente. A área autenticada tem navegação entre **Meus treinos**, **Exercícios** e **Grupos**.

| Método | Endpoint | Comportamento |
| --- | --- | --- |
| GET | `/api/auth/csrf/` | Retorna `csrfToken` mascarado e define o cookie CSRF |
| POST | `/api/auth/register/` | Recebe `first_name`, `email`, `password`, `password_confirmation`; cria conta sem privilégios |
| POST | `/api/auth/login/` | Recebe `email`, `password`; inicia sessão e retorna dados básicos do usuário |
| GET | `/api/auth/me/` | Retorna `id`, `email`, `first_name` e `photo_url` privado do usuário autenticado |
| PATCH | `/api/auth/me/` | Altera somente `first_name` do usuário da sessão e retorna seus dados básicos |
| POST | `/api/auth/logout/` | Invalida a sessão no servidor e remove o cookie de sessão |

Todo POST e PATCH acima exige cookie CSRF e cabeçalho `X-CSRFToken`, incluindo cadastro e login anônimos. Antes de cada escrita, o React busca um token novo. Isso acompanha a rotação do CSRF no login. Cookies de sessão e CSRF são HttpOnly; o JavaScript usa o token mascarado da resposta JSON, não lê os cookies. Nenhuma credencial ou token de autenticação é salvo em localStorage ou sessionStorage.

O e-mail inteiro é convertido para minúsculas e espaços externos são removidos, mantendo a política e as restrições do modelo existente. Os quatro validadores de senha do Django são aplicados com o usuário candidato, e senhas são salvas pelo manager que usa `set_password`. Senhas não são aparadas; os endpoints limitam sua entrada a 4096 caracteres. O cadastro aceita apenas os quatro campos documentados e rejeita campos administrativos.

O campo **Como você quer ser chamado?** usa o `first_name` que já existia no usuário, com limite de **150 caracteres** no banco, na API e nos formulários. É obrigatório no cadastro e na edição: espaços externos são removidos, vazio/só espaços é recusado e acentos, espaços internos, hífens e apóstrofos são preservados. O campo de nome não foi duplicado nem preenchido artificialmente nas contas antigas. Quem ainda não tem nome vê **Olá!**; quem cadastrou Gustavo vê **Olá, Gustavo!**, sem usar o e-mail como alternativa.

Em **Meus treinos**, **Editar nome** abre um formulário simples com Salvar e Cancelar. A edição exige sessão e CSRF, aceita apenas `first_name` e salva em `request.user`, sem aceitar IDs como alvo. Atualiza a saudação na hora e persiste após recarregar. Senha, permissões e sessão não são alteradas.

O login inválido retorna `401` com a mesma mensagem para e-mail desconhecido, senha incorreta e conta inativa. A consulta privada sem sessão retorna `403` com `code: not_authenticated`, comportamento da autenticação de sessão do DRF. Falha CSRF também retorna `403`, com `code: csrf_failed`. A interface distingue esses casos. Por padrão a sessão dura oito horas. [Manter conectado por 30 dias](docs/acesso-e-sessao.md) ativa a renovação durante o uso e vem marcado no Android. Em uma página autenticada, a sessão é conferida ao voltar à aba e a cada minuto enquanto ela estiver visível; uma sessão expirada leva ao login. Uma falha de conexão é informada sem presumir que o usuário saiu.

Há limitação básica por IP: **10 tentativas de login/minuto** e **5 de cadastro/hora**, incluindo envios inválidos. O retorno é `429` com `Retry-After`. Usa o cache local em memória de cada processo; reinícios, múltiplos workers e concorrência limitam sua eficácia. Não é proteção suficiente contra ataques. Não se confia em `X-Forwarded-For` (`NUM_PROXIES=0`); atrás do Vite, clientes compartilham o IP do proxy e também a cota. Antes da abertura pública, serão necessários limites na infraestrutura, identificação confiável do IP e armazenamento compartilhado apropriado.

A recuperação de senha usa o console por padrão no Compose. Para enviar a uma caixa real, configure o provedor, as credenciais no `.env` e a origem do frontend que abrirá o link. Verificação de e-mail e proteção contra abuso continuam pendentes antes da abertura pública. Fichas, sessões realizadas, cargas por série, histórico simples e grupos privados estão disponíveis. Metas, gráficos e desafios continuam pendentes. [Configuração SMTP](docs/experience-reorganization.md#envio-por-smtp)

Veja o [roteiro no navegador e no Insomnia](docs/auth-testing.md), com exemplos de JSON, cookies, CSRF e o caminho do nome entre formulário, API e banco.

## Catálogo de exercícios

A página **Exercícios** e o seletor da ficha usam seções expansíveis por grupo, inicialmente recolhidas, com nome e contagem. **Pernas** reúne as subdivisões originais sem reclassificar os registros. Nome, grupo e equipamento usam os metadados da API; o seletor usa linhas compactas. Digite a busca e/ou escolha filtros e pressione **Buscar**. **Limpar busca e filtros** restaura a consulta completa recolhida. Buscar/filtrar abre os grupos com resultados e atualiza suas contagens, preservando a ficha em edição. Há estados de carregamento, catálogo vazio, nenhum resultado e falha com **Tentar novamente**. Sessão expirada mantém o redirecionamento para login.

- `GET /api/exercises/`: listagem autenticada, preservando o formato de lista JSON sem paginação existente. Parâmetros opcionais: `search` (parte do nome, sem distinção de maiúsculas), `muscle_group` e `equipment` (códigos do modelo).
- `GET /api/exercises/metadata/`: listas `muscle_groups` e `equipment`, com pares `value`/`label` derivados de `Exercise.MuscleGroup.choices` e `Exercise.Equipment.choices`. A composição visual `muscle_group_sections` reúne membros inferiores em Pernas; não há cópias dos rótulos no React.

Os filtros são combinados no banco antes da etapa de paginação do DRF. A API de catálogo continua somente de leitura para usuários comuns autenticados; manutenção permanece no Django Admin. A migração inicial e os registros manuais foram preservados. A migração nova acrescenta mídia opcional; não houve preenchimento automático do catálogo nem associação de mídias do notebook.

Consulte [docs/catalog.md](docs/catalog.md) para contrato, comandos e roteiro curto de revisão. O mesmo componente de catálogo, com os mesmos filtros e metadados, permite selecionar exercícios no editor de fichas.

## Demonstrações de execução

No Django Admin, edite um exercício existente para vincular GIF (até 8 MiB), MP4/WebM (até 20 MiB) ou link HTTPS direto de MP4/WebM do Wikimedia Commons. Origem e licença/permissão são obrigatórias para Uso autorizado; pendentes podem ser salvas sem créditos e o modo local permite assisti-las. Descrição textual é opcional. **Ver execução** aparece sempre no catálogo, seletor e treino; sem mídia fica desabilitado com Demonstração ainda não cadastrada. O modal tem controles, Escape, foco preservado e carrega a mídia sob demanda. Falhas não interrompem ficha ou treino; mídia atual do catálogo não muda histórico.

Arquivos ficam no volume persistente Docker `exercise_media`, montado em `/data/media`, e são servidos por rota autenticada. Preserve e inclua esse volume nos backups junto do banco; nenhum upload deve ir para o Git. Fora do Docker, use `backend/media/` ou `DJANGO_MEDIA_ROOT` persistente. Nenhuma mídia do catálogo real foi preenchida nesta nuvem. Consulte [formatos, decisão de armazenamento, atualização e roteiro manual no Admin](docs/exercise-demonstrations.md).

## Fichas de treino

Em **Meus treinos**, use **Criar treino**, preencha nome e descrição opcional e abra **Selecionar exercícios do catálogo**. Cada inclusão tem séries, repetições mínimas/máximas e controles **Subir**, **Descer** e **Remover**. É possível repetir um exercício em posições distintas ou salvar uma ficha vazia. O formulário é preservado se o salvamento falhar e bloqueia novos envios durante a requisição.

**Arquivar** pede confirmação e preserva os itens. O seletor **Consultar fichas → Arquivados** permite consultar, editar e **Reativar**. Um exercício desativado no Admin continua visível nas fichas que já o usam, com aviso de indisponibilidade para novas inclusões. Excluir ficha exige confirmação e CSRF; remove somente o planejamento e é bloqueado se houver sessão vinculada em andamento. Sessões, séries, progresso e compartilhamentos são preservados.

| Método | Endpoint | Comportamento |
| --- | --- | --- |
| GET | `/api/workouts/?status=active` | Próprias fichas ativas; `archived` e `all` também são aceitos |
| POST | `/api/workouts/` | Cria ficha, definindo o proprietário pela sessão |
| GET | `/api/workouts/{id}/` | Consulta ficha própria com seus itens e exercícios |
| PUT | `/api/workouts/{id}/` | Salva nome, descrição e lista completa de itens em transação |
| PATCH | `/api/workouts/{id}/` | Recebe somente `is_active` para arquivar/reativar |

Todos exigem autenticação; escritas exigem CSRF. Fichas de terceiros retornam 404, e IDs de itens de outra ficha são rejeitados. A resposta atual é uma lista sem paginação.

Veja [docs/workouts.md](docs/workouts.md) para o contrato com exemplos, explicações dos modelos/transações e roteiro com duas contas.

## Treinos realizados

Use **Iniciar treino** em uma ficha ativa e não vazia. Só pode haver um treino em andamento por pessoa. O início copia nome da ficha, exercícios, ordem, séries e faixa prevista; editar a ficha ou o catálogo depois não modifica a sessão.

Registre carga externa em kg (inclusive **0**, até três casas decimais), repetições e marque **Série concluída** somente quando realizada. Campos vazios são diferentes de zero e séries apenas preenchidas não contam como concluídas. Para halteres, registre o peso de cada halter, sem somar os dois; para barra/anilhas, a carga externa total; para máquina, o valor nominal indicado. Valores anteriores permanecem como registrados, inclusive os que seguiram a antiga orientação de somar halteres. Não há cálculo de volume nem comparação entre equipamentos.

O progresso é salvo automaticamente após uma pausa de 800 ms e também por **Salvar progresso agora**. A tela distingue alterações pendentes, salvando, salvo e falha, preservando os campos para nova tentativa. Recarregar retoma o que foi confirmado pelo servidor. **Finalizar treino** e **Cancelar treino** pedem confirmação. Finalizar salva a edição mais recente e exige ao menos uma série concluída, sem concluir as outras automaticamente. Cancelar preserva o registro salvo como cancelado e descarta alterações locais ainda não salvas, conforme a confirmação; cancelados não aparecem no histórico de concluídos.

O histórico mostra data, duração e detalhes de todas as séries, inclusive as não realizadas. Conflitos entre abas preservam os campos e pedem uma decisão explícita antes de carregar os valores do servidor. Não há suporte offline; alterações ainda não salvas existem somente na página. O início limita a materialização a 2.000 séries por sessão, sem alterar fichas existentes. Consulte [docs/sessions.md](docs/sessions.md) para API, modelos, caminho React → API → banco e roteiro manual.

## Comandos do dia a dia

Com o ambiente em execução:

```powershell
# Verificar a configuração do Compose sem imprimir valores das variáveis
docker compose config --quiet

# Verificar Django e alterações de modelos sem migração correspondente
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run

# Aplicar migrações e inspecionar seu estado
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py showmigrations

# Criar superusuário: solicita e-mail e senha interativamente
docker compose exec backend python manage.py createsuperuser

# Executar os testes com um banco de teste separado
docker compose exec backend python manage.py test

# Verificar TypeScript e gerar frontend/dist
docker compose exec frontend npm run build

# Consultar saúde diretamente e através do proxy do front-end
curl.exe http://localhost:8000/api/health/
curl.exe http://localhost:5173/api/health/

# Consultar os logs (Ctrl+C encerra apenas o acompanhamento)
docker compose logs -f --tail=100
docker compose logs -f --tail=100 backend frontend db
```

No Linux/macOS, use `curl` no lugar de `curl.exe`. Os testes do Django criam e removem **somente o banco de teste**; o usuário local criado pela imagem do PostgreSQL tem a permissão necessária. Não execute a suíte apontando para um banco de produção.

Para parar preservando contêineres e dados, e depois continuar:

```powershell
docker compose stop
docker compose start
```

Para remover os contêineres e a rede, preservando os dados, e depois recriá-los:

```powershell
docker compose down
docker compose up -d
```

O volume `postgres_data` mantém o banco quando os contêineres são parados ou removidos. **Apagar volumes é uma operação diferente e destrutiva:** remove os dados persistidos; não faz parte do procedimento normal. Faça backup antes de qualquer remoção deliberada de volumes. Alterar `POSTGRES_PASSWORD`, `POSTGRES_USER` ou `POSTGRES_DB` no `.env` não reconfigura um banco já inicializado; alterações existentes precisam ser feitas no PostgreSQL, preservando os dados.

O código-fonte usa bind mounts para recarga durante o desenvolvimento. Ao mudar dependências Python, reconstrua o back-end. Ao mudar dependências npm, atualize também o volume de `node_modules`:

```powershell
docker compose build backend frontend
docker compose run --rm --no-deps frontend npm ci
docker compose up -d --build
```

O volume `frontend_node_modules` separa as dependências Linux das dependências instaladas no host. Para regenerar o lock Python após uma alteração deliberada em `requirements.in`, foi usado o utilitário de desenvolvimento `uv 0.13.7`:

```powershell
uv pip compile backend/requirements.in --universal --generate-hashes --python-version 3.13 --output-file backend/requirements.txt
```

Para o npm, use Node 22 e npm 10, execute `npm install` dentro de `frontend/` após alterar `package.json` e versione o lock atualizado. Para instalar a árvore já fixada, use `npm ci`.

## Estrutura

Para instalar dependências diretamente com Python/Node e preparar PostgreSQL isolado em um ambiente remoto, veja [docs/cloud-development.md](docs/cloud-development.md). O guia inclui variáveis novas, migrações, testes, build e os passos oficiais para conectar o repositório ao Codex Cloud. O envio ao GitHub não configura esse ambiente automaticamente; o banco e os segredos do notebook ficam locais.

```text
backend/
  config/          configurações, URLs, saúde e entradas WSGI/ASGI
  accounts/        usuário, admin, serializers, endpoints de sessão e testes
  exercises/       catálogo manual, consulta filtrada, metadados e testes
  workouts/        fichas, sessões, séries, histórico, API privada e testes
  challenges/      grupos privados, convites e conclusões compartilhadas; desafios futuros
frontend/
  src/             navegação, formulários, cliente HTTP e estilos responsivos
  vite.config.ts   proxy local de /api para o Django
docs/
  architecture.md decisões e modelo de dados proposto
  validation.md   verificações executadas e limitações desta entrega
  auth-testing.md roteiro manual de autenticação/nomes e caminho dos dados
  catalog.md      integração do catálogo, comandos e roteiro de revisão
  workouts.md     contrato de fichas, modelos/transações e teste com duas contas
  sessions.md     execução, persistência, concorrência, histórico e teste manual
  groups.md       grupos privados, convites, consentimento e roteiro com três contas
  exercise-demonstrations.md grupos, mídia persistente, atualização e associação no Admin
  cloud-development.md requisitos e comandos para desenvolvimento remoto isolado
compose.yaml       três serviços e volumes de banco, mídia e dependências
.env.example       nomes das variáveis e valores de exemplo
```

`accounts.User`, `exercises.Exercise`, `Workout`, `WorkoutExercise`, `WorkoutSession`, `SessionExercise`, `SessionSet` e os quatro modelos de grupos têm migrações. Workout reaproveita os campos manuais; WorkoutExercise guarda o planejamento; os modelos de sessão guardam execução e cópias históricas. `AUTH_USER_MODEL` já aponta para o usuário por e-mail na primeira migração; `username` não existe. Os grupos de permissões nativos do Django são separados dos grupos privados do produto. Veja [docs/groups.md](docs/groups.md).

## Desenvolvimento, origens e produção

O `.env.example` ativa `DJANGO_DEBUG=true` explicitamente. Sem essa variável, o Django usa `false`. Hosts e origens CSRF têm listas explícitas, sem curingas. O Compose publica as portas somente em `127.0.0.1`; o banco não tem porta publicada para o host.

O navegador chama `/api/` na mesma origem da página. O Vite encaminha as chamadas para `http://backend:8000` na rede Docker, com `changeOrigin=true`. A origem original da página continua no cabeçalho `Origin`, por isso `http://localhost:5173` e `http://127.0.0.1:5173` estão explicitamente na lista CSRF. Não há necessidade de CORS nesse fluxo; `CSRF_TRUSTED_ORIGINS` não habilita CORS. Use sempre o mesmo host ao testar: cookies de `localhost` não são os de `127.0.0.1`.

Esta configuração não está pronta para produção. Antes dessa etapa será necessário:

- Desativar debug, usar chave exclusiva e um gerenciador de segredos; restringir hosts e origens aos domínios reais.
- Definir `APP_PUBLIC_ORIGIN` com a origem HTTPS real da aplicação para links de convite. Não registrar corpos/respostas com tokens; remover o padrão localhost no ambiente de produção. Definir `DJANGO_ALLOW_PENDING_DEMONSTRATIONS=false`.
- Substituir `runserver` e o servidor de desenvolvimento Vite por servidor de aplicação e distribuição dos arquivos de `npm run build`, com proxy de `/api/`.
- Servir página e `/api/` sob a mesma origem HTTPS, preservando cookies e `Origin` no proxy. Com `DJANGO_DEBUG=false`, `SESSION_COOKIE_SECURE` e `CSRF_COOKIE_SECURE` já ficam ativos; ambos os cookies são HttpOnly, host-only e SameSite=Lax. HTTP local exige `DJANGO_DEBUG=true`. Não definir um domínio de cookie amplo nem usar curingas nas origens.
- Configurar redirecionamento HTTPS e HSTS após validar a infraestrutura. Se o proxy terminar TLS, configurar `SECURE_PROXY_SSL_HEADER` somente depois de garantir que ele remove cabeçalhos enviados pelo cliente e escreve os seus próprios; o Django deve reconhecer a requisição como HTTPS. Esse cabeçalho não é confiado automaticamente nesta configuração local.
- Configurar cache compartilhado e limites adequados na borda. Alterar `NUM_PROXIES=0` somente depois de estabelecer a cadeia exata de proxies confiáveis, impedir acesso direto ao back-end e sanitizar `X-Forwarded-For`. O limitador em memória atual não é uma barreira contra força bruta ou DoS.
- Configurar transporte de e-mail real, entregar verificação de e-mail e revisar políticas de abuso, logs e retenção de sessões antes de abrir o cadastro ao público. Agendar `python manage.py clearsessions` para remover sessões expiradas do banco.
- Usar credencial de banco com privilégios mínimos, backups testados, migrações controladas e estratégia de arquivos estáticos do admin (`collectstatic`).
- Executar `python manage.py check --deploy` com as configurações reais e tratar os avisos.

A interface é responsiva, mas o acesso por um celular físico na rede local exige configurar conscientemente a publicação das portas, o firewall e as listas de hosts/origens para o endereço da máquina. Ainda não há instalação PWA, service worker nem funcionamento offline.

O modelo proposto e a ordem das próximas etapas estão em [docs/architecture.md](docs/architecture.md). Os resultados efetivamente obtidos nesta máquina estão em [docs/validation.md](docs/validation.md).
