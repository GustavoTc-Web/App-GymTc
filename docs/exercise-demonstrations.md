# Grupos musculares e demonstrações

## Base e preservação de dados

O agrupamento, as demonstrações e a revisão de permissões dos PRs #1–#4 já estão integrados na `main`. A atualização de desenvolvimento local usa `feat/local-pending-demonstrations`, criada da main em `c01ac30c58e19caa01d8dfa321f03fc1c0e8bbcf`. Os registros históricos das entregas estão em `validation.md`. Esta tarefa não faz merge nem deploy.

**Modo local:** com `DJANGO_DEBUG=true` e `DJANGO_ALLOW_PENDING_DEMONSTRATIONS=true`, pendentes podem ser vistas no app sem preencher créditos, mantendo autenticação/validações/status. O Compose local habilita a opção; fora desse modo, vale a publicação descrita abaixo. Veja [comandos e roteiro de desenvolvimento](local-demonstrations.md).

Nenhum catálogo foi importado/substituído nem recebeu mídias de teste. Os testes usam banco e arquivos temporários separados. A migração de revisão foi aplicada ao Compose local depois de comparar as colunas existentes e o conteúdo de mídia antes/depois; os resultados estão em `validation.md`.

As demonstrações usam os cinco campos opcionais de `exercises/0002`. A revisão acrescentou `exercises/0003_exercise_media_review_status_and_more.py`: novo status, com padrão **Permissão pendente**, e textos de ajuda. **Na aplicação dessa migração, todos os registros anteriores recebem pending, inclusive mídias com origem e licença preenchidas.** Não há inferência de autorização, cópia/renomeação/remoção de arquivos ou alteração dos campos anteriores. Fora do modo local, o botão permanece desabilitado até autorização explícita. Exercícios sem mídia também começam pendentes, sem mudar sua disponibilidade para treinos. Esta atualização não cria migração nem altera status em massa.

## Revisão da permissão no Admin

- **Permissão pendente:** padrão inicial. Permite salvar arquivo ou link com origem/licença vazias para organizar. Continua validando formato, extensão, tamanho, assinatura, MIME, provedor e exclusividade entre arquivo/link. Fora da exceção explícita de desenvolvimento local, é um rascunho não publicado no app.
- **Uso autorizado:** exige origem/autoria e licença/permissão não vazias, incluindo referência para conferência. **O administrador é responsável por verificar** a correspondência do exercício, a fonte e a autorização. O sistema valida o preenchimento; não verifica juridicamente a permissão e não deduz autorização de um link público.
- Ao substituir uma mídia, o administrador deve revisar novamente a permissão e selecionar **Permissão pendente** enquanto não tiver confirmado a nova. Status e créditos são campos explícitos, não um resultado automático de análise de arquivo.
- A listagem mostra **Revisão da permissão** e **Mídia cadastrada**, com filtro por status. O segundo indica presença de arquivo/link, inclusive pendentes; não significa uso autorizado.
- Depois de salvar, **Visualizar mídia salva no Admin** abre uma página de prévia com player nativo/ GIF, status e créditos, sem exigir créditos para pendentes. O link de arquivo atual também usa a rota administrativa. A prévia permite somente GET/HEAD e exige usuário ativo/staff com permissão de visualizar ou alterar o exercício; não basta `is_staff`.
- Ser staff não libera pendentes nas rotas comuns. Fora do modo local, só a prévia administrativa as entrega; marcar como pendente novamente bloqueia novas requisições no app, inclusive por URLs anteriores, sem apagar arquivo/histórico. No modo local, a liberação é pela configuração de desenvolvimento para todos os usuários autenticados, não pelo papel staff. O bloqueio de publicação vale para o app, não para cópias já obtidas ou para URLs públicas no provedor externo.

## Organização e uso

Catálogo e seletor compartilham `ExerciseCatalog` e `ExerciseGroups`. Seções nativas `details`/`summary` começam recolhidas, com nome e contagem. Enter/Espaço alternam a seção; o navegador anuncia seu estado expandido. Ambos usam linhas compactas com nome, equipamento e **Ver execução** sempre visível. O seletor também oferece **Adicionar** ao lado. Sem demonstração disponível, Ver execução fica desabilitado com **Demonstração ainda não cadastrada**.

`muscle_groups` e `equipment` continuam derivados das escolhas originais do modelo. A API acrescenta `muscle_group_sections`, uma composição visual: **Pernas** contém `quadriceps`, `hamstrings`, `glutes`, `calves` e `adductors`. Os rótulos das subdivisões vêm de `muscle_groups`. Nenhum código armazenado é alterado; os demais grupos são preservados. Uma classificação legada desconhecida também ganha sua seção, em vez de desaparecer. Sem filtro, grupos sem exercícios mostram zero; com filtro, aparecem os grupos com resultado, inclusive as subdivisões de Pernas.

