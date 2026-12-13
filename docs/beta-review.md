# Revisão do beta do Iron Book

## Versão revisada

A revisão partiu de `origin/main` em `d19259e`. A branch remota `feat/iron-book-online-beta` estava em `064cc9b`, com conteúdo idêntico ao da `main`. A `main` inclui dois commits de integração adicionais. Os PRs antigos que ainda apareciam abertos (#6 a #12) já eram ancestrais da `main`. O PR de cardio (#14) já estava integrado.

No site público, `/api/health/` respondeu 200 e a raiz entregou `index-D0bHJKy9.js`, `index-BT-DyU2a.css` e `iron-book-icon-BVHlV4xH.png`, os mesmos nomes com hash de conteúdo do build conhecido de `064cc9b`. O SHA exato do deploy exige consulta ao painel do Render. A consulta de disponibilidade da recuperação de senha respondeu `available: false` com a mensagem de indisponibilidade. A primeira tentativa de acessar o site excedeu o prazo e as consultas seguintes responderam. O plano Free pode suspender o serviço após inatividade. [Comportamento do Render Free](https://render.com/docs/free#spinning-down-on-idle)

## Problemas corrigidos

| Problema | Como reproduzir e causa | Correção e validação |
| --- | --- | --- |
| Criação duplicada de ficha ou cardio | Deixe o POST chegar ao Django e interrompa a entrega da resposta. A tela mantém os campos, mas antes cada nova tentativa criava outra linha. O bloqueio de clique valia apenas enquanto o primeiro envio estava em andamento. | Cada formulário conserva sua chave de criação durante as tentativas. O backend verifica a chave, o usuário e o conteúdo dentro de uma transação. Reenvio idêntico retorna o mesmo registro. O uso da mesma chave com dados modificados retorna 409 e indica que o registro já existe. Confirmado no Edge com cliques repetidos e interrupção depois do 201. Os testes Django conferem o ID, CSRF, validação e isolamento da chave. |
| Perda de valores de série ao reabrir | Digite carga e repetições, interrompa a conexão antes de o PUT chegar e feche ou recarregue. O rascunho existia só na memória da tela. | Os campos ainda não confirmados ficam no armazenamento do navegador, separados por conta e sessão. Ao reabrir o treino, o app recupera esses valores, verifica a revisão do servidor e tenta salvar quando compatível. Uma revisão divergente exige conferência antes de carregar a versão salva. O rascunho é removido quando a última edição é confirmada ou quando a sessão é encerrada neste dispositivo. No Edge, bloqueei o PUT, confirmei a mensagem e o banco sem a série, recarreguei e conferi a persistência após salvar e entrar novamente. |
| Conteúdo da conta anterior após trocar de usuário em outra aba | Deixe Fichas aberto em uma aba. Na segunda aba, saia e entre com outra conta. Volte à primeira. A verificação atualizava o usuário sem desmontar as telas com os dados antigos. | As telas autenticadas e o menu agora são remontados ao mudar o ID do usuário. No Edge, a primeira aba mostrou a lista vazia da segunda conta após conferir a sessão. A segunda conta recebeu 404 ao consultar os IDs de ficha, sessão e cardio da primeira. |
| APK podia solicitar novo login ao fechar logo após entrar | Em uma sessão recém-criada, vá à tela inicial, aguarde pouco mais de um segundo, encerre o processo do app e reabra. Na reprodução, a WebView perdeu o cookie persistente antes de escrevê-lo em disco. | O Android grava os cookies da WebView em `MainActivity.onStop`. A expiração de oito horas continua definida no Django, assim como a invalidação ao sair. A variante isolada corrigida manteve a autenticação nesse mesmo teste no emulador Android 35. [API CookieManager.flush](https://developer.android.com/reference/android/webkit/CookieManager#flush()) |
| Requisições falhavam em WebViews sem métodos recentes de cancelamento | Abra o app onde `AbortSignal.any()` ou `AbortSignal.timeout()` não existem. A falha acontecia antes de a requisição ser enviada. | O cliente combina cancelamento e prazo de 12 segundos com `AbortController` e mantém o prazo durante a leitura da resposta. O teste JavaScript remove os dois métodos, consulta o catálogo e confirma o cancelamento pelo chamador. |
| Limite de cadastro e login compartilhado atrás do proxy | Em um ambiente atrás de proxy, várias pessoas passam pelo mesmo endereço de conexão. A auditoria local atingiu cinco cadastros no mesmo limite. O Django usava o endereço do socket, que no Render é o do proxy. | No Render, a aplicação usa o endereço fornecido pelo ingresso HTTPS quando `CF-Connecting-IP` e `True-Client-IP` são IPs válidos e coincidem. Sem esse par, mantém o endereço do socket e seus limites. `X-Forwarded-For` enviado pelo cliente continua ignorado. Testes simulam visitantes diferentes pelo mesmo proxy e a rejeição de cabeçalhos inconsistentes. Falta conferir a entrega desses cabeçalhos no serviço após o deploy. [Comportamento do proxy e cabeçalhos do Render](https://render.com/articles/how-to-proxy-analytics-through-your-own-domain#forwarding-the-headers-your-vendor-needs) |
| Dependências com avisos de segurança | A versão fixada do Django tinha sete avisos no PyPI. O `npm audit` apontou três alertas nas dependências de desenvolvimento do Capacitor CLI. | O Django foi atualizado para 5.2.20, dentro da LTS, com os hashes do PyPI. O lock do npm foi atualizado para corrigir `cross-spawn` e `minimatch`; o `tar` foi fixado em 8.1.7 somente no Capacitor CLI, mantendo o Node 22. A auditoria integral do npm voltou a zero alertas e a preparação Android passou. [Notas do Django 5.2.20](https://docs.djangoproject.com/en/5.2/releases/5.2.20/) |

O armazenamento local de séries é um rascunho do próprio navegador. A gravação confirmada no servidor é o que aparece nos outros aparelhos. A chave de criação cobre reenvios do mesmo formulário aberto. Abrir um formulário novo inicia uma nova operação.

## Validações em ambiente isolado

O ambiente usou PostgreSQL 17, armazenamento S3 de teste, HTTPS local e o mesmo build Docker do deploy. Cadastros, treinos, cardio, fotos e GIFs reais do beta permaneceram fora desse ambiente.

- **Django:** 261 testes passaram, incluindo CSRF real, validação de entradas, isolamento, mídia privada, edição de perfil, histórico, revisão de séries, concorrência na sessão, mudança de semana e os testes novos de reenvio e limitação. O teste de migração anterior passou a consultar os modelos da versão do esquema em teste e a restaurar todas as migrações no fim.
- **Migrações e dependências:** `workouts/0005_creation_keys` foi aplicada no ambiente isolado. `migrate --check`, `makemigrations --check --dry-run` e `pip check` passaram. `check --deploy --database default` em `config.beta` apontou apenas `security.W021` pela ausência de HSTS preload. O beta envia HSTS e mantém o preload fora da configuração.
- **Frontend:** `npm ci`, `npm run build` e seis scripts de teste em `frontend/tests` passaram.
- **Edge automatizado em 393 px com toque simulado e em desktop de 1280 px:** seleção e reordenação de exercícios, ajuste de meta, ficha vazia, salvar e reabrir, rotina e descanso, histórico após editar a rotina, ordem de Tab e foco visível, Escape e retorno do foco, sem rolagem horizontal nas telas verificadas. Esses testes usaram a API real do ambiente isolado.
- **Edge com duas contas em 393 px:** cadastro, login, edição de nome, logout, cookies de sessão, carregamento lento e lista vazia, arquivamento e reativação de ficha, recuperação de série depois de perder a conexão, finalização e histórico após relogin, catálogo com busca e filtros, GIF autorizado, 404 em mídia pendente e troca de conta em outra aba.
- **Estados da rotina no Edge de 393 px:** Iniciar treino, Continuar treino, Treino finalizado e resumo da série, inclusive após sair e entrar. A passagem para a semana seguinte foi testada na suíte Django com datas fixas.
- **Perfil no Edge de 1280 px:** envio e enquadramento de foto, exibição no cabeçalho e no perfil após recarregar, cancelamento de novo ajuste e bloqueio da URL para acesso anônimo.
- **Cardio em ambas as larguras:** 30 minutos de corrida e 5 km renderam 6:00 min/km. A edição para 35 minutos refletiu 7:00 min/km e atualizou total e gráfico sem recarregar. Excluir zerou o total. O histórico de musculação permaneceu acessível pela aba Progresso.
- **Emulador Android 35:** APK de QA com uma origem HTTPS local e conta isolada. Foram verificados login, gravação de 23 kg × 9 repetições, bloqueio e desbloqueio de tela, reabertura, finalização, histórico e leitura de cardio. O teste de encerramento logo após novo login perdeu o cookie na variante anterior e manteve a sessão na corrigida.
- **APK online:** o Gradle montou `app.ironbook.mobile.beta` com a correção nativa. O pacote gerado em `.local/android-artifacts/beta-review/Iron-Book-beta-review.apk` aponta para `https://iron-book-beta.onrender.com`, tem HTTP desativado e a mesma assinatura do APK anterior. O teste autenticado deste relatório usou a variante isolada do emulador.

## Validação em produção

O PR #15 foi integrado em `main` e `feat/iron-book-online-beta` no commit `eb66c33fe854c61238f1ce30162719d498b5f87e`. Após o deploy manual informado pelo responsável, o Render serviu `index-DA0uJtTu.js`, o frontend da revisão. `/api/health/` retornou 200 com `status: ok` e `/api/auth/password/reset/` retornou 200 com `available: true`. A tabela `django_migrations` do Supabase do beta confirmou `workouts/0005_creation_keys` aplicada em 13 de dezembro de 2026 às 11h42 (Brasília). Falta confirmar o SHA diretamente no deploy **Live** do Render.

Em 13 de dezembro de 2026, o pedido de recuperação recebeu HTTP 200 em produção. O responsável confirmou o recebimento do e-mail, a abertura do link HTTPS do Iron Book, a definição de uma nova senha, o login com a nova senha, a rejeição da senha anterior e a invalidação do link usado. A confirmação ocorreu na caixa de entrada e na conta do responsável, sem compartilhar senha ou link.

## Pendências de liberação

1. Confirme o SHA do deploy **Live** em **Render → iron-book-beta → Deploys**.
2. Em uma conexão de teste sem tentativas recentes, envie no máximo seis cadastros vazios com CSRF válido. Esperam-se cinco respostas HTTP 400 por campos faltando e depois uma HTTP 429 por limite atingido. Pare no primeiro 429. Na segunda conexão, como 4G/5G com Wi-Fi desligado, repita uma única vez. Espera-se HTTP 400. O teste usa requisições inválidas e não cria contas.

### Android físico pelo 4G/5G

| Verificação | Resultado |
| --- | --- |
| Entrar, fechar o APK e reabrir logo após o login | Aguardando teste físico |
| Registrar uma série e conferir a confirmação de salvamento | Aguardando teste físico |
| Bloquear a tela e retomar o treino | Aguardando teste físico |
| Digitar durante a perda de sinal e recuperar a série ao reconectar | Aguardando teste físico |
| Finalizar e encontrar a sessão no histórico após sair e entrar | Aguardando teste físico |

O APK online aponta para o mesmo site HTTPS e recebe o frontend publicado ao abrir. O deploy aplica a correção web e a migração aditiva. A atualização do APK aplica a persistência nativa do cookie. O modo Wi-Fi usa seu servidor local.
