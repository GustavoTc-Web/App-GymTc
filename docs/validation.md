# Registro de validação

## Editor de enquadramento da foto (15/11/2026)

Base `4c2b9ff`/`feat/groups-navigation`, PRs #7/#8/#9 conferidos abertos. Branch `feat/profile-photo-framing`, PR com base na branch do #9, dependente dele. Sem migração, dependência adicional, merge ou deploy. Nenhuma mudança em catálogo/demonstrações/fichas/progresso/grupos.

- **63 testes de accounts aprovados em 30,350 s**, com todos os aplicativos instalados e PostgreSQL isolado `test_gymtc`, criado/removido pelo runner. Inclui **9 testes novos** de recorte: vertical/horizontal/quadrado e fora do centro; oito orientações EXIF e metadados; coordenadas incompletas/inválidas/fora da imagem/zoom excessivo; validação do original apesar de recorte pequeno; animação; transparência; reenquadramento de imagem antiga; acesso privado/CSRF real; falha simulada de gravação sem troca do arquivo anterior nem arquivo novo órfão. A mensagem genérica de falha interna é esperada no teste de rollback; a resposta não expõe a exceção.
- Rodada inicial de 23 testes encontrou uma asserção de teste que esperava exceção, mas o handler existente corretamente devolvia 500 genérico. Corrigida a asserção; os 23 passaram. Após incluir transparência, a suíte de contas acima passou. A suíte completa de todos os domínios **não foi repetida**: alteração delimitada a fotos, com modelos de todos os apps carregados e checks sem exclusões.
- `check --database default`: sem problemas/0 silenced. `makemigrations --check --dry-run`: sem mudanças. `migrate --check`: sem pendências no banco normal. Nenhuma foto existente foi regravada/migrada.
- Testes Node `photo-crop.mjs` e `account.mjs`: aprovados no host e no Compose. Cobrem geometria/clamp/zoom/centro em vários formatos, pixels inteiros sem áreas vazias, contrato EXIF da preparação (bitmap simulado), fechamento de recurso, arquivo privado, multipart original + coordenadas/CSRF, erro de sessão, HTML do perfil e ação Ajustar enquadramento. **Não são testes de interação/foco/layout nem decodificação EXIF real em navegador.** Pillow usa imagens reais em memória nos testes de API.
- Após o ajuste final de arredondamento do limite 4× e término do arraste por ponteiro, os **9 testes específicos de recorte passaram em 1,048 s**, junto com o teste Node de geometria e o build final no Compose. Não se repetiu a suíte inteira sem necessidade.
- Build TypeScript/Vite: aprovado no host e no contêiner com Node fixado. Artefatos, fixtures e arquivos auxiliares permanecem ignorados pelo Git.
- A instância auxiliar de interface chegou a ter migrações aplicadas e saúde `ok` pelo Vite, em banco `gymtc_photo_ui_20261115`, portas 8001/5174 e mídia temporária separados. Conta/imagens sintéticas somente nesse ambiente. Encerrados os dois contêineres auxiliares e removido somente esse banco descartável; serviços/volumes de uso normal preservados.
- Snapshot de preservação antes/depois: contagens e hashes iguais nos 12 modelos comparados e nas **24 mídias** do volume normal. A projeção histórica do snapshot exclui apenas `User.photo`; nenhum upload/remoção/alteração de perfil foi feito no ambiente normal. As fotos fazem parte da comparação dos arquivos. Fixture e conta de interface ficaram fora desse banco/volume; arquivos sintéticos locais estão ignorados.
- **Navegador bloqueado:** inventário do Edge disponível, host direto indisponível. Ao tentar ativar a janela para iniciar o fluxo, a ferramenta encerrou o controle por não conseguir confirmar a URL atual com segurança. Nenhuma tentativa alternativa para contornar o bloqueio. **Não validado neste editor:** mouse, toque, Tab/Escape/retorno de foco, aparência desktop/celular, cancelamento/erro de upload interativos e comparação visual entre prévia/perfil/cabeçalho. Esses pontos têm [roteiro manual](profile-photo-framing.md#roteiro-manual-pendente-no-navegador). A revisão visual das entregas anteriores permanece registrada abaixo e não conta como teste deste editor.

## Reorganização — entrega 3 e revisão integrada (15/11/2026)

Branch feat/groups-navigation sobre 2bb40c3/PR #8, que depende de #7/#6/#5. Grupos separados de fichas e perfil em PR próprio; sem merge/deploy.

- **221 testes completos aprovados em 138,322 s**, todos os apps/PostgreSQL isolado/0 silenced. Na etapa anterior, 220 passaram; o caso adicional cobre checksum PNG inválido, confirmado em memória como SyntaxError do Pillow e agora respondido com 400 sem gravar foto. Essa pequena correção de integração foi isolada em commit próprio da branch final.
- **29 testes de grupos aprovados em 5,762 s**, incluindo três contas, privacidade, CSRF, convites, revogação, concorrência e compartilhamento explícito. Não houve mudança de modelos/permissões de grupos.
- check --database default sem problemas; makemigrations --check sem mudanças; migrate --check sem pendências. A única migração nova da sequência é accounts/0002, já aplicada no banco existente.
- Os **quatro testes Node** (groups, account, progress, demonstrations) e o **build TypeScript/Vite** passaram no Compose com Node fixado; build/contratos também foram executados no host durante as etapas. HTML inicial de listagem/detalhes de grupos tem uma visualização por vez; testes de HTML não simulam cliques.
- Comparação final: contagens/hashes dos **12 modelos existentes e 21 arquivos / 9.823.586 bytes** iguais ao início, projetando os campos anteriores do usuário. Nome/senha/sessões, grupos/convites, fichas/sessões/séries e mídias preservados. Nenhum fixture, foto, convite, treino ou e-mail de teste criado no banco normal. Arquivos de validação locais ignorados pelo Git.
- Código de ExerciseCatalog, ExerciseGroups, Demonstrations e SessionRunner igual à base. A função Invitation foi comparada integralmente e permaneceu igual. CSS novo usa classes próprias; a atualização assíncrona de perfil confere a identidade ainda conectada antes de aplicar resposta.

### Retomada após interrupção

Após Esc e a interface de controle permanecer em Reconectando, a retomada confirmou a branch feat/groups-navigation, o commit local 3c82b45 (PNG/teste) e as alterações de grupos ainda sem commit. PR #7/92a12f3 e #8/2bb40c3 conferidos no remoto, abertos e sem merge. Não houve troca de branch ou descarte.

Não havia testes/builds em execução: no backend, somente runserver e seu recarregador; no frontend, somente o Vite. O processo Docker observado era da própria inspeção, sem auxiliar travado a encerrar. A suíte de 221 testes, os quatro scripts Node e o build já haviam terminado com sucesso antes da interrupção; não foram repetidos, nem a revisão visual. O tamanho das mídias neste registro foi corrigido usando o snapshot existente: 9.823.586 bytes, com igualdade antes/depois já confirmada.

### Revisão visual realmente executada

A conexão direta de navegador continuou sem host, mas **o controle nativo do Edge funcionou**. Janela ativada, desktop (960 e depois 1920px) e **emulação 400 × 800**, dimensões confirmadas na ferramenta do navegador. Não equivale a teste em celular físico.

Observados: menu/perfil/e-mail somente consulta; foco visível por Tab e títulos sem contorno; Fichas/Progresso separados; cartões de grupos, nome/descrição como cabeçalho, entrada em Atividades, Membros e Configurações distintos; convites anteriores recolhidos; edição em página própria, Tab no nome e Cancelar sem alterações. Nenhum botão destrutivo/Salvar/Gerar convite foi acionado no grupo real.

No catálogo aprovado, busca por nome trouxe dois exercícios reais, agrupamento preservado, um botão Ver execução habilitado e outro desabilitado com a mensagem. Um **GIF existente** abriu no modal em 400 × 800, carregou a imagem, alternou Reproduzir/Parar, mostrou Animação parada ao parar e fechou por Escape; a captura confirmou retorno de foco visível ao botão. Busca foi limpa (56 exercícios novamente) e ferramentas de desenvolvedor fechadas ao terminar. Nenhum arquivo/status/crédito mudou.

Limites reais: não alterei senha/foto, criei conta ou excluí ficha real no navegador. Esses fluxos, preservação de histórico e permissões foram testados por API/banco/armazenamento isolados; roteiro manual completo em experience-reorganization.md. Vídeo no navegador, celular físico e fluxo completo com três contas no navegador não foram validados. A ferramenta tem atraso de atualização/limitações de geometria, especialmente na emulação reduzida; não foi usado acesso alternativo para contornar segurança.

## Reorganização — entrega 2: fichas e progresso (15/11/2026)

Branch feat/workouts-and-progress, base 92a12f3 do PR #7; dependência #7 → #6 → #5, sem merge/deploy. Não há migração ou dependência nova.

- **85 testes de workouts aprovados**; suíte completa: **220 aprovados em 61,729 s**, todos os apps/0 silenced/PostgreSQL isolado. 13 novos cobrem exclusão/propriedade/CSRF/rollback, preservação de sessões/séries/compartilhamentos, corrida real início/exclusão, origens renomeadas/inativas/removidas, IDs com nome igual, séries parciais e paginação/quantidade de consultas.
- Progresso de exercício: 21 ocorrências em páginas 20+1, **5 consultas com autenticação**, sem N+1; sessões resumidas **4 consultas**, sem carregar séries. Campos históricos comparados sem mutação.
- check sem problemas, makemigrations --check sem mudanças, migrate --check aprovado. Build e Node de conta/progresso/demonstrações aprovados. As quatro asserções antigas de histórico foram atualizadas para results; o teste antigo que proibia DELETE foi ajustado à autorização nova, mantendo validação de status no payload.
- Revisão parcial pelo Edge nativo: Meus treinos sem editor de nome/histórico empilhado, Fichas/Progresso separados, lista ativa vazia da conta existente, seletor de origem e navegação. **Emulação responsiva ativada, largura 400 e altura 800 confirmadas na ferramenta do Edge**, com captura da tela de Progresso. Janela desktop restaurada depois. Nenhuma ficha, série, publicação ou mídia real foi alterada.
- Limites: ferramenta nativa tem geometria de cliques imprecisa na emulação escalada; não concluí o fluxo de edição/retomada/exclusão com registros no navegador. Esses fluxos passaram na API isolada e têm roteiro manual. A visualização móvel não equivale a teste em aparelho físico.

## Reorganização — entrega 1: perfil e segurança (15/11/2026)

Base: feat/private-friend-groups/62cfde7; PRs #5 e #6 abertos, sem alterações locais antes da tarefa. Branch própria feat/profile-and-security. O anexo disponível continha somente texto; não havia os quatro prints mencionados.

- **207 testes completos aprovados em 47,990 s**, todos os apps e PostgreSQL isolado. Inclui 14 testes novos: foto real/transformação/privacidade/substituição/remoção, CSRF, senha atual/validadores/confirmação/sessões, resposta uniforme, e-mail real de teste em locmem/console, expiração/uso único/duas confirmações simultâneas e migração de conta antiga.
- `check --database default` sem problemas/0 silenced; `makemigrations --check --dry-run` sem mudanças. `accounts/0002_user_photo` gerada e aplicada aditivamente no banco existente. Backend reconstruído com Pillow 13.0.0 via lock/hashes; sem outras versões alteradas.
- Build TypeScript/Vite e testes Node de conta e demonstrações aprovados. As três asserções antigas de resposta foram atualizadas para incluir photo_url. Dois testes históricos de migração passaram a declarar também a versão histórica de accounts, mantendo banco/modelo histórico consistentes; sem editar migrações antigas ou retirar testes.
- Contagens/hashes de **12 modelos existentes e 21 arquivos** idênticos antes/depois. A comparação projeta os campos antigos de User (novo photo vazio conferido por teste de migração). Nenhum usuário, foto, e-mail, exercício ou fixture criado no banco normal para validar.
- Navegador direto sem host, mas **controle nativo do Edge funcionou após ativar a janela**. Observados menu com Meu perfil/Segurança/Sair, perfil com e-mail somente leitura/editor de nome e imagem, título sem contorno; Tab mostrou foco visível em Editar nome. Sem alterar conta real. Upload/troca/reset completos e viewport móvel ainda não validados interativamente nesta entrega; cobertos por API/testes e roteiro manual. A janela inicialmente estava em erro antigo de rede do Admin; não houve alteração do cadastro aberto.

## Entrega 2 — grupos privados de amigos (14/11/2026)

Branch `feat/private-friend-groups`, criada de `7194c05` da entrega 1. PR com base `feat/local-pending-demonstrations`, dependente do PR #5 aberto. Sem merge/deploy. Sem dependências adicionais.

| Verificação executada | Resultado |
| --- | --- |
| Suíte completa final no Compose/PostgreSQL 17.11 | **193 testes aprovados em 26,742 s**, todos os apps carregados/0 silenced. Inclui 29 novos testes de grupos com responsável, membro e não membro. |
| Segurança e regras de grupos | Isolamento/404 inclusive superusuário não membro, CSRF real em todas as escritas, campos administrativos rejeitados, prévia sem autoentrada, token só como hash, origem configurada, validade/revogação, repetição e duas aceitações concorrentes em conexões separadas. |
| Compartilhamento | Conclusão pelo fluxo real da API não compartilha automaticamente; escolha explícita/idempotência; sessão própria concluída exigida; payload mínimo; nome vazio seguro; somente autor remove; saída/remoção/encerramento retiram publicações sem alterar sessões/histórico. Reentrada não restaura publicações. |
| Paginação/consultas | 21 atividades em páginas 20+1; **6 consultas** incluindo autenticação, grupo, participação, contagem e página, sem consulta por cartão. |
| Django e migrações | `check --database default`: 0 problemas/0 silenced. `makemigrations --check --dry-run`: sem alterações. `migrate --plan`: apenas challenges/0001_initial. `migrate --noinput`: OK no banco existente; `migrate --check`: sem pendências. |
| Preservação no banco/volume reais | Contagens e hashes de oito modelos pessoais e **17 arquivos / 8.706.698 bytes** idênticos antes/depois da migração e recriação só do backend. Nada cadastrado automaticamente no banco normal; testes usam test_gymtc e mídia temporária. |
| Compose | `config --quiet` aprovado; backend/db saudáveis, frontend em execução. APP_PUBLIC_ORIGIN local e modo de demonstrações pendentes efetivos, verificados sem imprimir segredos. |
| HTTP real pelo Vite | `/` e `/api/health/`: 200; GET `/api/groups/` anônimo: 403/not_authenticated; POST de prévia sem CSRF: 403/csrf_failed. Nenhuma escrita de produto realizada no banco normal. |
| Frontend | TypeScript/Vite build aprovado no host e no contêiner (Node fixado do projeto). `tests/groups.mjs`: contratos HTTP de todos os métodos de grupos, CSRF renovado por escrita, token fora da URL, payload mínimo, paginação, sessão expirada e HTML inicial aprovados em ambos. `tests/demonstrations.mjs`: botões e guardas do modal aprovados em ambos. Não são testes de cliques/foco/layout. |
| Navegador | Inventário informou `The browser access host is unavailable`, sem aba GymTC selecionável. **Não validado**: reprodução, teclado, foco, fluxo interativo ou responsividade em navegador desktop/celular. Roteiro restante em groups.md. |

A primeira rodada de grupos encontrou o formato incorreto de erro para campos extras e problemas nos fixtures/teste de rollback; corrigidos antes dos resultados aprovados. Uma execução completa de 188 testes passou. Após ampliar a cobertura, a rodada de 193 foi interrompida ao recriar o backend para carregar a origem configurada. Foi repetida com o serviço estável e **passou integralmente**; o runner recriou somente o banco isolado test_gymtc deixado pela interrupção. O banco normal gymtc não foi limpo/recriado. As mensagens genéricas de falha interna na execução aprovada são falhas simuladas de testes de rollback/banco, sem detalhes sensíveis.

## Entrega 1 — modal e orientação de halteres (14/11/2026)

Base: PR #5 aberto, branch `feat/local-pending-demonstrations`. Modal com apenas Fechar no topo, um controle de animação e espaço “Animação parada”. Mantidos Escape, contenção/retorno de foco, pausa ao fechar e vídeo nativo. Orientação passa a peso de cada halter; dados antigos não foram convertidos.

Executado: 36 testes de demonstrações no PostgreSQL de testes do Compose, `check --database default` (0 problemas/0 silenced), verificação Node de HTML/guardas do modal e `npm run build`, todos aprovados. Nenhuma migração ou escrita no banco normal nesta entrega.

A ferramenta informou `The browser access host is unavailable`; não havia aba GymTC selecionável no inventário. Sem revisão visual/interativa de desktop, celular, Tab/Escape ou reprodução nesta etapa. As guardas de código não substituem esse teste. Roteiro: abrir GIF, reproduzir/parar mantendo modal, Fechar/Escape e retorno ao botão; vídeo deve parar ao fechar; conferir carga por halter sem alterar valores antigos.

## Etapa 10 — demonstrações pendentes no desenvolvimento local

Branch `feat/local-pending-demonstrations`, criada da **main atual** em `c01ac30c58e19caa01d8dfa321f03fc1c0e8bbcf`, com os PRs #1–#4 já integrados. As duas solicitações incompletas/interrompidas anteriores não geraram commits; a implementação segue o pedido de modo local explícito. Código/documentação/instruções foram inspecionados, não havia alterações locais rastreadas nem AGENTS.md. Nenhum merge/deploy foi executado nesta tarefa.

| Verificação realmente executada | Resultado |
| --- | --- |
| Testes pertinentes de demonstrações locais/revisão/entrega | **36 testes aprovados**, incluindo 8 novos |
| Suíte completa, todos os aplicativos | **164 testes aprovados em 36,120 s**, em banco isolado criado/removido pelo Django |
| Django `check --database default`, `makemigrations --check --dry-run` e `migrate --check` | Sem problemas/0 silenced, sem mudanças de modelo ou migração pendente |
| `npm run build` | TypeScript/Vite aprovados, 27 módulos |
| `frontend/tests/demonstrations.mjs` no host e no contêiner frontend | HTML real do React aprovado: habilitado/desabilitado/origem nula, labels, aria-describedby, type=button, catálogo/seletor compactos, ordem Adicionar/Ver execução e dados preservados |
| GIF e MP4 sintéticos reais | Padrões de cores 32×32, dois frames, gerados e **decodificados com sucesso**; 1.447 bytes GIF e 2.001 bytes MP4/H.264; bytes completos e Range entregues nos testes |
| Compose e ativação real | `config --quiet` aprovado; recriado somente o backend com DEBUG=true e ALLOW_PENDING_DEMONSTRATIONS=true; backend/db saudáveis e frontend em execução |
| Preservação antes/depois da ativação | Contagens e hashes de todos os registros dos oito modelos/tabelas e do arquivo de mídia existente permaneceram idênticos; nenhum status/crédito preenchido ou alterado |
| Leitura em processo da mídia real já cadastrada | Pendente: detalhes 200, arquivo GIF 200 e 180.656 bytes; identidade comum não persistida fornecida pelo APIRequestFactory, sem criar sessão/usuário ou alterar o registro |
| Acesso ao navegador | Host direto indisponível; mesmo após o usuário deixar GymTC ativo no Edge, a ferramenta bloqueou a seleção da janela por não conseguir confirmar a URL com segurança |

Os novos testes em `exercises/test_local_demonstrations.py` usam POST multipart real do Admin com CSRF, salvam GIF e MP4 como pending sem créditos e confirmam disponibilidade imediata para usuário comum no catálogo, ficha, sessão, detalhes e arquivo. A matriz DEBUG/opção confirma que **ambos** são necessários; autorizado com créditos continua disponível fora do modo local. Também cobre ausência de mídia/status inválido, autenticação/CSRF mantidos, links/provedores, validações e exigências do Admin para autorizar, help text condicional e leitura sem mutação de ficha/sessão/séries/revisão.

O teste de HTML não executa clique, foco, playback ou layout de navegador. O cliente de testes de arquivo consome os streams; uma primeira execução identificou fechamento indevido da conexão transacional pelo fechamento manual de respostas no próprio teste, corrigido antes das execuções aprovadas. Os logs 403/404/405 e as quatro mensagens genéricas de erro de banco da suíte são respostas/falhas simuladas esperadas pelos testes, não falhas da execução final.

Os fixtures próprios estão codificados em `local_media_fixtures.py`, sem conteúdo técnico de exercício ou atribuições inventadas. O codificador `imageio-ffmpeg 0.6.0` foi instalado **somente em .local/validation/media-tools**, ignorado pelo Git, para gerar/decodificar os arquivos; não há nova dependência do app, lock alterado ou necessidade dele para executar os testes. Nenhum fixture foi associado ao catálogo normal. O banco normal manteve **1 usuário, 5 sessões de autenticação, 56 exercícios, 1 ficha, 1 item, 1 sessão de treino, 1 exercício de sessão, 2 séries e 1 arquivo de mídia**.

**Limite de aceitação visual:** a janela foi identificada pelo título GymTC após a ajuda do usuário, mas `cua.getApp` encerrou a automação por não conseguir validar a URL atual. Não se tentou contornar a proteção. **Modal, reprodução/fechamento reais no navegador, navegação por teclado e celular simulado não foram validados nesta tarefa.** A decodificação dos arquivos, o HTML e a leitura em processo da mídia existente não substituem esse teste. A prévia administrativa e o fluxo do app têm roteiro manual em [local-demonstrations.md](local-demonstrations.md). Nenhum servidor auxiliar ou monitoramento novo ficou ativo; apenas o backend Compose já existente foi recriado para carregar a opção solicitada.

## Etapa 9 — revisão de permissão e rascunhos de demonstração

Executada em **14/11/2026**, na branch `feat/demonstration-permission-review`, criada sobre `origin/feat/last-exercise-performance` em `fec50bffb5fb37e6c01457268501e43016b72d30`. Os PRs #1/#2/#3 estavam abertos; o novo PR usa a branch do #3 como base. A dependência incremental e a atualização no notebook estão em [exercise-demonstrations.md](exercise-demonstrations.md). Instruções/documentação/código foram inspecionados antes das alterações; não há AGENTS.md no checkout.

| Verificação efetivamente executada | Resultado |
| --- | --- |
| `test exercises.test_media_review exercises.test_demonstrations` | **28 testes aprovados** (15 novos, 13 anteriores) em banco/arquivos temporários isolados |
| Suíte completa `python manage.py test --verbosity 1`, todos os aplicativos | **156 testes aprovados em 24,116 s**; nenhum módulo excluído |
| `check --database default` e `makemigrations --check --dry-run` | Nenhum problema, **0 silenced**, nenhuma mudança sem migração |
| `npm run build` no host | TypeScript/Vite aprovados, 27 módulos; frontend e identidade visual sem alterações |
| `docker compose config --quiet`, revisão de urls/settings/Vite/Dockerfile e mounts reais | Configuração válida; volume `gymtc_exercise_media` montado em `/data/media` somente no backend; sem rota pública MEDIA_ROOT/static ou pasta de mídias no frontend |
| Plano, aplicação e estado de migrações | Somente `exercises/0003` pendente; aplicada; `migrate --check` passou e showmigrations confirmou todas aplicadas |
| Preservação antes/depois no Compose local | Contagens e hashes de **todas as colunas antigas** de usuário, catálogo, ficha, item, sessão, exercício de sessão, série e sessão de autenticação idênticos; arquivos de mídia também preservados |
| Novo status na atualização local | 56 exercícios anteriores continuam com os mesmos IDs/valores e receberam `pending`; nenhum foi autorizado automaticamente |
| Sondagens HTTP de caminhos públicos inexistentes no Django/Vite | Django retornou 404; Vite retornou HTML da SPA com 200, sem mídia; não são testes de arquivo existente |
| Admin e acesso a uploads reais nos testes isolados | POST com CSRF salva pendentes; HTML de prévia, bytes e Range acessíveis somente a staff com permissão; API comum bloqueia pendentes antes de abrir arquivo |

Os 15 testes novos em `exercises/test_media_review.py` cobrem upload/link pendente sem créditos, gravação no mesmo exercício, prévia HTML/GIF/link, permissão de visualizar/alterar, recusa a usuário comum/anônimo/staff sem permissão, falta de créditos e espaços ao autorizar, créditos preenchidos sem autorização automática, autorização explícita, revogação para pendente sem apagar mídia ou histórico, URL insegura, escape de texto, widget privado, listagem/filtro/status, CSRF real, ausência de rota pública mesmo com DEBUG=True, bloqueio de GET/HEAD/Range e defesa se a validação for ignorada fora do Admin. O teste do acesso direto substitui `FieldFile.open` por uma falha: nenhum rascunho é aberto pela API, inclusive para staff. Usuários administrativos usam a rota dedicada de prévia.

O novo teste transacional parte de `exercises/0002` com arquivo GIF realmente gravado, link e créditos já preenchidos, além de usuário/ficha/item/sessão concluída/série com carga. Reaplica a migração, confirma que **todos** ficaram pendentes e compara todas as colunas anteriores e os bytes do GIF. A migração não lê campos para inferir autorização; o default pending se aplica também a registros sem mídia. Nenhum arquivo foi movido ou apagado. Os testes existentes de formatos/tamanhos/MIME/assinatura/links/exclusividade/Range foram mantidos; fixtures antes publicáveis passaram a declarar autorização explicitamente.

O banco normal não recebeu fixtures, usuários ou mídias de teste. Na conferência real havia **1 usuário, 56 exercícios, 1 ficha, 1 item, 1 sessão, 1 exercício de sessão, 2 séries e 4 sessões de autenticação**. O volume de mídia estava vazio antes/depois; a preservação de arquivo existente foi exercitada no teste isolado de migração. A comparação não expôs linhas, credenciais ou dados pessoais. Quatro mensagens genéricas de falha interna da suíte são esperadas nos testes anteriores de rollback; os logs 404 correspondem às sondagens de caminho público em testes isolados.

Não há alteração do Compose/volumes, validadores de formato, convenção de cargas, modelos de treino, dependências ou locks. Foi inspecionada a configuração real de entrega: `MEDIA_ROOT` fora de static e do frontend, volume exclusivo do backend, URLs comuns e administrativas protegidas, sem alias público. A proteção de **arquivo existente** vem dos testes HTTP Django com uploads temporários reais; as sondagens ao servidor em execução usaram nomes inexistentes e não substituem esses testes.

**Limites:** não foi realizada nova revisão visual em navegador nem reprodução real de mídia externa; o Admin foi validado por suas rotas/HTML, POSTs, permissões, CSRF e bytes no Django. Os links de teste não foram baixados. Verificar conteúdo/codec real e autoria/permissão continua sendo responsabilidade do administrador. A regra protege novas respostas do app, não cópias já baixadas nem arquivos públicos externos. Nenhum serviço auxiliar/monitoramento novo ficou ativo; não houve merge ou deploy.

## Ajuste de foco nos títulos de página — 14/11/2026

Correção na branch `feat/last-exercise-performance`, mantendo o trabalho do PR #3. `App.tsx` transfere o foco para o h1 de Meus treinos ao entrar/trocar de página; AuthForm e ExerciseCatalog fazem o mesmo para seus títulos. O navegador pode manter a indicação de `:focus-visible` da interação anterior (inclusive um campo de login). Como a regra global também seleciona `[tabindex="-1"]`, ela desenhava o contorno na caixa inteira do h1. A regra anterior `h1:focus:not(:focus-visible)` não cobria esse caso.

Os três títulos de página receberam a classe `page-title`. A exceção `h1.page-title[tabindex="-1"]:focus` remove somente o outline desses títulos, independentemente da heurística de modalidade. Os efeitos de foco, refs e `tabIndex=-1` foram preservados, assim como a proteção contra focar Meus treinos quando sua seção está oculta. Não há blur, alteração da ordem de Tab ou supressão global de foco. A regra original de `:focus-visible` permanece idêntica para links, botões, campos, selects, textarea, summary e demais alvos programáticos, incluindo avisos de erro e o título do editor.

Verificações executadas: inspeção dos caminhos de login/retomada de sessão/navegação, revisão do diff, `git diff --check` e `npm run build` (TypeScript/Vite, 27 módulos), todos sem problemas. Não foram alterados backend, dados, dependências ou migrações; a suíte Django não foi repetida para uma correção localizada de apresentação.

**Limitação de validação interativa:** o inventário encontrou o Edge como aplicativo Windows, mas o acesso ao navegador dedicado estava indisponível. A tentativa de selecionar a janela foi interrompida pela ferramenta porque não conseguiu confirmar a URL atual com segurança para aplicar sua política. A automação foi encerrada, sem contornar a proteção. Login completo, recarga, alternância Exercícios/Meus treinos e navegação por Tab **não foram exercitados no navegador nesta correção**.

Roteiro manual pendente: entrar por mouse e por Enter no formulário; recarregar autenticado; alternar Exercícios/Meus treinos por mouse e teclado; confirmar títulos sem contorno grande e foco posicionado no título. Ao pressionar Tab/Shift+Tab, links, botões, campos, selects e seções expansíveis devem continuar com foco visível. Confira também um erro de formulário e o editor de ficha, cujos indicadores de foco foram preservados.

## Etapa 8 — referência do último desempenho por exercício

Executada em **14/11/2026**, na branch `feat/last-exercise-performance`, criada sobre `origin/feat/exercise-groups-demonstrations` em `cb6b7cce55795a40076f36503dcb3a0ce3b80f79`. Os PRs #1 e #2 estavam abertos, sem merge; a base do novo PR é a branch do #2. Dependência explícita **#1 → #2 → esta entrega**, documentada em [last-performance.md](last-performance.md). Não havia AGENTS.md no checkout. Nenhum merge/deploy foi executado.

| Verificação efetivamente executada | Resultado |
| --- | --- |
| Base dos dois PRs, com todos os aplicativos: check e suíte completa | Sem problemas; **123 testes passaram em 33,474 s** antes das alterações |
| Novos testes `workouts.test_performance` | **18 testes passaram**, incluindo identidade por origem, elegibilidade e consulta em lote |
| Suíte completa final, com todos os módulos | **141 testes passaram em 35,565 s**, em banco isolado criado/removido pelo Django |
| `check --database default` e `makemigrations --check --dry-run` finais | Nenhum problema, **0 silenced**; nenhuma alteração de modelo pendente |
| `npm run build` no host | TypeScript/Vite aprovados; 27 módulos |
| Consulta autenticada com 1 e 13 exercícios distintos | **6 queries** em ambos os casos: 4 de dados e 2 de sessão/autenticação |
| Serviço com exercício repetido em sete posições atuais | **3 queries**, uma referência única por origem; o alvo é carregado pela view separadamente |
| Renderização estática React real com Node/Vite e cliente HTTP com fetch simulado | Estados vazio/carregamento/falha/origem nula, detalhes/posições, carga decimal/zero, ausência de inputs/autopreenchimento e uma chamada em lote confirmados |
| Plano de migração do banco local | Somente `exercises/0002` do PR #2 estava pendente; nenhuma migração nova desta tarefa |
| Aplicação da migração aditiva de base e `migrate --check` | `exercises/0002` aplicada com sucesso; nenhuma pendência |
| Comparação antes/depois no banco local | Todas as colunas anteriores de usuário, catálogo, ficha, item, sessão, exercício de sessão, série e sessão de autenticação preservadas, por contagens e SHA-256; arquivos de mídia também preservados |
| Navegador automatizado | `The browser access host is unavailable`; **sem teste de fluxo/visual em desktop ou celular** nesta etapa |

Os 18 novos testes estão em `backend/workouts/test_performance.py`. Cobrem ausência de histórico, cancelados/em andamento, sessão concluída com séries parciais, rascunhos preenchidos sem marcação, busca da sessão anterior elegível, corte de data e desempate, origem inativa, nomes iguais com IDs/equipamentos distintos, renomeação, origem nula atual/anterior, posições repetidas, origens com referências em sessões diferentes, isolamento entre usuários, 404/anonimato, métodos de escrita recusados, leitura sem mutação e exclusão explícita da própria sessão mesmo quando já concluída. As consultas contadas incluem serialização da resposta, para detectar consultas adicionais por exercício/série.

Uma primeira execução completa identificou um teste existente de exclusão de origem cuja expectativa não incluía o novo campo aditivo `source_exercise`. O teste foi atualizado para esperar null após SET_NULL, preservando a comparação integral dos snapshots e séries. A repetição completa passou. As quatro mensagens genéricas de falha interna da suíte final são esperadas nos testes preexistentes que injetam falhas de gravação para verificar rollback.

Os testes não criaram fixtures no banco normal. A aplicação local ainda não tinha a migração de mídia do PR #2; foi aplicado apenas esse arquivo já existente, após revisar o plano. A comparação incluiu **1 usuário, 56 exercícios, 1 ficha, 1 item, 1 sessão, 1 exercício de sessão, 2 séries e 4 sessões de autenticação**, sem exibir dados pessoais ou credenciais. O MEDIA_ROOT do contêiner estava sem arquivos, antes/depois; não houve associação, upload, limpeza, conversão ou remoção de mídia/volume. Os novos campos de demonstração são opcionais; todas as colunas antigas permaneceram idênticas.

A verificação estática do frontend executou `LastPerformance.tsx` com renderização React no servidor e utilizou o próprio cliente `api.ts`; o script temporário está em `.local/validation/performance-ui.mjs`, ignorado pelo Git. Isso verifica o HTML e o contrato de requisição, **não** a interação do hook/autosave, o foco, a reprodução de mídia ou a aparência em viewports. Não foram instaladas dependências ou ferramentas novas para contornar a indisponibilidade do navegador. O teste manual de falha apenas da rota de referência, preservando salvamento, continua no roteiro. Não houve benchmark de histórico grande, teste de aparelho físico, Safari/Firefox ou leitor de tela.

Os comandos de validação terminaram; nenhum servidor auxiliar ou monitoramento novo ficou ativo. Serviços Compose existentes foram preservados. As limitações antigas de navegador nas etapas anteriores e a revisão visual efetuada na nuvem no PR #2 não devem ser confundidas com a validação desta entrega.

## Etapa 7 — grupos musculares e demonstrações

Executada em **13/11/2026**, na branch `feat/exercise-groups-demonstrations`, criada a partir de `feat/workout-session-recording` (`5fccdcaf2e81a0e07d0c1fde788b2cd90542e03f`). O [PR #1](https://github.com/GustavoTc-Web/App-GymTc/pull/1) continuava aberto e não integrado na última conferência. O novo PR depende dele e tem sua branch como base. Não houve merge ou deploy.

| Verificação realmente executada | Resultado |
| --- | --- |
| Inspeção de README, arquitetura, catálogo, desenvolvimento cloud, validação e implementação existente | Não há AGENTS.md no checkout; códigos/classificações e fluxos de sessão preservados |
| Instalações com locks existentes | Python com `--require-hashes`; `npm ci`; nenhuma dependência/lock alterado |
| `migrate --noinput`, `migrate --check` e `showmigrations exercises workouts` | Nova `exercises/0002` aplicada; migrações de sessões do #1 presentes; nenhuma pendência |
| `check --database default` e `makemigrations --check --dry-run` | Sem problemas, **0 silenced**, nenhuma alteração pendente |
| Suíte completa `python manage.py test --noinput` | **123 testes aprovados**, última execução em **24,633 s**; 110 anteriores e 13 novos |
| Migração transacional sobre dados antigos não vazios | Mesmos IDs e todas as colunas anteriores de usuário, catálogo, ficha, item, sessão concluída, exercício de sessão e série com carga/repetições; campos novos vazios; nenhum exercício extra |
| `npm run build` | TypeScript e Vite aprovados, 26 módulos |
| `docker compose config --quiet` | Configuração válida, volume persistente de mídia presente |
| Build do backend e teste de volume com usuário `app` | Arquivo gravado em `exercise_media`, contêiner removido e arquivo lido por outro contêiner; permissão de escrita/leitura e persistência confirmadas |
| Chromium/Playwright **1280×900** e **390×844**, fluxo completo real | Agrupamento, filtros, ficha, GIF, vídeo, modal, falhas, sessão e histórico aprovados, sem erros JavaScript |
| Chromium/Playwright **360×800**, Admin e link direto | HTML rejeitado; link e upload salvos no mesmo ID; player sob demanda, Escape e retorno de foco aprovados |
| Chromium/Playwright **320/360 px**, revisão adicional de layout | Sem overflow horizontal; ações sem palavras partidas e alvos ≥44 px; screenshots inspecionados |
| Banco normal remoto de validação após os testes | Usuários, exercícios, fichas, itens, sessões e séries continuam vazios; fixtures restritos aos bancos de teste |
| `git diff --check` | Sem erros |

Os 13 testes novos em `exercises/test_demonstrations.py` cobrem ausência de mídia, nomes UUID, entrega autenticada/MIME/cache, recusa de escritas/usuário comum no Admin, intervalos HTTP válidos/inválidos, arquivo ausente, validação de links/provedor, esquemas/hosts/HTML não suportados, defesa contra links inválidos inseridos fora do Admin, extensão/MIME/assinatura/tamanho de upload, origem/licença obrigatórias, exclusividade entre arquivo e link, edição no mesmo ID, todos os grupos e subdivisões, mídia atual independente do histórico, exercício inativo ainda associado, referência antiga nula e atualização sobre registros preenchidos. Testes existentes de sessão/CSRF, permissões, concorrência e integridade continuam na suíte completa. As quatro mensagens de falha interna na suíte são as falhas de banco injetadas pelos testes preexistentes de rollback.

Os fluxos de navegador usaram login, cookies/CSRF, API, Django e PostgreSQL reais, em banco exclusivo `gymtc_media_browser`. O banco normal separado foi `gymtc_media_validation`; o Django criou/removeu `test_gymtc_media_validation`. Fixtures do navegador eram exercícios rotulados de teste e padrões de cores GIF/MP4 gerados somente para verificar decodificação/reprodução, sem técnica de exercício, licença de conteúdo real ou associação ao catálogo do notebook. Scripts, logs, padrões e screenshots ficaram em `work/`, ignorado pelo Git. Nenhum fixture foi enviado ao banco normal.

Em cada fluxo completo foram conferidos: nove seções de topo incluindo uma classificação legada desconhecida; 16 exercícios sem omissão; Pernas com cinco subdivisões; Enter/Espaço em `summary`; contagens combinadas com equipamento/busca; nenhum resultado; limpar critérios recolhendo as seções; ausência de solicitações de mídia na listagem; GIF iniciar/parar; vídeo com controles, play e mudança de posição; apenas um modal/player; Tab/Shift+Tab dentro do modal; Escape/botão e devolução do foco; player pausado/desmontado ao fechar; erro HTTP de arquivo ausente e falha de rede nos detalhes; nome/descrição/séries preservados no editor; inclusão/salvamento de exercícios com e sem mídia; carga digitada preservada durante consulta da execução; finalização no histórico. Screenshots de desktop e celular foram capturados e os de celular inspecionados.

O ensaio adicional editou um exercício existente pelo Admin real, rejeitou HTML, salvou um link direto suportado e depois o trocou por upload sem mudar ID/contagem do catálogo. A resposta externa do Wikimedia foi **simulada com o MP4 de cores**, mantendo o restante do fluxo real. Isso verifica o player e o tratamento de um link validado, não disponibilidade, autorização ou reprodução de um vídeo técnico real da fonte.

A revisão identificou que um iframe de outra origem pode reter Escape. A implementação final usa somente links diretos de MP4/WebM do Wikimedia Commons e o player nativo, conforme [a decisão e os limites documentados](exercise-demonstrations.md). YouTube/Vimeo/HTML não são suportados. Nenhuma URL ou licença técnica foi inventada ou associada ao catálogo real.

Os runtimes usados nos contêineres foram Python **3.13.18**, Django **5.2.19**, DRF **3.18.3**, Psycopg **3.3.8**, PostgreSQL **17.11**, Node **22.23.4**, npm **10.9.9** e as dependências dos locks existentes. Para o build do backend no ambiente Cloud foi injetado somente o CA do proxy em um Dockerfile temporário equivalente, sem desativar TLS nem versionar o certificado. Uma tentativa esgotou o disco de 8 GB com camadas VFS; os artefatos de build não usados e o contêiner/imagem temporários do frontend foram removidos, preservando bancos/volumes; a repetição do build e o teste de persistência passaram.

**Limites reais:** sem acesso ao banco/catálogo do notebook ou mídias técnicas autorizadas; aparelho físico, leitor de tela, Safari e Firefox não foram testados. O player de link direto foi testado com resposta de rede simulada; codecs/duração/tamanho remotos e disponibilidade real precisam de revisão com os arquivos escolhidos pelo proprietário. Não há transcodificação ou medição automática de duração. O roteiro de atualização, backup do volume e associação manual no Admin está em [exercise-demonstrations.md](exercise-demonstrations.md). Nenhuma mídia está preenchida no catálogo real. Os serviços temporários de navegador e banco foram encerrados ao término; dados isolados e volumes foram preservados.

## Etapa 6 — sessões realizadas e histórico

Executada em **12/11/2026**, na branch `feat/workout-session-recording`, com os serviços e PostgreSQL isolados deste ambiente Cloud. O trabalho existente foi preservado. `INSTALLED_APPS` permaneceu completo e nenhuma verificação foi silenciada.

| Verificação efetivamente executada | Resultado |
| --- | --- |
| Revisão de `migrate --plan` | Apenas `workouts/0002`: três novas tabelas de execução e suas restrições, sem operações de dados antigos |
| `migrate --noinput`, `migrate --check` e `showmigrations workouts` no banco de desenvolvimento existente | Aplicada; `[X] 0001_initial` e `[X] 0002_workoutsession_sessionexercise_sessionset_and_more`; nenhuma pendência |
| `check --database default` | Nenhum problema, **0 silenced** |
| `makemigrations --check --dry-run`, todos os apps | Nenhuma alteração pendente |
| Suíte completa final: `docker compose exec -T backend python manage.py test --verbosity 1` | **110 testes passaram em 20,040 s**: 89 existentes e 21 novos; banco de teste criado/removido pelo Django |
| `docker compose exec -T frontend npm run build` | TypeScript (`tsc --noEmit`) e Vite passaram, 24 módulos |
| `git diff --check` | Sem erros de whitespace |
| Migração sobre tabelas antigas preenchidas, em teste transacional | Usuário, exercício, ficha e item idênticos antes/depois da aplicação de `0002`; tabela de sessões inicialmente vazia |
| Banco normal remoto antes/depois | Mesmas contagens e SHA-256 nas quatro tabelas antigas; todas vazias neste ambiente, sem importar dados do notebook; nenhuma sessão de teste criada nesse banco |
| Chromium/Playwright desktop, **1280 × 900** | Fluxo completo aprovado |
| Chromium/Playwright com celular simulado, **390 × 844** | Fluxo completo aprovado, sem overflow horizontal |
| Casos adicionais no navegador | Conflito entre abas; edição durante salvamento; resposta de finalização perdida; cancelamento com rascunho inválido: aprovados |
| Revisão visual e medição final desktop/celular | Paleta GymTC preservada, screenshots inspecionados; botões de ações com altura ≥ 48 px e largura ≥ 120 px |

Os 21 casos novos em `workouts/test_sessions.py` verificam cópia inicial e séries vazias, ordem/exercícios repetidos, ficha própria ativa e não vazia, limite de 2.000 séries, início/finalização/cancelamento idempotentes, cancelados fora do histórico, conclusão mínima e preservação das incompletas, carga zero/decimal e rascunhos nulos, novo login com retomada, valores inválidos, isolamento de sessão e de série (entre usuários e entre sessões do mesmo usuário), campos extras/IDs duplicados, sessão e CSRF reais em todas as escritas, origem indevida, histórico preservado após editar/arquivar/remover a origem, revisão obsoleta, rollback e restrições PostgreSQL.

Os testes concorrentes usam duas conexões e uma barreira de threads, com commits reais: início simultâneo com chave igual cria uma única cópia; chaves diferentes produzem uma sessão e um conflito; progresso repetido aumenta revisão uma vez; finalização repetida mantém o mesmo fim; finalizar e cancelar simultaneamente elegem um único estado terminal. O teste de migração usa somente o banco de teste, retorna a `0001` e reaplica `0002` sobre fixtures antigas não vazias, comparando todas as linhas anteriores.

As quatro mensagens genéricas de falha interna durante a suíte são esperadas: dois testes anteriores e dois novos injetam falha de banco para demonstrar rollback. A validação inicial também identificou e corrigiu a rejeição de campos extras na entrada de sessões, que agora retorna 400 sem erro interno.

Os dois fluxos de navegador usaram login real com sessão/CSRF e servidores HTTP, não mocks da aplicação. Em cada viewport: início com clique duplo; finalização vazia recusada; PUT interrompido para simular rede, preservando campos e permitindo nova tentativa; carga 0 e vírgula decimal; recarga com recuperação dos valores; navegação ao catálogo; confirmação aceita/recusada; conclusão com série preenchida mas não realizada; data/duração/detalhes no histórico; edição da ficha pela mesma API do editor sem modificar a execução; nova sessão cancelada sem aumentar o histórico. Não houve erros JavaScript nesses fluxos.

Nos casos extras, um PUT foi mantido em espera enquanto a pessoa continuava editando; após liberar o envio e recarregar, a edição mais recente persistiu. Duas abas com revisões diferentes mostraram conflito, mantiveram os campos e só substituíram os valores após confirmação. Na finalização, o POST chegou ao servidor e sua resposta foi interrompida: a nova tentativa retornou o mesmo treino encerrado, com um único histórico. Também foi possível cancelar após um erro de validação em rascunho.

O navegador inicialmente não encontrou o executável padrão do Playwright; foi usado o Chromium já instalado em `/usr/bin/chromium`. Para manter os testes fora do banco normal, foram criados um banco exclusivo `gymtc_browser_sessions_20261112` e dois contêineres auxiliares com portas locais 18000/15174. O proxy de teste exigiu incluir seu nome exato de host e a origem local 15174 **somente nas variáveis do contêiner auxiliar**; não se alteraram hosts/origens do projeto nem proteção CSRF. Fixtures foram inseridos apenas nesse banco de teste. Os scripts e screenshots temporários ficaram em `/workspace/work`, fora do código versionado. Ao terminar, ambos os contêineres auxiliares foram parados, preservando seus dados; os três serviços normais continuaram em execução.

Não houve importação de dados locais, alteração do `.env`, recriação do banco normal, remoção de volumes, mudança de dependências, merge ou deploy. O roteiro manual atualizado e a explicação React → API → PostgreSQL estão em [sessions.md](sessions.md).

**Limites reais:** celular foi emulado em Chromium, sem teste em aparelho físico/Safari/Firefox. Alterações ainda não salvas não têm suporte offline e ficam apenas na página; conflitos exigem carregar explicitamente os valores do servidor. Há limite de 2.000 séries por sessão e histórico sem paginação. A duração inclui pausas. O mecanismo atual de autenticação e sua preparação pendente para produção continuam descritos no README. Nenhuma das verificações Django, migrações, suíte completa, TypeScript/build ou navegador solicitadas ficou indisponível neste ambiente.

## Etapa 5 — fichas pessoais, com todos os aplicativos carregados

Executada em **11/11/2026**, depois que o autor corrigiu `models.Models` e `DataTimeField` e autorizou completar workouts. **O bloqueio descrito na etapa 4 foi resolvido.** A configuração normal de `INSTALLED_APPS` foi mantida. Nenhum módulo foi excluído nem verificação silenciada nos comandos desta etapa; os registros anteriores abaixo descrevem o estado na época de cada entrega.

| Verificação efetivamente executada | Resultado |
| --- | --- |
| Base antes das alterações: `check --database default` e `python manage.py test` no Compose | Nenhum problema; **56 testes passaram** com todos os apps, incluindo workouts |
| Geração de `makemigrations workouts` e revisão de `migrate --plan` | Somente `workouts/0001_initial.py`: criação aditiva de Workout, WorkoutExercise e restrições |
| `migrate --noinput` e `showmigrations workouts` no banco existente | Migração aplicada, `[X] 0001_initial`; sem recriar banco ou volumes |
| `makemigrations --check --dry-run`, para todos os módulos | Nenhuma alteração pendente |
| `check --database default` final | Nenhum problema, **0 silenced** |
| `migrate --check` final | Sucesso, nenhuma migração pendente |
| Suíte completa final `python manage.py test --verbosity 1` | **89 testes passaram em 16,367 s**; 56 anteriores e 33 novos de fichas/integração |
| Build no host e no contêiner frontend: `npm run build` | TypeScript e Vite passaram nos dois; 22 módulos |
| Verificação finita do cliente `api.ts` no Node, com fetch simulado | Sessão/CSRF, POST/PUT/PATCH de fichas, filtros, lista de arquivados, erros de itens e expiração passaram |
| HTTP real direto no Django e pelo proxy Vite | Saúde 200; me/catálogo/metadados/fichas anônimos 403; POST sem CSRF em login/cadastro/fichas 403 `csrf_failed` |
| Preservação do banco existente antes/depois da migração | Contagens e SHA-256 de todas as linhas de usuários, sessões e exercícios idênticos; 1 usuário, 2 sessões, 1 exercício |
| Navegador automatizado | Host indisponível; **sem validação visual ou interação observada do React** em celular/desktop |
| `docker compose ps` final | Backend e banco saudáveis; frontend em execução |

Os testes usaram o banco isolado `test_gymtc`, criado/removido pelo test runner. Os novos casos cobrem criar/consultar/editar/remover itens/reordenar/arquivar/reativar, ficha vazia, repetição de exercício, nome/números/faixas/posições inválidos, IDs duplicados, propriedade de ficha e item entre dois usuários e entre duas fichas do mesmo usuário, rejeição de escolha/troca de owner, catálogo sem escrita aninhada, CSRF real, origem indevida, inativos existentes preservados e novas inclusões de inativos recusadas, proteção de exclusão do catálogo, duas consultas de dados e falha sem gravação parcial.

Os testes de banco usam `TransactionTestCase` para verificar as restrições positivas/faixa/nome e, **em commit real**, a unicidade adiável de posições e sua troca. Dois testes provocam `IntegrityError` somente no banco de teste para confirmar rollback da criação e da edição, incluindo restauração de remoções. As duas mensagens genéricas de falha interna exibidas durante a suíte são esperadas nesses testes; nenhum texto da exceção simulada é exposto na resposta.

O caso integrado usa login por e-mail/senha com `APIClient(enforce_csrf_checks=True)`, sem `force_authenticate` ou `force_login` nesse fluxo. Verifica sessão/nome, busca + grupo + equipamento, metadados, criação/edição/arquivamento/reativação de ficha e logout invalidando o acesso. Esse é um teste através do middleware/rotas reais do Django no banco isolado, **não uma execução de navegador**. Os demais testes de fichas entram com sessão de usuário comum via `force_login` e continuam usando verificações reais de CSRF.

As sondagens de rede no Compose foram limitadas a leituras anônimas e POSTs sem CSRF, que foram recusados antes da escrita. Não foi criada conta/ficha/exercício no banco de desenvolvimento para testar. O primeiro acesso interno por `frontend:5173` foi bloqueado corretamente pelo allowedHosts do Vite; repetido com `Host: localhost:5173`, como no navegador, o proxy retornou o contrato esperado. Hosts e origens não foram ampliados para contornar a proteção.

O modelo/admin/serializer/migração manual de Exercise, o usuário por e-mail e as migrações anteriores foram preservados. O Workout manual recebeu apenas sua complementação autorizada. Não houve atualização de dependências, preenchimento automático de catálogo, remoção de dados/arquivos/volumes, deploy ou push. Os serviços Compose já estavam em execução. Não foi iniciado servidor auxiliar ou monitoramento contínuo; todos os comandos de validação terminaram.

O roteiro visual e de isolamento com duas contas está em [workouts.md](workouts.md). Interação React, foco e apresentação em larguras de celular/desktop continuam pendentes de revisão manual porque a ferramenta retornou `The browser access host is unavailable`.

## Etapa 4 — catálogo de exercícios e trabalho manual preservado

### Resultados efetivamente obtidos

| Verificação | Resultado |
| --- | --- |
| Verificação Django normal no Compose | **Falhou antes das alterações** ao importar `workouts/models.py`: `models.Models` não existe |
| Inspeção do catálogo com dados reais, em processo isolado sem workouts | Lista JSON sem paginação; um exercício ativo existente; códigos e rótulos confirmados |
| Django `check --database default` no processo isolado | Nenhum problema nos apps carregados |
| `makemigrations exercises --check --dry-run` no processo isolado | Nenhuma alteração pendente em exercises; nenhum arquivo gerado |
| Testes `accounts exercises config` no processo isolado | **56 testes passaram**, sendo 14 novos de catálogo e os 42 existentes |
| `npm run build` no host | TypeScript e Vite passaram |
| Verificação do cliente `api.ts` com fetch simulado no Node, sem dependências novas | Rotas de sessão/CSRF preservadas, query params codificados, metadados, erro de conexão e sessão expirada confirmados |
| Nova consulta filtrada e de metadados com dados reais | Views/rotas retornaram status 200 em processo; linha existente e conteúdo do catálogo preservados |
| Acesso ao navegador automatizado | Indisponível; sem revisão visual |

O isolamento consistiu em retirar `workouts.apps.WorkoutsConfig` apenas de `settings.INSTALLED_APPS` no processo Python de validação, antes de `django.setup()`. Não houve modificação de `config/settings.py`, de `.env` ou do módulo workouts. O banco de teste separado `test_gymtc` foi criado e removido pelo Django; o banco de desenvolvimento não foi limpo, migrado ou preenchido.

Os testes cobrem usuário comum autenticado, anonimato recusado na lista e nos metadados, ausência de inativos, busca por nome, ambos os filtros e suas combinações, limpeza dos critérios, catálogo vazio, nenhum resultado, códigos inválidos, contrato do serializer e rótulos em português. Escritas autenticadas com CSRF válido retornaram 405, sem modificar os fixtures. Um teste habilitou paginação de um item apenas durante sua execução e confirmou filtros anteriores à paginação.

A inspeção de dados reais utilizou as views DRF e o resolvedor de URLs, com uma identidade de leitura fornecida pelo `APIRequestFactory`. Não criou usuário, sessão ou exercício no banco de desenvolvimento. O catálogo tinha um exercício ativo, **Supino Inclinado**, **Peito**, **Halteres**. A consulta `search=SUPINO&muscle_group=chest&equipment=dumbbell` encontrou esse registro. Uma comparação das linhas antes/depois confirmou que permaneceram iguais. Essa inspeção não equivale a um teste HTTP completo do servidor normal.

### Limites e preservação

O rascunho manual `Workout` foi mantido sem correções: a falha em `models.Models` bloqueia a inicialização global; a leitura também identificou `DataTimeField`. Não foi gerada migração para Workout nem inspecionado um plano global de migrações que dependesse de importá-lo. A verificação limitada a exercises não deve ser confundida com aprovação do projeto inteiro.

O modelo, o Admin, o serializer e a migração manual de Exercise foram preservados. O módulo workouts e a configuração normal foram conferidos por hashes. Não foram adicionadas dependências, dados de catálogo ou funcionalidades de treino, nem feitos deploy/push/instalação de serviço externo. Nenhum processo novo de monitoramento ou servidor auxiliar ficou ativo.

O host de navegador retornou `The browser access host is unavailable`: não foram observados navegação, busca, filtros ou layout em celular/desktop. Além disso, o teste completo pelo servidor normal/proxy ficou bloqueado pelo rascunho de Workout. O roteiro para revisão manual e os comandos reproduzíveis de validação isolada estão em `catalog.md`.

## Etapa 3 — nome de exibição

Reaproveitado `accounts.User.first_name`, já existente com limite de 150 caracteres. O modelo, o manager, a primeira migração, as dependências e a configuração das sessões foram mantidos. Não há migração nova ou operação de preenchimento/limpeza dos nomes antigos. O `.env` e os volumes não foram modificados.

| Verificação executada | Resultado |
| --- | --- |
| `docker compose exec -T backend python manage.py check --database default` | Nenhum problema |
| `docker compose exec -T backend python manage.py makemigrations --check --dry-run` | Nenhuma alteração de modelo pendente |
| `docker compose exec -T backend python manage.py test --verbosity 1` | **42 testes passaram**, incluindo os 31 anteriores e 11 novos |
| `npm run build` em `frontend/` | TypeScript e Vite concluídos no host |
| HTTP pelo proxy Vite na rede Compose | Cadastro com nome, login, PATCH do nome, nova consulta e logout concluídos |
| PATCH autenticado sem CSRF pelo proxy real | `403 / csrf_failed`; nenhuma atualização aplicada |
| Cookie de sessão e hash de senha antes/depois do PATCH | Preservados |
| Estado do Compose após os testes | Back-end e banco saudáveis; front-end em execução |

Os novos testes cobrem nome obrigatório no cadastro, vazio/só espaços/nulo/ausente, limite aceito de 150 e recusa de 151 caracteres, remoção de espaços externos, preservação de acentos, espaços internos, hífens e apóstrofos, retorno no login e na consulta, edição autenticada, recusa sem autenticação ou CSRF e origem indevida. Também cobrem rejeição de IDs, e-mail, senha e permissões no PATCH e isolamento entre dois usuários.

Uma conta antiga sem nome é criada pelo manager no teste, entra normalmente, recebe nome vazio na API e pode preencher o nome sem trocar senha, permissões, chave, conteúdo ou validade da sessão. Uma nova consulta com outro cliente usando a mesma sessão continua autenticada e retorna o nome salvo. Isso verifica persistência e compatibilidade sem alterar contas preexistentes.

O teste HTTP usou uma conta temporária criada para esse fim, enviou cadastro com `first_name: "  Gustavo  "`, confirmou o nome normalizado no login, recusou PATCH sem CSRF, salvou outro nome com acento/apóstrofo e confirmou a gravação em novo GET. Verificou que hash de senha e cookie de sessão não mudaram com a edição e exercitou novamente o logout. Apenas essa conta temporária foi removida; as contas anteriores e os volumes foram preservados. Os testes de unidade usaram o banco de teste separado do Django.

Não houve teste visual ou execução observada do React em navegador: a ferramenta retornou `The browser access host is unavailable`. A atualização imediata da saudação, os estados do editor e o foco foram implementados e passaram no build; a revisão visual/por teclado permanece manual, conforme o roteiro atualizado em `auth-testing.md`. Nenhuma funcionalidade de treino foi acrescentada.

## Etapa 2 — autenticação e paleta

Executada em 10/11/2026 no projeto existente. O modelo de usuário, o manager, os locks e a migração `accounts/0001_initial.py` foram preservados; o SHA-256 da migração foi conferido antes e depois. O `.env` e os volumes existentes foram preservados.

| Verificação | Resultado |
| --- | --- |
| Leitura de README, arquitetura, código, proxy e origens | Concluída antes das alterações |
| Django `check --database default`, nativo e no Compose | Nenhum problema |
| `makemigrations --check --dry-run`, nativo e no Compose | Nenhuma alteração de modelo pendente |
| `migrate --noinput`, nativo e no Compose | Nenhuma migração a aplicar; banco existente mantido |
| `python backend/manage.py test accounts config --verbosity 2`, nativo | 31 testes passaram com PostgreSQL 18.0 isolado |
| Teste específico do limite com cabeçalhos X-Forwarded-For distintos | Passou; o IP encaminhado não contorna a cota |
| `docker compose exec -T backend python manage.py test --verbosity 1` | 31 testes passaram com PostgreSQL 17.11 do Compose |
| `npm run build` no host | TypeScript e Vite passaram |
| `docker compose exec -T frontend npm run build` | TypeScript e Vite passaram com o código final |
| `docker compose config --quiet` | Configuração válida |
| Fluxo HTTP completo via Vite nativo e via rede do Compose | Cadastro, login, consulta privada e logout passaram com cookies e CSRF reais |
| Estado dos serviços Compose após reinício do back-end | Back-end e banco saudáveis; front-end em execução |

Os 22 testes novos e os 9 anteriores cobrem senha com hash, os quatro validadores, confirmação, campos obrigatórios, unicidade e normalização de e-mail, rejeição de privilégios administrativos, preservação dos espaços da senha, login válido/inválido/inativo com erro genérico, campos básicos de usuário, consulta privada, cookie HttpOnly, expiração e invalidação de sessão, logout somente POST, rotação de sessão/CSRF, origens confiáveis e recusadas, token ausente/incorreto, cotas e resposta interna sem detalhes sensíveis. O cliente dos novos testes usa `APIClient(enforce_csrf_checks=True)`; a proteção CSRF não foi simulada nem desativada.

No smoke HTTP, um cliente com cookie jar próprio percorreu: HTML e saúde `200`, `me` anônimo `403`, login sem CSRF `403`, cadastro `201`, `me` ainda anônimo `403`, login válido `200`, `me` autenticado `200`, logout com token anterior ao login `403`, logout com novo token `200` e `me` novamente `403`. A reutilização do cookie de sessão antigo também retornou `403`. Somente a conta temporária criada por cada smoke foi removida; as contas preexistentes foram mantidas.

No Compose, o smoke foi executado de dentro do back-end contra `http://frontend:5173`, atravessando o proxy Vite e retornando ao Django. Foram enviados `Host: localhost:5173` e `Origin: http://localhost:5173`, correspondentes ao endereço público local, para exercitar as listas reais de hosts/origens. As credenciais e os tokens temporários não foram impressos. O teste nativo usou portas alternativas 15173/18000 para preservar os serviços já abertos em 5173/8000.

O Docker estava instalado fora do PATH, em `%LOCALAPPDATA%/Programs/DockerDesktop/resources/bin`. Foi localizado e usado com caminho absoluto: Engine 29.6.2 e Compose 5.3.1. Os contêineres já existiam e foram reutilizados; não houve remoção ou recriação do banco/volumes. O back-end foi reiniciado porque seu autoreload havia parado ao detectar uma configuração antes de o novo módulo terminar de ser criado. As verificações posteriores e o fluxo HTTP passaram.

### Contraste calculado

Razões calculadas com luminância relativa sRGB e fórmula WCAG `(L_clara + 0,05) / (L_escura + 0,05)`:

| Uso | Razão |
| --- | --- |
| Texto principal / fundo | 17,06:1 |
| Texto principal / cartão | 13,98:1 |
| Texto secundário / cartão | 9,85:1 |
| Texto do botão principal normal / azul | 4,94:1 |
| Texto do botão principal hover | 6,41:1 |
| Texto do botão principal pressionado | 8,34:1 |
| Texto desabilitado / fundo desabilitado | 6,97:1 |
| Link e contorno de foco / cartão | 6,83:1 |
| Link hover / cartão | 8,77:1 |
| Borda de campo/botão / cartão | 3,07:1 |
| Borda de campo/botão / fundo | 3,75:1 |
| Sucesso / seu fundo | 10,07:1 |
| Erro / seu fundo | 8,15:1 |
| Aviso / seu fundo | 10,65:1 |

O foco usa contorno de 3 px afastado 4 px do componente, contrastando com o cartão/fundo ao redor. O estado desabilitado mantém cores explícitas, sem reduzir a opacidade do texto. As combinações de texto verificadas superam 4,5:1; bordas e foco superam 3:1 nos fundos adjacentes. Isso não substitui auditoria visual e de acessibilidade da interface renderizada.

### Limitações desta etapa

- O host de acesso automatizado ao navegador estava indisponível (`The browser access host is unavailable`). Não houve inspeção visual em desktop/celular, navegação por teclado real, execução do React observada em navegador ou teste em aparelho físico. O build e o fluxo HTTP não comprovam esses comportamentos visuais; use o roteiro de `auth-testing.md`.
- Não foi executado o Insomnia nesta máquina; o documento entrega um roteiro manual. Cookies e CSRF foram exercitados pelos clientes HTTP e pelos testes Django.
- HTTPS real, terminação TLS, cabeçalhos de proxy de produção e cookies Secure em navegador de produção não foram testados. Estão configurados/documentados para a etapa de produção.
- A suíte comprova cotas básicas sequenciais; não comprova resistência a ataques, limites distribuídos ou concorrência. O cache local é uma limitação conhecida.

Os processos temporários nativos e o cluster isolado usados pela validação foram encerrados, preservando seus arquivos em `.local/`. O Compose existente permanece em execução para uso local. Não foram implementados recuperação de senha, verificação de e-mail ou CRUD de treinos.

## Etapa 1 — estrutura inicial (registro histórico)

Validação inicial realizada em 10/11/2026, no Windows. Naquele momento a pasta estava vazia e o Docker não estava disponível ao executor. As limitações abaixo descrevem aquela entrega, não substituem os resultados da etapa 2 acima.

### Resultados

| Verificação executada | Resultado |
| --- | --- |
| Consulta de compatibilidade nas documentações oficiais e metadados PyPI/npm | Versões compatíveis e fixadas |
| Consulta das imagens oficiais no registro Docker | Tags existentes; digests fixados nos Dockerfiles e Compose |
| Instalação Python com o lock e `--require-hashes` | Concluída |
| `python -m pip check` | Nenhuma dependência incompatível |
| `python backend/manage.py makemigrations accounts --noinput` | Gerou `accounts/0001_initial.py` com o usuário personalizado |
| `python backend/manage.py migrate --noinput` | Todas as migrações aplicadas em um banco PostgreSQL vazio e isolado |
| `python backend/manage.py check --database default` | Nenhum problema encontrado |
| `python backend/manage.py makemigrations --check --dry-run` | Nenhuma alteração pendente |
| `python backend/manage.py test accounts config --verbosity 2` | **9 testes passaram**; banco de teste criado e removido pela suíte |
| `npm install --no-fund` | Lock gerado; auditoria npm não reportou vulnerabilidades |
| `npm ci --no-fund --prefer-offline` | Instalação reproduzida a partir do lock; auditoria sem vulnerabilidades reportadas |
| `npm run build` | TypeScript e build Vite concluídos |
| `docker-compose.exe config --quiet` | Configuração aceita pelo validador oficial Compose 5.7.0 |
| HTTP direto em `:8000/api/health/` | `200 {"status":"ok"}` |
| HTTP em `:5173/api/health/`, pelo proxy Vite | `200 {"status":"ok"}` |
| HTTP em `:5173/` | Página HTML servida com status 200 |
| Banco isolado temporariamente parado | API direta e proxy retornaram `503 {"status":"unavailable"}` |
| Banco isolado iniciado novamente | Proxy voltou a retornar `200 {"status":"ok"}` |

Os testes cobrem identificação e autenticação por e-mail, normalização, hash de senha, e-mail obrigatório, unicidade sem distinção de caixa no PostgreSQL, permissões de superusuário, criação de usuário pelo formulário do admin sem `username`, leitura pública da saúde, erro genérico de banco e rejeição de escrita nesse endpoint.

Os comandos Python usaram `.venv/Scripts/python.exe`, com Python 3.13.18 e as dependências do lock. Para acessar o banco de validação, as variáveis foram ajustadas somente nos processos de teste: host `127.0.0.1`, porta `15432` e banco/usuário `gymtc_validation`. Nenhum banco preexistente foi usado ou alterado. O banco de teste da suíte foi `test_gymtc_validation`.

### Limitações verificadas

- Não havia Docker CLI/Engine disponível no ambiente de execução. Foi baixado apenas o executável oficial de Compose para validar a configuração sem daemon. **Não foram executados `docker compose build` nem `docker compose up`**, portanto os contêineres, os bind mounts e a rede Docker ainda precisam ser verificados em uma máquina com Docker Desktop funcionando.
- A comunicação real foi verificada com Django e Vite como processos locais e um cluster separado do PostgreSQL **18.0** já disponível na máquina. O Compose fixa PostgreSQL **17.11**; ambos são compatíveis com o Django escolhido, mas a imagem 17.11 não foi executada nesta máquina.
- O front-end foi compilado com Node **22.21.0** e npm **10.9.4** disponíveis no host. A imagem Docker fixa Node **22.23.4**, da mesma linha e dentro dos requisitos das dependências, mas essa imagem não foi executada.
- A validação visual foi interrompida pelo Computer Use porque a ferramenta não conseguiu determinar a URL atual do navegador no Windows com confiança. Não houve inspeção visual, teste em viewport móvel ou teste em celular físico. Servir o HTML por HTTP não comprova a renderização no navegador; os estados React de sucesso/falha foram implementados, mas não observados visualmente.

Foram deixadas ferramentas e arquivos de validação apenas em `.local/` e `.venv/`, ambos ignorados pelo Git. O `.env` local foi criado com valores aleatórios e também é ignorado; `.env.example` contém apenas exemplos. Os servidores temporários de validação foram encerrados ao final, preservando os arquivos do cluster isolado. Nenhum serviço PostgreSQL preexistente foi parado.

### Conferência com Docker

Os comandos de inicialização e migração estão no README. Com os serviços em execução, a conferência restante pode ser feita assim:

```powershell
docker compose ps
docker compose exec backend python manage.py check --database default
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py test
docker compose exec frontend npm run build
curl.exe http://localhost:5173/api/health/
```

Depois, abrir `http://localhost:5173` no navegador e verificar a página nas larguras de celular. Nenhum comando de remoção de volumes faz parte dessa validação.