A busca continua global, aplicada no PostgreSQL junto dos filtros de grupo/equipamento ao pressionar **Buscar** ou Enter. As contagens usam a lista filtrada completa, sem paginação. Aplicar critérios abre as seções com resultados; **Limpar busca e filtros** retorna à lista recolhida. Cada seção pode ser fechada manualmente. Buscar, filtrar, expandir e consultar mídia preservam o estado do editor de fichas.

## Armazenamento e entrega

Escolha: `FileField` no filesystem com **volume nomeado `exercise_media`**, montado em `/data/media` no backend. É uma solução pequena, adequada ao Compose de desenvolvimento já existente, sem conta de nuvem, CDN ou dependência nova. O Dockerfile prepara o diretório com permissão para o usuário `app`; o Compose define `DJANGO_MEDIA_ROOT=/data/media`. Arquivos não ficam na camada descartável do contêiner. Fora do Docker, o padrão é `backend/media/`, ignorado pelo Git, ou um diretório persistente definido por `DJANGO_MEDIA_ROOT`.

O banco guarda somente o caminho relativo do arquivo. Os nomes são UUIDs e não usam o nome do exercício nem caminhos fornecidos no upload. `backend/media/` é ignorado pelo Git e pelo contexto de build. Não versione arquivos nem copie volumes do notebook para esta nuvem.

A entrega comum usa `/api/exercises/{id}/media/`, com autenticação por sessão, MIME explícito, `nosniff`, sem cache e suporte a um intervalo de bytes (HTTP 206/416). Essa rota e `/api/exercises/{id}/demonstration/` verificam a mesma propriedade `has_demonstration`: **Uso autorizado** com mídia/créditos, ou mídia pendente na exceção local com DEBUG e a opção ligados. Fora da exceção, pendentes retornam **404 antes de abrir o arquivo**, inclusive em HEAD e Range, e catálogo/fichas/sessões informam false. No modo local, informam true e entregam detalhes/bytes sem exigir créditos. O exercício continua disponível para treino nos dois modos.

As rotas `/admin/exercises/exercise/{id}/demonstration-preview/` e `.../demonstration-preview/media/` têm autenticação/permissão do Admin e respostas sem cache. Reaproveitam `exercises/delivery.py` para os mesmos MIME/Range/fechamento de stream, sem relaxar a entrega comum. O player externo é permitido somente para o provedor já validado; a prévia envia `Referrer-Policy: no-referrer`.

Não há `static(...MEDIA_ROOT...)`, rota pública `/media/` ou alias para arquivos de mídia em `config/urls.py`. O Vite só encaminha `/api/` ao Django e não monta `exercise_media`; não há pasta pública contendo essas mídias no frontend. No Compose, somente o backend monta o volume. Caminhos arbitrários no Vite podem devolver o HTML da SPA com status 200; isso não significa entrega de arquivo. **Não adicione alias público, cópia para frontend/public, bucket público ou rota estática para MEDIA_ROOT**, pois isso contornaria a revisão. As permissões do catálogo continuam: leitura para autenticados e manutenção pelo Admin com CSRF. Demonstrações autorizadas de exercícios inativos vinculados continuam acessíveis.

**Backup:** salve o PostgreSQL e o conteúdo do volume `exercise_media` juntos; restaure ambos mantendo os caminhos relativos. O nome concreto do volume depende do nome do projeto Compose (normalmente `gymtc_exercise_media`). Preserve esse nome e os volumes existentes ao atualizar. `docker compose down` sem remoção de volumes preserva banco e arquivos. Não use remoção de volumes como atualização. Restaurar só o banco não restaura os arquivos.

Trocar/limpar uma mídia no Admin não apaga automaticamente o arquivo anterior: isso evita perdas e mantém backups recuperáveis. Uma eventual limpeza de arquivos sem referência exige inventário/backup e revisão manual. O Admin mostra o arquivo atual por um link autenticado.

Para produção futura, o filesystem deve continuar persistente e receber backup; múltiplas réplicas precisarão de armazenamento compartilhado/objeto e entrega autenticada apropriada. O `runserver` atual não é um servidor de mídia de alta escala. Não foi realizado deploy.

## Formatos, validação e limites

Escolha **um arquivo ou um link**, ambos opcionais:

