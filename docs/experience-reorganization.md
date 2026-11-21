# Reorganização da experiência

## Branches e ordem de revisão

Em 15/11/2026, os PRs [#5](https://github.com/GustavoTc-Web/App-GymTc/pull/5) e [#6](https://github.com/GustavoTc-Web/App-GymTc/pull/6) continuam abertos. Base inspecionada: `feat/private-friend-groups`, commit `62cfde7`, sem alterações locais rastreadas. Não foram fornecidos os quatro prints mencionados: o anexo continha apenas o pedido em texto. A reorganização segue os requisitos escritos e a paleta existente.

As entregas têm branches e PRs separados, sem merge/deploy:

1. `feat/profile-and-security`, [PR #7](https://github.com/GustavoTc-Web/App-GymTc/pull/7), commit `92a12f3`, baseada em `feat/private-friend-groups`: perfil e segurança.
2. `feat/workouts-and-progress`, [PR #8](https://github.com/GustavoTc-Web/App-GymTc/pull/8), commit `2bb40c3`, baseada na primeira: fichas e progresso.
3. `feat/groups-navigation`, baseada na segunda: navegação de grupos, em PR próprio.

Cada PR deve mostrar apenas sua entrega contra a branch anterior. Revisar #5 → #6 → perfil → fichas/progresso → grupos. Ajustar a base dos PRs quando o anterior for integrado, sem force push ou reescrita nesta tarefa.

## Entrega 1 — perfil e segurança

O cabeçalho usa avatar/iniciais e nome, com links Meu perfil/Segurança e Sair. O perfil reutiliza `first_name` (150 caracteres) por `NameEditor.tsx`; e-mail fica somente para leitura. Meus treinos deixa de mostrar o editor de nome. Não foram adicionados outros dados pessoais.

`User.photo` é opcional, adicionado por `accounts/0002_user_photo`. Contas antigas recebem campo vazio; nome, e-mail, senha, IDs e sessões não mudam. A única dependência nova é **Pillow 13.0.0**, com hashes no lock, para verificar/decodificar imagens reais. Versão e wheel Python 3.13 conferidos no [PyPI oficial](https://pypi.org/project/pillow/13.0.0/); a [documentação Pillow](https://pillow.readthedocs.io/en/stable/reference/Image.html) explica verificação e limites de descompressão.

São aceitos JPEG/PNG/WebP de até 3 MB, 4096 × 4096 e um frame. O backend verifica conteúdo real, decodifica, corrige orientação e regrava em JPEG de até 512 × 512 sem metadados originais. SVG/GIF, animação, conteúdo falso, dimensões excessivas e campos extras são rejeitados. O nome do arquivo é UUID, nunca o nome original. O caminho `avatars/` usa **o mesmo MEDIA_ROOT e volume persistente exercise_media**; não há cópia para o Git/frontend nem alias público de `/media/`.

Upload/substituição e remoção exigem sessão e CSRF. O alvo é sempre a pessoa autenticada, sem ID selecionável. `photo_url` aparece nos dados básicos da conta; a rota autentica novamente e só entrega a versão atual do próprio usuário, com no-store/nosniff. Outro usuário não consegue abrir a URL. Substituir/remover desvincula no banco transacionalmente e limpa o arquivo antigo após commit. Se a limpeza de disco falhar, o arquivo órfão continua inacessível pela API e um aviso genérico é registrado; não há limpeza indiscriminada de mídia.

### Senhas e sessões

Troca autenticada usa `PasswordChangeForm`: exige senha atual, nova senha/confirmação e os validadores do Django. `update_session_auth_hash` mantém a sessão atual e renova sua chave; as outras sessões dessa conta são invalidadas pelo hash ao próximo acesso. Redefinição usa `PasswordResetForm`, `default_token_generator` e `SetPasswordForm`, conforme os [mecanismos nativos do Django 5.2](https://docs.djangoproject.com/en/5.2/topics/auth/default/).

O link expira em **uma hora**. Não há tabela de token puro nem token nas respostas comuns da API. UID/token ficam no fragmento `/#/redefinir-senha/<uid>/<token>`, enviado à confirmação somente no corpo JSON. O backend bloqueia a linha do usuário antes de conferir e salvar, tornando duas confirmações concorrentes de uso único. Mudar senha, redefinir ou um login posterior à geração invalidam o token pelo mecanismo nativo. Não há login automático após redefinir; a sessão do navegador usado na redefinição é encerrada, e as demais sessões independentes da conta ficam inválidas pelo hash na próxima consulta. Recuperação não modifica nome/foto/e-mail.

E-mail existente, inexistente, inativo ou conta sem senha utilizável recebem a mesma resposta genérica. Formato de e-mail inválido retorna validação. Há limites DRF de 5 pedidos de redefinição/hora por IP, 10 confirmações/hora por IP, 10 trocas/hora por usuário e 30 alterações de foto/hora por usuário. São aproximados, por processo/cache local; antes de abrir ao público, usar limites na infraestrutura/cache compartilhado e revisar diferenças de tempo do envio síncrono que podem facilitar enumeração. Não registrar corpos, cookies ou links na infraestrutura.

No Compose local, **o backend de console imprime o e-mail e o link nos logs; não envia e-mail real**. Essa saída é intencional somente no desenvolvimento e deve permanecer privada. `APP_PUBLIC_ORIGIN` gera os links, sem usar Host recebido. Fora do Compose, o padrão com DEBUG=false é SMTP, que requer transporte configurado; nunca deixar console em produção. Verificação de e-mail ainda não foi implementada.

### Endpoints

Todos sob `/api/auth/`. Escritas exigem CSRF, inclusive pedidos/confirmações anônimos.

| Método / caminho | Dados |
| --- | --- |
| PATCH `me/` | Nome existente: `{first_name}` |
| POST `photo/` | Multipart `photo`; o [editor de enquadramento](profile-photo-framing.md) acrescenta `crop_x`, `crop_y`, `crop_size` juntos |
| DELETE `photo/` | Corpo vazio ou `{}`; remove somente a própria foto |
| GET `photo/<version>/` | Arquivo atual privado; sem seleção de usuário |
| POST `password/change/` | `{current_password, new_password, new_password_confirmation}` |
| POST `password/reset/` | `{email}`; resposta genérica |
| POST `password/reset/confirm/` | `{uid, token, new_password, new_password_confirmation}` |

`Account.tsx` contém menu/perfil/formulários. `api.ts` renova CSRF antes da escrita e usa cookies na mesma origem. `accounts/profile_views.py` e `photos.py` validam/guardam/entregam a foto; `security_views.py` usa formulários/tokens do Django. `serializers.py` retorna o nome existente e a URL privada; o cabeçalho e o perfil atualizam após a resposta.

### Atualizar no notebook

Preserve `.env`, banco e volumes. Na raiz, com Docker Desktop aberto:

```powershell
git fetch origin
git switch feat/profile-and-security
git pull --ff-only
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py migrate --check
```

O rebuild do backend é necessário para instalar Pillow. O Compose já fornece os padrões abaixo; podem ser acrescentados ao `.env` existente sem sobrescrever credenciais:

```dotenv
APP_PUBLIC_ORIGIN=http://localhost:5173
DJANGO_EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DJANGO_DEFAULT_FROM_EMAIL=GymTC <no-reply@localhost>
```

### Envio por SMTP

O Compose usa console por padrão. Para testar com uma caixa real, configure um provedor SMTP e preencha o `.env` na raiz com os dados dele. Mantenha as credenciais nesse arquivo ignorado pelo Git. O Compose repassa essas variáveis apenas ao backend.

| Variável | Valor esperado |
| --- | --- |
| `DJANGO_EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` para enviar; `django.core.mail.backends.console.EmailBackend` para capturar no console |
| `DJANGO_EMAIL_HOST` | Servidor do provedor, como `smtp.example.test` |
| `DJANGO_EMAIL_PORT` | Porta do provedor, geralmente 587 para STARTTLS ou 465 para SSL implícito |
| `DJANGO_EMAIL_USE_TLS` | `true` para STARTTLS; `false` para SSL implícito |
| `DJANGO_EMAIL_USE_SSL` | `true` para SSL implícito; `false` para STARTTLS. Só uma opção de criptografia pode estar ativa |
| `DJANGO_EMAIL_HOST_USER` e `DJANGO_EMAIL_HOST_PASSWORD` | Conta SMTP e senha de aplicativo ou credencial fornecida pelo provedor |
| `DJANGO_DEFAULT_FROM_EMAIL` | Remetente autorizado pelo provedor, como `"Iron Book <conta@example.test>"` |
| `APP_PUBLIC_ORIGIN` | Origem do frontend que o destinatário consegue abrir, incluindo porta se necessária |

Recrie o backend com `docker compose up -d backend` após salvar o `.env`. Se estiver usando o ambiente Android, use `docker compose -f compose.yaml -f compose.android-dev.yaml up -d backend` com `IRON_BOOK_WIFI_IP` definido. A configuração Android monta a origem Wi-Fi a partir desse IP. Para teste no celular, confirme que ele consegue abrir o endereço do frontend na mesma rede antes de pedir a recuperação. `localhost` aponta para o próprio dispositivo. Fora do desenvolvimento, use a origem HTTPS pública. A entrega em uma caixa real depende de configurar o provedor e o remetente.

### Roteiro manual da entrega 1

1. Use **conta de teste** em `http://localhost:5173`. Abra o menu por clique/teclado, Meu perfil, edite nome e confira cabeçalho/saudação após recarregar. E-mail não pode ser editado; Meus treinos não contém Editar nome.
2. Envie JPEG/PNG/WebP de teste, recarregue e confira a foto. Substitua e remova; iniciais retornam. Outro usuário/aba anônima não deve acessar a URL da foto. Tente texto renomeado para `.jpg`, GIF e arquivo acima de 3 MB: erro sem substituir a foto válida. Não use fotos/dados pessoais para validar.
3. Segurança: em conta de teste, senha atual errada e confirmação diferente devem falhar; troca válida mantém esta sessão. Outro perfil de navegador ou janela anônima, com sessão independente dessa mesma conta, deve pedir login no próximo acesso. Não altere a senha da conta principal para testar.
4. Em login, Esqueci minha senha. Peça para a conta de teste. Localize o e-mail com `docker compose logs --since=5m backend`, copie o link privadamente e redefina. E-mail inexistente deve ter a mesma resposta. Reutilizar o link falha; validade e concorrência são cobertas nos testes. Nada foi enviado a um servidor de e-mail real.
5. Confira Tab/Shift+Tab, Escape no menu, labels, foco visível dos controles, títulos sem contorno grande e largura de celular. Fotografias/senhas e envio completo no navegador ainda precisam desse roteiro; os testes automatizados usam dados isolados.

Para verificar sem usar o banco normal:

```powershell
docker compose exec -T backend python manage.py test --verbosity 1
docker compose exec -T frontend node --experimental-strip-types tests/account.mjs
docker compose exec -T frontend npm run build
```

## Entrega 2 — fichas e progresso

Base: `feat/profile-and-security/92a12f3`, dependente do PR #7 ainda aberto (e, por ele, #6/#5). Sem migração ou dependência adicional nesta entrega. O build e o migrate continuam usando os comandos acima, trocando a branch por `feat/workouts-and-progress`.

Meus treinos tem navegação **Fichas / Progresso**. Fichas usa título/filtro/ação principal alinhados, cartões resumidos e detalhes/editor próprios. Ativos/Arquivados, prescrição, ordenação, seleção do catálogo e demonstrações permanecem. **Treino em andamento → Continuar treino** abre o registro em sua visualização. Fichas/editor e SessionRunner permanecem montados, ocultos, durante a navegação interna e para Exercícios/Grupos/Perfil: campos e autosalvamento não são recriados. Fechar/recarregar formulário alterado usa beforeunload; Cancelar pede confirmação para descartar. Perda/expiração de sessão ainda exige entrar novamente; não há armazenamento de rascunhos offline.

**Arquivar** preserva ficha/itens para reativar. **Excluir ficha**, em Mais ações, pede confirmação com o nome e é definitivo somente para planejamento. O backend filtra o proprietário e exige CSRF. A transação bloqueia **usuário → ficha**, como start_session, e recusa com 409/workout_in_progress quando existe sessão em andamento vinculada. A interface oferece Continuar treino. Se excluir vencer uma corrida, o início recebe 404; se iniciar vencer, excluir recebe 409. Não se cria sessão em andamento órfã. Não há exclusão pela lista pública de exercícios.

Os relacionamentos existentes são preservados: WorkoutExercise.workout usa CASCADE para itens planejados; **WorkoutSession.source_workout usa SET_NULL**. Excluir ficha não altera nome/snapshot da sessão, séries, cargas, progresso ou GroupActivity (que aponta para sessão). Falha de banco desfaz exclusão dos itens e mudança da referência na mesma transação. Nenhuma exclusão foi realizada no banco normal para validar.

### Progresso e contrato paginado

**Por exercício** seleciona apenas origens com séries realizadas em sessões próprias concluídas. Valores são IDs, com nome atual/equipamento/ID na opção; nomes iguais não se misturam e renomear não perde a relação. Origem inativa continua consultável. Cada resultado representa **uma ocorrência do exercício na sessão**, por data de conclusão e posição; repetições do mesmo exercício continuam separadas, com posições originais de séries. Somente sets.completed=true entram. Em andamento/canceladas ou séries apenas preenchidas ficam fora.

Quando a origem é removida, SET_NULL impede recuperar o antigo ID com segurança. A opção **Sem origem — registros individuais** consulta essas ocorrências separadamente com os nomes históricos; não tenta agrupá-las por nome ou deduzir se eram o mesmo exercício. Nenhum valor é convertido, somado, comparado ou usado para sugestão. Último treino durante execução permanece intacto.

**Sessões** mostra 20 resumos por página, da conclusão mais recente. Detalhes são buscados somente ao abrir; o compartilhamento explícito continua nesses detalhes e logo após concluir. O endpoint existente **GET /api/workouts/sessions/** passou de array para `{count, next, previous, results}` e aceita `?page=2`; o cliente React e os quatro testes do contrato antigo foram atualizados juntos. POST de início permanece igual. Nenhum endpoint paralelo de histórico sem paginação foi criado.

| Método / endpoint | Contrato |
| --- | --- |
| DELETE `/api/workouts/<id>/` | `{}` ou vazio, somente própria ficha, CSRF; 409 se houver sessão vinculada em andamento |
| GET `/api/workouts/progress/origins/` | `{origins: [{id, name, equipment_label, is_active}], has_removed_origins}`; somente histórico próprio elegível |
| GET `/api/workouts/progress/exercises/?origin=<id ou removed>&page=1` | 20 ocorrências por página, com data, nome histórico, posição e somente séries realizadas |
| GET `/api/workouts/sessions/?page=1` | Resumos de sessões concluídas, 20 por página; sem carregar séries |

As consultas são autenticadas e somente leitura; conhecer um ID de origem não libera histórico de outra pessoa. Na página de progresso por exercício, count + ocorrências com session via JOIN + séries via prefetch usam **5 consultas incluindo 2 de autenticação**, sem uma por ocorrência. Resumos de sessões usam **4 incluindo autenticação**. O banco continua fonte dos dados realizados.

`Training.tsx` separa visualizações e preserva os componentes; `Workouts.tsx` lista/abre detalhes/editor e confirma ações; `WorkoutEditor.tsx` mantém os campos e o catálogo aprovado. `Progress.tsx` controla seleção/páginas/detalhes; `api.ts` monta as URLs relativas e CSRF. `workouts/views.py` faz a exclusão transacional; `progress_views.py` filtra dono/estado/séries; `session_views.py` pagina os resumos. Os modelos e migrações existentes não mudam.

### Roteiro manual da entrega 2

1. Em conta de teste, veja Ativos/Arquivados, abra detalhes e edite uma ficha. Altere campos, visite Progresso/Exercícios/Perfil e volte: o formulário deve permanecer. Cancele com confirmação ou salve. A lista não deve mostrar catálogo/histórico completos.
2. Inicie uma ficha de teste, registre uma série e espere Salvo. Volte às fichas: Continuar treino deve retomar campos/salvamento. Excluir essa ficha via API deve retornar 409; a interface mostra explicação/retomada. Não exclua sua ficha real para validar.
3. Conclua e compartilhe explicitamente essa sessão num grupo de teste. Exclua **somente a ficha de teste** após confirmar o nome. Sessão/séries/progresso e publicação devem permanecer; source_workout fica nulo. Arquivar outra ficha deve permitir reativá-la, ao contrário de excluir.
4. Progresso → Por exercício: escolha pelo ID; somente séries realizadas em concluídos, por data. Compare variações com nomes iguais e IDs distintos em dados de teste. Origens removidas usam a opção separada, sem mistura por nome. Não altere seu catálogo normal para validar esse caso; os testes isolados o cobrem.
5. Sessões: avance páginas e abra detalhes sob demanda. Outra conta não consegue consultar/excluir sua ficha nem ver seu progresso. DELETE sem CSRF falha. Confira desktop/400px, Tab, demonstração e retorno de foco; recarregar formulário alterado deve avisar.

```powershell
docker compose exec -T backend python manage.py test workouts --verbosity 1
docker compose exec -T frontend node --experimental-strip-types tests/progress.mjs
docker compose exec -T frontend npm run build
```

## Entrega 3 — navegação de grupos

Base: `feat/workouts-and-progress/2bb40c3`, PR #8, dependente de #7/#6/#5. Organização da interface e documentação, sem migração ou dependência nova. A revisão integrada também cobre um PNG com checksum inválido: o SyntaxError/EOFError do decodificador agora vira erro de validação 400, sem trocar a foto; correção pequena da entrega 1, em commit separado. Contratos/permissões dos grupos permanecem.

A listagem alinha **Grupos / Criar grupo** e usa cartões compactos com nome, descrição resumida e Abrir grupo. A descrição completa está no detalhe. Ao abrir, **nome e descrição do grupo** são o cabeçalho principal; não há título genérico Grupos repetido acima. A navegação interna separa:

- **Atividades**, inicial: conclusões compartilhadas e paginação existente, sem controles de edição/convites entre as publicações.
- **Membros**: participantes/identificação do responsável e remoção conforme permissão.
- **Configurações**: edição do grupo e convites somente para o responsável. Convites ativos primeiro, expirados/revogados em **Convites anteriores**, recolhido. Saída/encerramento ficam em área separada e mantêm confirmação/explicação sobre responsável com outros membros. O membro comum encontra apenas suas ações de participação nessa área.

Criar e Editar grupo abrem formulário próprio, com Salvar/Cancelar, campos preservados em erro e bloqueio de duplicação. Cancelar alterações pede confirmação; edição alterada avisa ao recarregar. Textos repetitivos foram reduzidos; avisos de saída, perda de acesso e convites ficam próximos da ação. Mudar a área interna não gera convites nem compartilha dados. Apenas a área ativa busca seus dados: atividades nas páginas de Atividades, convites nas Configurações do responsável, evitando chamadas de convites em cada paginação de atividades.

O fluxo de convite foi preservado integralmente. Nenhuma atividade antiga é publicada; consentimento, retirada, paginação e privacidade permanecem no backend original. A atualização de perfil no App também confere se a conta ainda é a mesma antes de aplicar resposta assíncrona, evitando restaurar usuário após logout. Não foram alterados catálogo, agrupamento de exercícios, filtros, demonstrações ou SessionRunner; o CSS novo usa seletores próprios de grupos.

### Atualizar a sequência completa

Para testar as três entregas juntas, use a última branch, que contém as anteriores. Preserve `.env`/volumes e alterações locais:

```powershell
git fetch origin
git switch feat/groups-navigation
git pull --ff-only
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py migrate --check
docker compose exec -T frontend npm run build
```

A única migração nova nesta sequência é accounts/0002 (mais as anteriores pendentes, se sua instalação ainda não as tiver). Não gere migrações adicionais nem remova volumes. Para revisar entregas isoladamente, use a branch do PR correspondente; a nova coluna de foto exige migração antes de usar as telas de conta.

### Roteiro manual da entrega 3

1. Com responsável e membro em contas de teste, abra Grupos. Confira cartões/título/ação principal e descrição completa no detalhe. Ao abrir, Atividades deve ser selecionada, sem formulário ou convites no meio da lista.
2. Membros mostra apenas participantes e ações permitidas. Em Configurações, responsável pode abrir Editar grupo; o formulário deve ocupar visualização própria. Altere e cancele com confirmação ou salve; erro de conexão deve manter campos.
3. Em grupo de teste, gere/copie convite e depois revogue. Ativos ficam primeiro; anteriores, recolhidos. Membro comum não vê edição/convites/encerramento e a API continua negando essas operações. Não gere/revogue convites do grupo real só para validar.
4. Confira atividades paginadas/compartilhamento explícito e cancelamento das confirmações de sair/remover/encerrar. Não confirme ações destrutivas em dados reais.
5. Repita em desktop e emulação 400 × 800, Tab/Shift+Tab e Escape. No catálogo, filtre um exercício com GIF já cadastrado: Ver execução deve abrir o modal, reproduzir/parar, manter Animação parada e fechar com Escape devolvendo o foco. Sem mídia, o botão continua visível/desabilitado. Nada deve ser adicionado à ficha por abrir demonstração.

Validação automatizada da interface/cliente, sem banco normal:

```powershell
docker compose exec -T backend python manage.py test challenges --verbosity 1
docker compose exec -T frontend node --experimental-strip-types tests/groups.mjs
docker compose exec -T frontend node --experimental-strip-types tests/account.mjs
docker compose exec -T frontend node --experimental-strip-types tests/progress.mjs
docker compose exec -T frontend node --experimental-strip-types tests/demonstrations.mjs
docker compose exec -T frontend npm run build
```

A revisão nativa do Edge confirmou desktop e emulação 400 × 800, áreas do grupo, edição sem salvar, foco do campo por Tab, catálogo/busca/agrupamento e GIF existente no modal com reproduzir/parar/Escape/retorno visível de foco. Não houve edição de registros reais. Troca/reset de senha, upload de foto e exclusão de ficha foram testados na API isolada, não executados na conta real pelo navegador. Vídeo no browser e celular físico permanecem sem validação nesta etapa.

Os resultados reais, incluindo limites da revisão visual, estão em [validation.md](validation.md). Localhost continua sem acesso dos amigos pela internet; não houve deploy.
