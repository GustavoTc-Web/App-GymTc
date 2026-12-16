# Arquitetura e próximas etapas

## Limites desta entrega

Um único repositório contém React/TypeScript/Vite, um monólito Django modular com DRF e um PostgreSQL. O Compose é o ambiente de desenvolvimento. Não há microsserviços, fila, cache externo, framework de componentes, cliente HTTP adicional nem biblioteca de autenticação extra.

Fluxo atual:

```text
Navegador → localhost:5173 (Vite)
                     └─ /api/ → backend:8000 (Django/DRF) → db:5432 (PostgreSQL)
```

O navegador usa URL relativa. Os nomes `backend` e `db` são resolvidos pelos serviços na rede do Compose, não pelo navegador. O banco não é publicado no host. Hosts Django, origens CSRF e hosts Vite estão configurados explicitamente; o proxy mantém a comunicação HTTP na mesma origem para o navegador.

## Módulos

| Módulo | Responsabilidade | Implementado agora |
| --- | --- | --- |
| `accounts` | Identidade, usuários e autenticação web | Usuário existente, admin, endpoints de sessão, serializers e testes |
| `exercises` | Catálogo e demonstrações atuais | Grupos visuais via metadados, mídia opcional no Admin, volume persistente e entrega autenticada sob demanda |
| `workouts` | Rotina semanal, fichas, execução e histórico privados | Workout, WorkoutExercise, WeeklyRoutine, WeeklyRoutineDay, WorkoutSession, SessionExercise, SessionSet |
| `challenges` | Grupos privados e futuros desafios | PrivateGroup, GroupMembership, GroupInvite e GroupActivity; sessão/CSRF, convites e consentimento explícito |

`config` contém configurações, rotas e saúde; não é uma camada genérica de negócio. As regras futuras devem ficar próximas de seus modelos e endpoints, extraindo funções quando houver uma necessidade concreta. Relações com usuários usarão `settings.AUTH_USER_MODEL`.

O usuário estende `AbstractUser`, remove `username` e usa `email` obrigatório e único como `USERNAME_FIELD`. O endereço inteiro é normalizado para minúsculas, uma decisão explícita deste produto. Há unicidade normal do campo e uma restrição de banco com `Lower(email)`, que também impede duplicatas de caixa diferente por caminhos que ignorem `save()`. O serializer reutiliza a normalização do manager; a restrição do banco protege cadastros concorrentes. O modelo, o manager e a migração inicial foram preservados. As senhas usam os mecanismos de hash e validação do Django; não se armazena senha em texto. A sessão do admin também funciona com e-mail.

Views DRF exigem autenticação por padrão. Saúde, CSRF, cadastro e login são exceções públicas explícitas. A saúde aceita leitura e retorna apenas um estado, sem versão, credencial, endereço de banco ou mensagem interna de erro. Ela executa `SELECT 1`; não verifica se todas as migrações foram aplicadas e não aparece na tela do produto.

## Autenticação por sessão implementada

Não foram acrescentadas dependências, tabelas ou migrações. As sessões usam `django_session`, cuja migração já fazia parte da estrutura. Os endpoints estão em `accounts/views.py`, validações e campos permitidos em `accounts/serializers.py`, rotas em `accounts/urls.py` e testes reais de CSRF em `accounts/test_auth.py`.

Uma requisição de login percorre estes passos:

1. O React busca `GET /api/auth/csrf/`, usando a origem atual e cookies do navegador. O Django define um cookie CSRF HttpOnly e devolve um token mascarado em JSON, com resposta sem cache.
2. O React envia e-mail e senha por `POST /api/auth/login/`, com `X-CSRFToken` e o cookie correspondente. O Vite encaminha `/api/` ao Django e reescreve o host do destino; a origem da página precisa constar em `CSRF_TRUSTED_ORIGINS`.
3. `csrf_protect` aplicado ao método `dispatch` da view valida CSRF e origem antes do processamento DRF, inclusive para anônimos. Apenas configurar `SessionAuthentication` não protegeria o login e o cadastro anônimos, conforme a [documentação de autenticação do DRF](https://www.django-rest-framework.org/api-guide/authentication/#sessionauthentication). Não se aplica `csrf_protect` somente sobre a função já isenta criada por `as_view()`.
4. O DRF limita tentativas e valida os campos. `authenticate` consulta o usuário pelo e-mail normalizado e verifica o hash com o backend do Django. E-mail desconhecido, senha incorreta e conta inativa têm a mesma resposta.
5. `django.contrib.auth.login` renova a chave de sessão e o segredo CSRF. `SessionMiddleware` persiste a sessão no PostgreSQL e envia `sessionid` HttpOnly, SameSite=Lax, restrito ao host. O JSON contém somente `id`, `email` e `first_name`.
6. Nas leituras seguintes, o navegador envia o cookie automaticamente; `AuthenticationMiddleware` e `SessionAuthentication` recuperam o usuário. `IsAuthenticated` protege `/api/auth/me/`. A navegação React não substitui essa permissão.
7. `POST /api/auth/logout/` exige sessão e CSRF. `logout` chama o mecanismo de limpeza de sessão do Django: a sessão anterior deixa de existir no servidor e seu cookie não pode ser reutilizado para entrar.

O cadastro recebe somente nome de exibição (`first_name`), e-mail, senha e confirmação. Rejeita campos extras, valida confirmação e executa `validate_password` com o usuário candidato, incluindo a comparação da senha com o e-mail e o nome. `create_user` aplica `set_password` e recebe flags administrativas explicitamente falsas. Não inicia sessão: o front-end mostra confirmação e leva ao login.

O token CSRF é uma confirmação de segurança, não uma credencial de autenticação. Ele fica apenas em memória durante a escrita. Não há JWT, token de autenticação, armazenamento de credenciais em localStorage/sessionStorage ou leitura de cookies pelo JavaScript. O front-end busca o token antes de cada POST ou PATCH para acompanhar sua rotação. Requisições usam URL relativa, `credentials: same-origin`, `mode: same-origin` e `cache: no-store`.

As respostas de autenticação não são armazenadas em cache. Erros CSRF têm JSON genérico em português; `config/exceptions.py` fornece códigos para sessão ausente e limitação de tentativas, e resposta genérica para falhas internas, sem registrar corpo ou texto da exceção. Senhas são marcadas como sensíveis para os relatórios do Django. A infraestrutura também deverá evitar logs de corpos, cookies e cabeçalhos CSRF.

A sessão comum tem duração de oito horas e não é renovada por simples consultas. Com `remember_me`, o Django define 30 dias e renova o cookie e o registro de sessão durante o uso autenticado, no máximo uma vez por hora. Veja [Acesso e sessão](acesso-e-sessao.md). No React, a tela espera a primeira consulta de sessão e mantém um erro recuperável se a rede falhar. Em uma sessão autenticada, nova checagem acontece no retorno à aba e a cada minuto em primeiro plano. Uma resposta `403 / not_authenticated` leva ao login; `403 / csrf_failed` é um erro de segurança distinto. Respostas antigas de verificação são descartadas após login/logout para evitar restaurar um estado de navegação desatualizado.

O roteamento por hash atende cadastro, login e as páginas autenticadas **Meus treinos** e **Exercícios**, sem dependência de router. **Meus treinos** permite criar/consultar/editar/arquivar/reativar fichas pessoais. **Exercícios** consulta somente o catálogo real da API, também reutilizado no editor de fichas.

## Catálogo de exercícios implementado

Foram preservados o modelo `Exercise`, seu Admin, `ExerciseSerializer` e a migração inicial construídos manualmente. O serializer continua retornando `id`, `name`, os códigos `muscle_group`/`equipment` e os rótulos `muscle_group_label`/`equipment_label`. A consulta aos dados existentes confirmou uma lista JSON sem paginação; esse contrato foi mantido.

`ExerciseListView.get_queryset()` parte sempre de `is_active=True`. Aplica `search` por `name__icontains` e filtros exatos pelos códigos de grupo/equipamento, combinados com AND. Valores de classificação inválidos retornam 400. O `ListAPIView` recebe o queryset já filtrado antes de qualquer etapa de paginação; um teste com paginação temporária de um item confirma essa ordem. Nenhuma paginação foi ativada na API atual.

`ExerciseMetadataView` responde em `/api/exercises/metadata/` e deriva pares `value`/`label` diretamente das escolhas do modelo. Tanto metadados quanto listagem exigem sessão autenticada, sem exigir `is_staff`; ambos recusam escrita. Os exercícios continuam sendo mantidos no Admin.

`ExerciseCatalog.tsx` controla os campos do formulário e os critérios aplicados. Ao pressionar Buscar, `api.ts` codifica os critérios com `URLSearchParams` e faz GET relativo por `/api/`, usando o mesmo proxy e cookies da autenticação. Os rótulos exibidos vêm exclusivamente da API. Limpar restaura critérios vazios; requisições obsoletas são canceladas/ignoradas. Não há filtro local de uma página parcial nem dados simulados. Estados vazio, sem resultado, carregamento e erro são distintos; uma sessão expirada usa o mesmo fluxo de retorno ao login.

O cliente HTTP existente usa caminhos relativos sob `/api/`, preservando `/api/auth/` nos métodos de sessão e CSRF. Os métodos de fichas reutilizam a mesma rotina de escrita com token CSRF novo. Não foram acrescentadas dependências ou rotinas de preenchimento de dados. A paleta atual foi mantida.

### Bloqueio antigo resolvido

Na entrega anterior, `models.Models` e `DataTimeField` no rascunho impediam importar workouts. O autor corrigiu esses erros e autorizou completar o módulo. A entrega atual executa verificações e testes com **todos** os aplicativos instalados. Não existe exclusão de módulos na configuração ou nos comandos atuais. Os resultados limitados da etapa anterior permanecem apenas como histórico em `validation.md`.

## Fichas planejadas implementadas

`Workout` mantém proprietário, nome de até 100 caracteres, descrição opcional, situação e datas do modelo manual. A API limita a descrição a 5.000 caracteres, também no formulário; o campo TextField existente foi preservado. O nome é aparado e não pode ser vazio/só espaços. `WorkoutExercise` relaciona ficha e exercício, posição, séries e repetições mínimas/máximas. Os inteiros ficam entre 1 e 2.147.483.647; o máximo não pode ser menor que o mínimo. É permitido salvar ficha vazia e repetir um exercício em posições distintas.

Validadores do modelo, serializers e restrições CHECK no PostgreSQL protegem os valores. `ForeignKey(PROTECT)` impede apagar pelo ORM um exercício usado em fichas; a manutenção deve desativá-lo. A leitura dos itens não filtra exercícios inativos: retorna `exercise.is_active=false`, exibido com aviso. Um item existente pode permanecer e receber nova prescrição/posição, mas não se permite criar outra inclusão do exercício inativo nem trocar para outro inativo.

As escritas usam `transaction.atomic()` nas views. Atualização e arquivamento bloqueiam a ficha com `select_for_update()` e verificam o proprietário antes de validar. Os exercícios recebidos são buscados e bloqueados em conjunto, ordenados por ID, até o fim do salvamento; a desativação pelo Admin não passa entre validação e inclusão. O serializer valida todos os IDs antes de escrever, remove somente itens omitidos e mantém os IDs dos itens recebidos. A unicidade `(workout, position)` é **DEFERRABLE INITIALLY DEFERRED**: o PostgreSQL confere o resultado ao concluir a transação, permitindo trocar duas posições sem colisão intermediária. Isso depende do PostgreSQL definido para o projeto, não de SQLite. Erros desfazem pai, remoções e alterações de itens juntos.

O proprietário é sempre `request.user` na criação. Os payloads rejeitam campos extras; não se pode trocar owner, escrever no catálogo ou fornecer um ID global de item como alvo. Todas as buscas por ficha começam por `owner=request.user`; terceiros recebem 404. Itens recebidos precisam pertencer à própria ficha, mesmo que a outra ficha seja do mesmo usuário. Não existe API independente de escrita de itens nem DELETE de ficha. PATCH altera exclusivamente `is_active`; PUT salva nome/descrição e a lista completa de itens, inclusive vazia. Arquivar preserva os itens; editar uma ficha arquivada não a reativa.

Leituras usam `prefetch_related` dos itens com `select_related("exercise")`, carregando as fichas e seus exercícios em duas consultas de dados. Sessão/CSRF e respostas sem cache seguem o fluxo existente. Os testes incluem login real entre módulos, isolamento de dois usuários, CSRF real, restrições de banco, troca de posições e falhas de gravação com rollback. Transações serializam escritas concorrentes, mas não mesclam edições de duas abas: a última gravação completa prevalece. Não há controle de revisão nesta etapa.

`WeeklyRoutine` tem um proprietário único. `WeeklyRoutineDay` vincula um dia ISO (1–7) a uma ficha própria, com unicidade por rotina e dia. A ausência de vínculo representa descanso. A API grava a semana em uma transação, com bloqueio do usuário e das fichas vinculadas. O React usa as fichas já carregadas e o mesmo início de sessão, inclusive para dias diferentes do atual. [Contrato e roteiro da rotina semanal](weekly-routine.md)

No React, `Workouts.tsx` lista fichas e controla abertura, arquivamento e reativação. `WorkoutEditor.tsx` preserva o rascunho durante erros, usa IDs existentes e envia posições conforme a ordem visual. O catálogo existente recebe uma função de seleção no editor; opções e filtros continuam vindo da API. Os formulários de ficha e de busca são separados, sem forms aninhados. O contrato e o roteiro com duas contas estão em `workouts.md`.

## Referência histórica durante a sessão

A consulta somente de leitura `/api/workouts/sessions/{id}/last-performance/` reutiliza as origens já presentes em `SessionExercise`, sem novas tabelas/migrações. A view limita a sessão ao proprietário e `performance.py` seleciona em lote, por origem, a sessão concluída mais recente com alguma série realizada, encerrada até o início da sessão consultada. Exclui explicitamente a própria sessão. Usa até quatro consultas de dados com subconsulta correlacionada e prefetch, independentemente da quantidade de exercícios. O teste confirma seis consultas incluindo autenticação tanto para 1 quanto para 13 exercícios.

O serializer acrescenta o ID somente de leitura `source_exercise`; origem nula não é reconstruída pelo nome. Repetições da mesma origem na ficha compartilham a referência; ocorrências anteriores permanecem separadas pelas posições, somente com séries realizadas. Cargas decimais, snapshots e mídias não são alterados. `LastPerformance.tsx` e seu hook mantêm referência/erro separados dos campos e da fila de salvamento de `SessionRunner.tsx`, preservando registro e demonstrações. O contrato, dependências dos PRs e roteiro estão em [last-performance.md](last-performance.md).

## Nome de exibição

O nome reaproveita `accounts.User.first_name`, herdado de `AbstractUser` e presente na primeira migração com `max_length=150`. Não se criou um campo `display_name` duplicado, não se alterou o esquema e não houve preenchimento a partir do e-mail. O banco e o modelo continuam admitindo nomes vazios para preservar contas antigas e a criação administrativa de usuários; o cadastro público e a edição exigem um nome não vazio.

`RegisterSerializer` e `UpdateNameSerializer` declaram `CharField` com o limite obtido dos metadados do modelo. Esse campo remove espaços externos e rejeita vazio/só espaços; não há expressão regular ASCII ou separação obrigatória entre nome e sobrenome. Acentos, espaços internos, hífens e apóstrofos permanecem como foram escritos. Os inputs dos dois formulários usam o mesmo limite de 150 caracteres. O nome completo escolhido, inclusive um apelido, pode ocupar `first_name`.

`UserSerializer` já retornava `first_name`; login, GET e PATCH de `/api/auth/me/` mantêm o mesmo formato de dados básicos. O PATCH usa `IsAuthenticated`, autenticação por sessão e `csrf_protect` explícito no `dispatch`. Recebe somente `first_name` e rejeita todos os outros campos, inclusive `id` e `user_id`. O objeto passado ao serializer é sempre `request.user` e a gravação usa `save(update_fields=["first_name"])`; não há atualização de senha, e-mail, permissões ou conteúdo da sessão.

No front-end, `AuthForm.tsx` coleta o nome no cadastro e `NameEditor.tsx` permite editar com os mesmos estilos, labels e estados de envio. `api.ts` obtém CSRF antes da escrita e envia PATCH relativo ao mesmo proxy. `App.tsx` recebe o usuário atualizado e troca a saudação imediatamente; também invalida consultas de sessão anteriores para que uma resposta antiga não sobrescreva o nome recém-salvo. Após recarregar, GET `/api/auth/me/` lê o nome persistido no PostgreSQL. Sem nome, a saudação é apenas **Olá!**, com **Editar nome** disponível.

## Limites e configuração de produção

O `ScopedRateThrottle` limita login a 10 chamadas/minuto e cadastro a 5/hora, por IP, incluindo respostas de validação inválida. Os escopos são independentes e `Retry-After` acompanha `429`. `LocMemCache` é explícito: cada processo tem uma cota própria, reinícios perdem contagens, requisições concorrentes podem exceder o limite e clientes atrás do mesmo proxy compartilham a cota. Isso é um limite básico de uso, sem garantia contra ataques, de acordo com os [limites documentados do throttling do DRF](https://www.django-rest-framework.org/api-guide/throttling/).

`NUM_PROXIES=0` usa `REMOTE_ADDR`, ignorando `X-Forwarded-For` controlável pelo cliente. No desenvolvimento, o IP observado é o do Vite. Em produção, será necessário um proxy que elimine cabeçalhos forjados, uma cadeia de confiança definida, acesso direto ao Django bloqueado, cache compartilhado e proteção contra abuso na borda. Não basta aumentar limites nem confiar indiscriminadamente em cabeçalhos.

Página e API deverão compartilhar uma origem HTTPS. `DEBUG=false` ativa Secure nos cookies de sessão e CSRF; HttpOnly e SameSite=Lax permanecem ativos. Hosts e origens CSRF devem conter somente os domínios HTTPS reais, e o domínio dos cookies continua restrito ao host. Configurar detecção de HTTPS atrás de um proxy confiável, redirecionamento e HSTS faz parte da preparação de produção detalhada no README. Não há necessidade de CORS enquanto esse desenho de mesma origem for mantido.

**Antes da abertura pública:** configurar transporte real para a recuperação de senha já implementada, entregar verificação de e-mail e revisar limitação de tentativas e política de cadastro, gerenciar segredos, testar backups, restringir a credencial do banco e agendar limpeza de sessões expiradas. Esses recursos não foram implementados nesta etapa.

A paleta está centralizada em `frontend/src/styles.css`. Estados de sucesso, erro e aviso combinam texto e cores semânticas; foco tem contorno visível, campos têm labels e autocomplete, erros são associados aos campos e envios duplicados são bloqueados enquanto a operação está pendente. Os resultados numéricos de contraste estão em `validation.md`.

## Execução e histórico implementados

`WorkoutSession` guarda uma execução privada com `owner`, referência opcional à ficha, nome copiado, chave UUID de início, revisão, início, fim e estado (`in_progress`, `completed`, `cancelled`). `SessionExercise` copia nome/códigos/rótulos do catálogo, ordem, quantidade de séries e faixa prevista; a referência ao exercício também é opcional. `SessionSet` nasce para cada série prevista com carga/repetições nulas e `completed=false`. Preencher valores não conclui a série; a conclusão é explícita e exige carga (inclusive zero) e repetições.

### Cópia independente e integridade

O início copia todo o planejamento em uma transação. Editar/remover itens, reordenar/arquivar a ficha ou alterar/desativar o catálogo não muda a cópia. As referências às origens usam `SET_NULL`; nunca propagam exclusão para o histórico. O histórico lê apenas os dados da sessão e não oferece edição posterior nesta etapa.

As regras ficam em `workouts/session_services.py`, próximas às views/serializers específicos. O início bloqueia o usuário, depois a ficha e o catálogo por ID; a linha do usuário existe mesmo quando ainda não há sessão a bloquear. A restrição parcial por proprietário permite apenas uma sessão `in_progress`; `(owner, start_key)` impede repetir o mesmo início, inclusive depois de concluído/cancelado. O limite de materialização é 2.000 séries por sessão, sem alterar as fichas existentes.

Gravação de progresso e encerramento bloqueiam a sessão e verificam a revisão. Conflitos recebem 409 sem mesclar ou sobrescrever rascunhos. Repetir uma gravação já aplicada não altera revisão; repetir o mesmo encerramento preserva fim e situação. A transição inversa, reabertura e edição de uma sessão terminal são recusadas. Finalizar exige ao menos uma série concluída; cancelar não conta como concluído. Restrições CHECK protegem estado/fim, ordem, faixa, carga não negativa, repetições positivas e valores obrigatórios de série concluída.

### Carga por série

`load_kg` usa decimal exato (`max_digits=8`, `decimal_places=3`), entre 0 e 99999.999 kg. Repetições são inteiros positivos. Nulos representam campos ainda não preenchidos; zero representa carga externa preenchida e válida. A orientação atual é: carga externa total para barra/anilhas, peso de cada halter (sem somar os dois) e valor nominal indicado na máquina. Registros anteriores não foram convertidos; podem seguir a orientação antiga de soma dos halteres. Peso corporal não é somado automaticamente. A tela explica a convenção, sem inferir pelo equipamento.

Convenções configuráveis por exercício (assistência, libras etc.), identificação de máquinas, volume e comparações ficam para uma etapa própria. Não há alteração de esquema na ficha ou catálogo para esses recursos futuros. Valores de equipamentos diferentes não são tratados como equivalentes.

### React e persistência

`Training.tsx` compõe fichas, sessão em andamento e histórico na área Meus treinos. `SessionRunner.tsx` mantém os campos e uma fila de salvamento no servidor após 800 ms sem edição, além do botão manual. `api.ts` reutiliza sessão e CSRF por mesma origem. Erros mantêm o rascunho e oferecem nova tentativa; respostas não substituem edições feitas durante uma gravação. Ao recarregar, a tela reconstrói os campos pelos registros salvos. Navegar para Exercícios ou Grupos mantém o componente de treino montado, conservando os campos e o salvamento.

Os estados de pendente, salvando, salvo e falha são explícitos. Finalização aguarda o último salvamento; cancelamento pede confirmação que informa o descarte de campos locais ainda não salvos. Não há persistência local/offline nem garantia para alterações ainda pendentes ao fechar a página ou expirar a autenticação. O histórico contém somente concluídos, com data, duração e detalhes incluindo séries não realizadas. Veja o [contrato, explicação dos modelos e roteiro manual](sessions.md).

### Isolamento dos dados

Fichas e sessões possuem `owner` obrigatório. Exercícios e séries subordinados obtêm o proprietário pelo pai; evitar duplicar `owner` em toda tabela sem necessidade. Todas as listagens, buscas por ID, alterações e exclusões devem partir de querysets limitados a `request.user`. Conhecer o ID de outro usuário não autoriza acesso.

Ao receber referências a ficha, exercício privado ou sessão, o servidor deve verificar a propriedade de cada relação na mesma operação. Não aceitar `owner` enviado pelo cliente: defini-lo com o usuário autenticado. Permissões apenas na interface e `IsAuthenticated` isoladamente não garantem isolamento. A suíte verifica dois usuários e IDs subordinados, inclusive séries de outra sessão do mesmo proprietário, para leitura e escrita.

No catálogo inicial, exercícios administrados podem ser lidos por todos os usuários autenticados, enquanto fichas e execuções são privadas. Caso haja exercícios personalizados no futuro, adicionar proprietário e escopo explícito, com as mesmas verificações de acesso.

### Grupos privados implementados; desafios futuros

`challenges` contém `PrivateGroup` (responsável, nome, descrição, foto opcional e encerramento), `GroupMembership` (participação única), `GroupInvite` (hash do token, validade e revogação) e `GroupActivity` (check-in explícito com foto, sessão concluída ou ambas). Convites usam a origem configurada e o token no fragmento. Somente membros podem ler o feed, a classificação e as imagens. As fotos usam o volume de mídia existente e rotas privadas. A migração `0002` preserva o histórico, e a API agrega dias distintos no mês inteiro em `America/Sao_Paulo`. Criação, publicação e administração usam transações e bloqueio do grupo. Veja o [contrato de Grupos](../frontend/GROUPS-INTEGRATION.md).

**Ser membro de um grupo não concede acesso ao histórico individual.** As consultas de fichas, sessões e séries continuam limitadas ao proprietário, mesmo entre membros do mesmo grupo. Também não conceder `is_staff` ou permissões administrativas por participação em grupos.

Compartilhar exige escolher uma sessão própria concluída e um grupo do qual a pessoa participa, confirmando no formulário. Apenas nome de exibição e data de conclusão são expostos; nem ID da sessão, nome da ficha ou séries/cargas saem na resposta. Nenhum treino antigo é publicado automaticamente. Saída/remoção retira as publicações desse usuário no grupo e corta acesso; treinos pessoais permanecem. Encerramento revoga convites e retira atividades. O responsável não pode sair com outros membros; pode encerrar com confirmação. Desafios/metas continuam futuros e precisarão de consentimento/escopo próprios.

## Sequência das próximas etapas

1. Completar a preparação de autenticação para abertura pública: verificação de e-mail, transporte real da recuperação e proteção de abuso na infraestrutura. Cadastro, login, consulta de sessão e logout já foram implementados com sessão e CSRF.
2. Catálogo mínimo e fichas com prescrição de séries/repetições, autenticação e isolamento: implementados. Revisar a experiência antes de ampliar o domínio.
3. Sessões, registro por série, retomada, cancelamento e histórico simples: implementados com testes de integridade e preservação histórica.
4. Evolução e comparações: futuras, após definir unidade, convenção e contexto de carga por exercício.
5. Grupos privados com convites e conclusão por consentimento: implementados. Metas/desafios continuam futuros, com escopo e privacidade a definir.
6. PWA instalável e decisões de cache/sincronização em etapa própria, sem presumir suporte offline.

Não estão implementados gráficos, pontuação, desafios, chat, IA, notificações, funcionamento offline ou deploy público. A preparação para produção está descrita no README; o Compose atual é exclusivamente de desenvolvimento.

## Demonstrações do catálogo

`Exercise` guarda arquivo ou link suportado, origem, licença/permissão, descrição e `media_review_status`. O padrão é `pending` (Permissão pendente); `authorized` (Uso autorizado) exige créditos não vazios e conferência pelo administrador. A migração aditiva `exercises/0003` deixa todos os registros anteriores pendentes, sem inferir autorização de créditos preenchidos nem alterar arquivos/colunas antigas. Na publicação normal, `has_demonstration` só libera mídia autorizada com créditos. A exceção explícita de desenvolvimento exige **DEBUG e ALLOW_PENDING_DEMONSTRATIONS true**, permitindo pendentes com arquivo/link e sem créditos. O Compose local habilita a opção; fora dele seu padrão é false. Não há nova migração ou mudança de revisão para ativar o modo. Catálogo, fichas, sessões e rotas de entrega reutilizam a mesma propriedade, sem consultas adicionais.

As rotas comuns de detalhes e arquivo exigem sessão e verificam a disponibilidade efetiva antes de abrir o arquivo/avaliar Range; fora da exceção local, pendentes recebem 404. Prévias usam rotas próprias sob `/admin/`, protegidas por usuário ativo/staff e permissão de visualizar/alterar o objeto, com Cache-Control no-store. `delivery.py` reaproveita metadados/player e entrega MIME/Range, sem decidir permissões: os pontos de entrada fazem essa verificação. Não há entrega pública via static/MEDIA_ROOT. O volume persistente `exercise_media` continua exclusivo do backend, sem cópia para o frontend ou exclusão automática de arquivos.

A referência `demonstration_exercise` nas respostas de sessão consulta a origem atual com `select_related`; mudar a revisão não altera os snapshots históricos e a origem ausente retorna `null`. O React mantém grupos, foco e um único modal sem pré-carregar players. `DemonstrationButton` sempre aparece, com disabled e mensagem associada quando indisponível, inclusive para origem nula. Catálogo/seletor usam linhas compactas; a demonstração usa type=button, sem selecionar exercícios ou submeter formulários. Veja [publicação e revisão](exercise-demonstrations.md) e [modo local/roteiro](local-demonstrations.md).

## Perfil e segurança — reorganização

O editor de foto envia original + coordenadas inteiras após orientação EXIF; o backend valida o original e gera o quadrado definitivo, sem outro recorte central. Não há coluna/migração de enquadramento: a persistência é a própria imagem recortada. Prévia circular, teclado/ponteiros, falhas, compatibilidade de upload e dependência do PR #9 estão em [profile-photo-framing.md](profile-photo-framing.md). Fotos antigas não são regravadas por atualização.

A etapa de perfil reutiliza first_name, adiciona somente User.photo (accounts/0002) e uma dependência concreta, Pillow 13.0.0 com hashes, para fotos privadas normalizadas. Arquivos no mesmo volume persistente; entrega somente à própria sessão e sem alias público. Troca/reset usam formulários/tokens nativos do Django, locks de usuário e CSRF. Console de e-mail apenas local; reset não retorna token na API. Sessão atual permanece após troca; reset exige entrar novamente e invalida outras sessões pelo hash. Contratos, limitações, branches dependentes e roteiro em [experience-reorganization.md](experience-reorganization.md). Verificação de e-mail ainda é futura.

## Fichas e progresso — reorganização

Não há mudança de modelo ou migração: exclusão usa as relações existentes, CASCADE somente para itens planejados e SET_NULL da ficha no histórico. Lock de usuário/ficha na mesma ordem do início evita exclusão concorrente de uma ficha sendo iniciada. Progresso deriva exclusivamente de sessões próprias concluídas/séries realizadas, por source_exercise_id; origem nula é apresentada por ocorrência, sem agrupamento por nome. Sessões e ocorrências usam páginas de 20, com prefetch e consulta de detalhes sob demanda. React mantém editor/registro montados ao alternar áreas. Contratos, privacidade e roteiro em [experience-reorganization.md](experience-reorganization.md#entrega-2--fichas-e-progresso).

## Áreas de grupos — reorganização

GroupDetails abre Atividades e separa Membros/Configurações. Cabeçalho usa o grupo; formulários próprios, convites ativos/anteriores e ações destrutivas separadas. Apenas dados da área ativa são consultados. Contratos de segurança, consentimento e modelos não mudam; não há migração. CSS é limitado a grupos, preservando Exercícios. A sequência dos três PRs e os limites de validação estão em [experience-reorganization.md](experience-reorganization.md).