- GIF: até **8 MiB**, extensão `.gif` e MIME `image/gif`.
- Vídeo: até **20 MiB**, `.mp4`/`video/mp4` ou `.webm`/`video/webm`. Use clipes curtos; prefira MP4/H.264 compatível com os navegadores de destino.
- A validação verifica extensão, tamanho, MIME informado no upload e assinatura binária do contêiner. MP4 aceita as marcas usuais `isom`, `iso2`, `mp41`, `mp42`, `avc1` e `M4V `; WebM exige cabeçalho EBML com DocType WebM. SVG, HTML, arquivos vazios e tipos divergentes são recusados. O limite de memória de upload é 1 MiB; arquivos maiores usam o temporário do Django.
- Não há transcodificação, inspeção técnica do movimento, medição automática de duração, análise completa de codecs ou antivírus. A reprodução real deve ser revisada no navegador; um arquivo corrompido/codec incompatível pode passar pela assinatura e falhar no player. A interface mantém o fluxo utilizável se isso ocorrer. Os limites de tamanho não são uma cota total de disco; mantenha uploads no Admin e monitore o volume. Limites de corpo na borda devem ser configurados na futura infraestrutura de produção.
- Links: somente **HTTPS**, host exato `upload.wikimedia.org` e caminho de arquivo original `/wikipedia/commons/<hash>/<hash>/<nome>.mp4` ou `.webm`. Credenciais, portas explícitas, parâmetros de consulta, fragmentos, outros hosts/esquemas, páginas de vídeo e HTML de incorporação são rejeitados. A URL é validada novamente na leitura. Copie o endereço do **arquivo original** do Wikimedia Commons; a página `commons.wikimedia.org/wiki/File:...` e os caminhos de transcodificação não são suportados.
- O servidor não baixa links remotos. O navegador usa o mesmo player nativo para o link direto, com controles e sem autoplay. Tipos/tamanhos de uploads são validados localmente; tamanho e codecs do arquivo remoto não são inspecionados previamente pelo servidor. Falhas do provedor/arquivo permanecem recuperáveis. A conexão externa só ocorre quando a reprodução é solicitada.
- YouTube/Vimeo e outros players em iframe não são aceitos nesta entrega. A revisão de teclado confirmou que documentos de outra origem podem reter Escape, impedindo o fechamento consistente pelo app. Links diretos de um provedor explícito permitem controles nativos e foco sob controle da aplicação, sem scripts/HTML de terceiros. A licença de cada arquivo do Commons ainda precisa ser verificada; o provedor não estabelece, por si só, correspondência ou permissão para o exercício.

**Origem/autoria** e **Licença ou permissão de uso** são obrigatórias para marcar **Uso autorizado**; pendentes podem deixar esses campos vazios. Guardam texto com referência verificável, não uma permissão presumida pelo aplicativo. A descrição textual da execução é opcional (até 5.000 caracteres), tratada como texto, sem HTML. Informar somente descrição ou preencher créditos não autoriza nem libera automaticamente a reprodução na publicação normal.

## Modal e histórico

O catálogo, o seletor e o treino sempre mostram **Ver execução**. Se `has_demonstration` for falso, o botão é desabilitado com **Demonstração ainda não cadastrada**; se verdadeiro, abre o modal. A política também é aplicada no servidor. Há um único modal/player na aplicação, renderizado fora de formulários e painéis ocultos. Usa `dialog.showModal`, título acessível, botões de fechar, Escape, ciclo de Tab/Shift+Tab e devolução do foco ao acionador. Vídeos usam controles nativos e `playsInline`, sem autoplay. GIF tem **Reproduzir GIF** e **Parar GIF**; parar remove a imagem, e reproduzir reinicia. Ao fechar, o vídeo é pausado e o player/imagem é removido. Cliques de demonstração usam type=button e não se propagam para seleção/submissão.

A lista não inclui URLs de mídia. Os detalhes e a mídia só são solicitados após abrir a demonstração; o vídeo usa `preload=none` e o GIF só carrega após **Reproduzir GIF**. Não há players ou animações técnicas pré-carregados na listagem. Falhas de detalhes/arquivo mostram mensagem e permitem fechar e seguir; texto e créditos permanecem disponíveis quando os detalhes chegaram.

Sessões têm uma referência somente de leitura `demonstration_exercise` com ID, nome atual e disponibilidade do exercício de origem. É conteúdo **atual do catálogo**, separado dos campos históricos `exercise_name`, equipamento, prescrição, repetições e cargas. Associar/trocar/remover mídia não escreve em planejamento, sessão ou série. Se a origem estiver ausente em sessão antiga, a referência é `null` e o botão aparece desabilitado; os demais campos históricos continuam visíveis. Nenhuma migração nova de `workouts` é necessária.

## Atualizar no notebook

Faça backup do banco e das mídias existentes. Preserve `.env`, nome do projeto Compose e volumes. Use `feat/local-pending-demonstrations` para testar o novo modo ou a versão integrada posteriormente. Os comandos para ativar/desativar a exceção estão em [local-demonstrations.md](local-demonstrations.md). Na raiz:

