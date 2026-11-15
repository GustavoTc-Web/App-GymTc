# Enquadramento da foto de perfil

## Base e dependência

Em 15/11/2026 os PRs [#7](https://github.com/GustavoTc-Web/App-GymTc/pull/7), [#8](https://github.com/GustavoTc-Web/App-GymTc/pull/8) e [#9](https://github.com/GustavoTc-Web/App-GymTc/pull/9) estavam abertos. A branch `feat/profile-photo-framing` parte de `feat/groups-navigation`, commit `4c2b9ff`, que já contém as três entregas. Seu PR tem **base `feat/groups-navigation` e depende do #9**, que depende do #8/#7. Nenhum merge, rebase, force push ou deploy faz parte desta entrega.

Não há dependência nem migração nova. Fotos anteriores permanecem como estão. Catálogo, demonstrações, fichas, sessões, progresso e grupos não foram alterados.

## Caminho do arquivo e do recorte

1. `frontend/src/Account.tsx` abre `PhotoEditor.tsx` ao escolher um arquivo. A foto atual continua no perfil/cabeçalho. **Ajustar enquadramento** lê somente o arquivo privado já salvo por `getPhotoForEditing` em `api.ts`.
2. `photoCrop.ts` prepara uma prévia orientada por EXIF (`createImageBitmap` com `imageOrientation: 'from-image'`). O canvas é só uma prévia local, não substitui o original enviado. O editor guarda `{x, y, size}` em pixels inteiros da imagem orientada. A máscara circular é a própria janela de recorte; suas coordenadas são as enviadas ao salvar.
3. Arraste com mouse/toque, use as setas nos botões ou o teclado na prévia: setas movem a área do recorte, Shift aumenta o passo, +/− ajustam o zoom e Home centraliza. O controle de zoom também aceita o teclado nativo. Zoom de 1 a 4×, respeitando a resolução em pixels. Centralizar preserva o zoom escolhido. O quadrado inteiro fica dentro da imagem; não há áreas de preenchimento por deslocamento.
4. **Salvar foto** chama `uploadPhoto` com o arquivo original e `crop_x`, `crop_y`, `crop_size`. Antes da escrita, o cliente obtém CSRF; a chamada multipart relativa continua usando a sessão HttpOnly. Não usa localStorage. Todas as ações do editor são `type="button"` e o modal fica em um portal, fora dos formulários.
5. `accounts/profile_views.py` aceita somente `photo` e os três campos completos de recorte, cada um uma única vez. Rejeita coordenadas inválidas/campos extras/IDs. O proprietário é sempre `request.user`. Para compatibilidade, o upload antigo com apenas `photo` continua com a normalização anterior; a interface nova sempre envia o recorte.
6. `accounts/photos.py` verifica o **original**: conteúdo JPEG/PNG/WebP real, um frame, até 3 MB e 4096 × 4096. Verifica integridade e decodificação, corrige EXIF, valida limites do quadrado e zoom, recorta e reduz para no máximo 512 × 512, sem ampliar. Regrava JPEG quadrado sem metadados, sem segundo recorte central. Transparência no novo recorte é composta sobre `#0F172A`, como na prévia. Referências técnicas: [orientação no bitmap](https://developer.mozilla.org/en-US/docs/Web/API/Window/createImageBitmap) e [normalização EXIF no Pillow](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose).
7. A substituição continua transacional, com lock do próprio usuário e limpeza da foto anterior somente após commit. O arquivo tem nome aleatório e permanece privado no volume persistente existente, sem URL pública `/media/`. A resposta atualiza o mesmo `User` usado pelos dois avatares de `Account.tsx`; a máscara circular só apresenta a imagem quadrada. JPEG/redução podem mudar a nitidez, mas não as coordenadas do recorte.

Cancelar ou Escape fecha o editor sem upload. Após erro de upload, o arquivo, o zoom e a posição continuam no editor para nova tentativa; a interface só troca o avatar depois da resposta de sucesso. Enquanto salva, controles/fechamento são bloqueados para evitar envios repetidos ou um cancelamento que aparente desfazer uma escrita já enviada. O diálogo nativo contém o foco, trava a rolagem do fundo e devolve o foco ao controle que o abriu. Arraste usa captura de ponteiro e `touch-action: none` somente na prévia; o restante do diálogo pode rolar em telas pequenas.

Como em qualquer escrita HTTP, uma conexão perdida **depois** do commit pode impedir o recebimento da confirmação, embora o servidor já tenha salvo. Nesse caso, o editor conserva o ajuste para tentar novamente; recarregar consulta o estado do servidor. Não há promessa de desfazer um commit por timeout de rede. Rejeições de validação e falha de gravação são cobertas por testes de preservação da foto anterior.

O original não fica armazenado: apenas o resultado processado. Ajustar uma foto existente usa os pixels disponíveis, inclusive uma foto antiga retangular. Não recupera área descartada nem qualidade perdida; selecionar o original novamente oferece mais informação para um novo recorte. Nenhuma foto é modificada automaticamente.

## Atualizar no notebook

Preserve alterações locais antes de trocar de branch. Na raiz, com Docker Desktop ativo:

```powershell
git status
git fetch origin
git switch feat/profile-photo-framing
git pull --ff-only
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d
```

Não há migração nova de enquadramento. `migrate` apenas aplica eventuais migrações anteriores da sequência de PRs; não apague banco/volumes. Abra <http://localhost:5173/#/perfil> com sua conta autenticada.

Verificações pertinentes:

```powershell
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py migrate --check
docker compose exec -T backend python manage.py test accounts --noinput
docker compose exec -T frontend node --experimental-strip-types tests/photo-crop.mjs
docker compose exec -T frontend node --experimental-strip-types tests/account.mjs
docker compose exec -T frontend npm run build
```

Testes Django criam/removem somente seu banco de testes isolado; mídia dos testes fica em diretório temporário. Comandos adicionais de desenvolvimento e logs permanecem no README.

## Roteiro manual pendente no navegador

Use uma conta de teste e imagens sintéticas, evitando substituir a foto que deseja preservar.

1. No perfil, escolha uma foto vertical. O editor deve abrir; a foto do perfil/cabeçalho deve continuar a anterior. Arraste, dê zoom, vá às extremidades e centralize. O círculo não deve ter áreas vazias causadas pelo deslocamento. Repita com horizontal/quadrada e JPEG com orientação EXIF de celular.
2. Cancele pelo botão e por Escape. Confira a foto anterior e o foco devolvido ao seletor. Selecione novamente o mesmo arquivo: deve abrir normalmente.
3. Navegue com Tab/Shift+Tab. Confira foco visível, contenção no diálogo, movimentação por setas/botões, zoom por teclado e Home. Em emulação de celular e em aparelho físico, arraste com toque; a página ao fundo não deve deslizar. Controles e ações devem permanecer alcançáveis, com rolagem interna se necessária.
4. Salve um recorte assimétrico fácil de reconhecer. Compare o círculo do editor com o perfil e o cabeçalho, depois recarregue. Nenhum novo corte central deve reposicionar a foto.
5. Abra **Ajustar enquadramento**. Confira o aviso sobre limites da imagem salva. Cancele e confira a preservação; depois ajuste/salve e recarregue. Selecionar o original novamente continua disponível em Substituir foto.
6. Com um ajuste pronto, simule rede offline nas ferramentas do navegador e clique Salvar foto. Confira erro, mesma posição/zoom e foto anterior. Restaure a rede e tente novamente. Não clique salvar repetidamente: a ação deve ficar bloqueada durante o pedido.
7. Tente arquivo falso/corrompido, animação, arquivo acima de 3 MB e dimensão acima de 4096. Nada deve substituir a foto anterior; mensagens devem permitir cancelar ou tentar outra imagem.

Validação automatizada e limitação real do navegador estão em [validation.md](validation.md). Este roteiro não foi marcado como executado: a ferramenta de controle do Edge interrompeu a automação por não conseguir confirmar a URL com segurança.
