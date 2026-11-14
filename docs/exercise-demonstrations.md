# Grupos musculares e demonstrações

## Base e preservação de dados

Esta entrega parte de `feat/workout-session-recording`, commit `5fccdcaf2e81a0e07d0c1fde788b2cd90542e03f`. Na conferência de 13/11/2026, o [PR #1](https://github.com/GustavoTc-Web/App-GymTc/pull/1) estava **aberto, não integrado**. O PR desta entrega tem essa branch como base para mostrar somente a alteração incremental; depende do #1. Depois da integração do #1, a base deverá ser ajustada para `main` e as verificações repetidas. Esta tarefa não faz merge nem deploy.

O banco do notebook não está disponível neste ambiente. **Nenhum exercício local recebeu mídia**, nenhum catálogo foi importado/substituído e não houve criação de exercícios no banco normal. Conteúdo sintético existe somente nos bancos separados dos testes.

A única migração nova é `exercises/0002_exercise_demonstration_file_and_more.py`: acrescenta cinco campos opcionais com valores inicialmente vazios. Não há migração de dados, troca de IDs, reclassificação, recriação de tabelas antigas nem alteração de fichas, sessões ou séries. A migração de sessões do #1 também é necessária para quem vier de `main`.

## Organização e uso

Catálogo e seletor compartilham `ExerciseCatalog` e `ExerciseGroups`. Seções nativas `details`/`summary` começam recolhidas, com nome e contagem. Enter/Espaço alternam a seção; o navegador anuncia seu estado expandido. O seletor usa linhas com nome, equipamento, **Adicionar** e, quando disponível, **Ver execução**.

`muscle_groups` e `equipment` continuam derivados das escolhas originais do modelo. A API acrescenta `muscle_group_sections`, uma composição visual: **Pernas** contém `quadriceps`, `hamstrings`, `glutes`, `calves` e `adductors`. Os rótulos das subdivisões vêm de `muscle_groups`. Nenhum código armazenado é alterado; os demais grupos são preservados. Uma classificação legada desconhecida também ganha sua seção, em vez de desaparecer. Sem filtro, grupos sem exercícios mostram zero; com filtro, aparecem os grupos com resultado, inclusive as subdivisões de Pernas.

A busca continua global, aplicada no PostgreSQL junto dos filtros de grupo/equipamento ao pressionar **Buscar** ou Enter. As contagens usam a lista filtrada completa, sem paginação. Aplicar critérios abre as seções com resultados; **Limpar busca e filtros** retorna à lista recolhida. Cada seção pode ser fechada manualmente. Buscar, filtrar, expandir e consultar mídia preservam o estado do editor de fichas.

## Armazenamento e entrega

Escolha: `FileField` no filesystem com **volume nomeado `exercise_media`**, montado em `/data/media` no backend. É uma solução pequena, adequada ao Compose de desenvolvimento já existente, sem conta de nuvem, CDN ou dependência nova. O Dockerfile prepara o diretório com permissão para o usuário `app`; o Compose define `DJANGO_MEDIA_ROOT=/data/media`. Arquivos não ficam na camada descartável do contêiner. Fora do Docker, o padrão é `backend/media/`, ignorado pelo Git, ou um diretório persistente definido por `DJANGO_MEDIA_ROOT`.

O banco guarda somente o caminho relativo do arquivo. Os nomes são UUIDs e não usam o nome do exercício nem caminhos fornecidos no upload. `backend/media/` é ignorado pelo Git e pelo contexto de build. Não versione arquivos nem copie volumes do notebook para esta nuvem.

A entrega usa `/api/exercises/{id}/media/`, com autenticação por sessão, MIME explícito, `nosniff`, sem cache e suporte a um intervalo de bytes (HTTP 206/416) para controles de vídeo. Não há rota pública `/media/`, exposição direta de `MEDIA_ROOT` ou necessidade de proxy adicional no Vite. As permissões do catálogo continuam: leitura para autenticados e manutenção somente no Admin com suas permissões e CSRF. Exercícios inativos usados em fichas/sessões continuam podendo ter sua demonstração consultada por usuários autenticados.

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

**Origem/autoria** e **Licença ou permissão de uso** são obrigatórias quando houver mídia. Guardam texto com referência verificável, não uma permissão presumida pelo aplicativo. A descrição textual da execução é opcional (até 5.000 caracteres), tratada como texto, sem HTML. Informar somente descrição não cria um botão de demonstração.

## Modal e histórico

O catálogo, o seletor e o treino só mostram **Ver execução** quando `has_demonstration` for verdadeiro. Há um único modal/player na aplicação, renderizado fora de formulários e painéis ocultos. Usa `dialog.showModal`, título acessível, botões de fechar, Escape, ciclo de Tab/Shift+Tab e devolução do foco ao acionador. Vídeos usam controles nativos e `playsInline`, sem autoplay. GIF tem **Reproduzir GIF** e **Parar GIF**; parar remove a imagem, e reproduzir reinicia. Ao fechar, o vídeo é pausado e o player/imagem é removido.

A lista não inclui URLs de mídia. Os detalhes e a mídia só são solicitados após abrir a demonstração; o vídeo usa `preload=none` e o GIF só carrega após **Reproduzir GIF**. Não há players ou animações técnicas pré-carregados na listagem. Falhas de detalhes/arquivo mostram mensagem e permitem fechar e seguir; texto e créditos permanecem disponíveis quando os detalhes chegaram.

Sessões têm uma referência somente de leitura `demonstration_exercise` com ID, nome atual e disponibilidade do exercício de origem. É conteúdo **atual do catálogo**, separado dos campos históricos `exercise_name`, equipamento, prescrição, repetições e cargas. Associar/trocar/remover mídia não escreve em planejamento, sessão ou série. Se a origem estiver ausente em sessão antiga, a referência é `null` e o botão não aparece; os demais campos históricos continuam visíveis. Nenhuma migração nova de `workouts` é necessária.

## Atualizar no notebook

Faça backup do banco existente antes de aplicar migrações. Preserve `.env`, nome do projeto Compose e volumes. Use a branch desta entrega (que já contém o trabalho do #1) ou a versão integrada posteriormente, conforme o estado dos PRs. Na raiz:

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

Aplique migrações, não recrie o banco, não importe fixtures, não use `flush`, não substitua catálogo e não use `--fake`. Migrações aplicadas anteriormente são reconhecidas normalmente. Confirme os mesmos exercícios/IDs, fichas e histórico antes de começar a associar mídia. Esta tarefa verificou atualização com dados antigos isolados; não teve acesso ao banco real do notebook.

## Roteiro manual no Django Admin

1. Entre em `http://localhost:8000/admin/` com uma conta que tenha permissão de alterar exercícios. Abra **Exercícios** e **edite um registro existente**; não crie outro para acrescentar a mídia.
2. Confira nome, equipamento e grupo muscular originais. Escolha um vídeo/GIF que corresponda exatamente ao exercício e ao equipamento. A presença de um link público, isoladamente, não comprova autorização de uso.
3. Em **Demonstração (opcional)**, envie o arquivo ou informe um link suportado. Não preencha ambos. Para trocar arquivo por link, marque **Limpar arquivo**; para trocar link por arquivo, apague o link anterior.
4. Informe a autoria/origem real e a licença/permissão verificável (incluindo onde consultá-la). Obtenha a autorização quando necessária. Acrescente uma descrição textual revisada, se disponível. Não invente dados de atribuição.
5. Salve o registro e confira que seu ID permaneceu igual. Pelo app, teste **Ver execução**, controles de reprodução, fechamento e o fluxo de adicionar à ficha. Confira também durante uma sessão de treino.
6. Teste em celular e desktop. Para remoção, limpe arquivo/link e salve: o exercício continua funcionando, com a mesma ficha/histórico e sem o botão. Uma mídia ausente no disco gera erro recuperável, não exige remover o exercício.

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

Os testes de backend criam somente banco/arquivos temporários isolados. O teste transacional reaplica `exercises/0002` sobre registros antigos preenchidos e compara todas as colunas anteriores de usuários, catálogo, ficha, item, sessão, exercício da sessão e série com carga concluída. A validação realmente executada e seus limites estão em [validation.md](validation.md).