```powershell
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate --plan
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d
docker compose exec backend python manage.py check --database default
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py migrate --check
docker compose exec backend python manage.py showmigrations exercises workouts
```

Aplique migrações, não recrie o banco, não importe fixtures, não use `flush`, não substitua catálogo e não use `--fake`. Migrações aplicadas anteriormente são reconhecidas normalmente. Confirme os mesmos exercícios/IDs, arquivos, fichas e histórico. Após `0003`, filtre pendentes no Admin e revise cada mídia antes de autorizar: não execute atualização em lote baseada só em créditos preenchidos.

## Roteiro manual no Django Admin

Este roteiro verifica a **publicação normal**, com `DJANGO_ALLOW_PENDING_DEMONSTRATIONS=false`. Para assistir pendentes no desenvolvimento, siga o roteiro específico de `local-demonstrations.md`.

1. Entre em `http://localhost:8000/admin/` com uma conta que tenha permissão de alterar exercícios. Abra **Exercícios** e **edite um registro existente**; não crie outro para acrescentar a mídia.
2. Confira nome, equipamento e grupo muscular originais. Escolha um vídeo/GIF que corresponda exatamente ao exercício e ao equipamento. A presença de um link público, isoladamente, não comprova autorização de uso.
3. Selecione **Permissão pendente**, envie um arquivo ou informe um link suportado, sem origem/licença, e salve. Não preencha arquivo e link juntos. Para trocar arquivo por link, marque **Limpar arquivo**; para trocar link por arquivo, apague o link anterior.
4. Abra a prévia administrativa e confirme status/player. Na listagem, filtre pendentes. Em outra janela/perfil, entre no app com usuário comum: o exercício deve continuar listado, sem botão de execução. Tente diretamente `/api/exercises/{id}/demonstration/` e `/api/exercises/{id}/media/`: 404, inclusive para arquivo já enviado. A URL da prévia administrativa também não pode entregar o rascunho a esse usuário.
5. Tente salvar **Uso autorizado** sem créditos: deve haver erro. Depois de verificar realmente a permissão, informe origem e licença/permissão, selecione autorizado e salve. Confira o mesmo ID e arquivo; o app deve liberar a demonstração. Volte para pendente e confirme o bloqueio das URLs antigas, sem remover o arquivo. Não invente atribuições para passar na validação.
6. Confira ficheiros, fichas, sessão e histórico preservados. Repita com link e upload. Teste em celular/desktop quando disponível. Para remoção, limpe arquivo/link e salve: isso não apaga automaticamente o arquivo físico antigo. Arquivo ausente no disco gera erro recuperável, sem exigir apagar o exercício.

**Conteúdo pendente:** o proprietário precisa fornecer/selecionar mídias exatas e autorizadas para seu catálogo real, com origem, licença/permissão e eventual texto técnico revisado. Não houve fonte verificada que permitisse preparar uma proposta de associação exata sem acesso ao catálogo do notebook. Não foram inventadas associações, URLs ou licenças, nem usadas animações geradas por IA como demonstrações. Padrões de cores/samples e links sintéticos usados nos testes não são conteúdo técnico e não foram associados a registros normais.

## Revisão manual e testes

- Abra o catálogo: grupos recolhidos, contagem total correta e Pernas subdividido. Abra/feche com Enter/Espaço. Busque globalmente e combine filtros; compare as contagens dos resultados e limpe os critérios.
- No editor, digite nome/descrição, acrescente um exercício e altere séries. Busque, filtre, expanda e abra/feche mídia. Confirme que tudo permanece no formulário; salve e recarregue.
- No modal, use Tab/Shift+Tab, Escape e botões. Confira retorno ao acionador, play/pause/posição do vídeo, iniciar/parar GIF e ausência de players após fechar. Simule arquivo ausente ou rede offline em dados isolados.
- Em uma sessão, digite carga e repetições, abra uma demonstração e volte. Confirme salvamento, conclusão e histórico. Verifique também exercícios sem mídia e sessões cuja origem esteja ausente.
- Repita em celular simulado e, antes de uso amplo, em aparelho físico e navegadores de destino.

```powershell
docker compose exec backend python manage.py test
docker compose exec frontend npm run build
docker compose config --quiet
```

Os testes criam somente banco/arquivos temporários isolados. Os testes transacionais reaplicam as migrações sobre registros antigos preenchidos, incluindo arquivo e link com créditos: com `0003`, todos ficam pendentes, com colunas anteriores e bytes preservados. As validações existentes de formato, tamanho, links e Range permanecem cobertas. Resultados reais e limites estão em [validation.md](validation.md).
