# Demonstrações pendentes no desenvolvimento local

## Base e escopo

Branch `feat/local-pending-demonstrations`, criada da `main` remota em `c01ac30c58e19caa01d8dfa321f03fc1c0e8bbcf`, já com os PRs #1–#4 integrados. Não depende de branches de funcionalidades ainda abertas. Não há migração nova, atualização em massa de status, preenchimento de créditos, conversão/remoção de arquivos ou alteração de histórico.

## Configuração explícita

`DJANGO_ALLOW_PENDING_DEMONSTRATIONS` é lida pelo Django como `ALLOW_PENDING_DEMONSTRATIONS`. O padrão do backend, fora do Compose, é **false**. O Compose de desenvolvimento e `.env.example` habilitam a opção. Ela só permite pendentes quando **também** houver `DJANGO_DEBUG=true`.

| DEBUG | Opção de pendentes | Mídia pendente |
| --- | --- | --- |
| true | true | Disponível para usuários autenticados, sem exigir créditos |
| true | false | Bloqueada no app; prévia continua no Admin |
| false | true ou false | Bloqueada no app; segue a publicação existente |

Fora dessa exceção local, a mídia precisa de `Uso autorizado`, origem e licença/permissão preenchidas. A opção local não muda a validação de autorização do Admin: se escolher **Uso autorizado**, os créditos continuam obrigatórios. Também não libera status desconhecidos nem exercícios sem arquivo/link.

A regra fica centralizada em `Exercise.has_demonstration`. Ela é usada no catálogo, fichas, sessões e nas views de detalhes/arquivos. Assim, a disponibilidade que chega ao React corresponde à entrega real dos bytes, inclusive Range/HEAD. Não é uma liberação só do botão. Autenticação, CSRF, formatos, tamanhos, assinatura, provedores permitidos, nomes UUID, ausência de alias público e volume persistente continuam iguais. O Admin explica quando o modo local está ativo; nenhum registro muda de status por causa da configuração.

## Ativar no notebook

Na raiz do projeto, com esta branch e Docker Desktop iniciado, preserve seu `.env`. Acrescente ou ajuste **somente** estas linhas nele, sem copiar por cima das credenciais existentes:

```dotenv
DJANGO_DEBUG=true
DJANGO_ALLOW_PENDING_DEMONSTRATIONS=true
```

Depois:

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py migrate --check
```

Não é necessário gerar/aplicar migração nova. Se estiver atualizando de uma versão mais antiga com migrações pendentes, aplique as migrações existentes pelo procedimento do README, preservando os volumes. **`docker compose restart` não recarrega variáveis de ambiente**; use `up -d` para recriar o serviço quando a configuração mudar. O Compose já define a opção como true se ela estiver ausente do `.env`, mas DEBUG continua obrigatório.

Alternativa para ativar nesta sessão do PowerShell, sem editar `.env` (essas variáveis têm precedência sobre o arquivo):

```powershell
$env:DJANGO_DEBUG = 'true'
$env:DJANGO_ALLOW_PENDING_DEMONSTRATIONS = 'true'
docker compose up -d --build
```

Para conferir o modo efetivo, sem imprimir configurações sensíveis:

```powershell
docker compose exec -T backend python manage.py shell -c "from django.conf import settings; print(settings.DEBUG and settings.ALLOW_PENDING_DEMONSTRATIONS)"
```

Para testar a regra normal mantendo DEBUG local, troque a opção para false no `.env` e execute `docker compose up -d --no-deps backend`. Se tiver usado variáveis do PowerShell, ajuste a mesma variável antes do comando:

```powershell
$env:DJANGO_ALLOW_PENDING_DEMONSTRATIONS = 'false'
docker compose up -d --no-deps backend
```

Para voltar ao modo local, use true e repita `up`. Em produção, mantenha DEBUG=false e a opção=false; a regra normal continua valendo mesmo se a opção estiver true por engano.

## Interface

`DemonstrationButton` sempre renderiza **Ver execução**, inclusive para origem ausente. Sem demonstração disponível no modo atual, o botão é nativamente desabilitado, fica fora da sequência de Tab e apresenta **Demonstração ainda não cadastrada**, associada por `aria-describedby`. Nenhuma condição retorna null para esconder o botão.

Catálogo e seletor usam as mesmas linhas compactas/grupos, com ações que podem quebrar de linha no celular. No seletor, **Adicionar** fica ao lado de **Ver execução**; não foram criados botões de adicionar sem função no catálogo ou treino. Durante o treino, a demonstração fica junto ao cabeçalho do exercício. O modal tem apenas **Fechar** no canto superior direito. GIF usa um único controle **Reproduzir animação / Parar animação**; parado, mantém a janela aberta com **Animação parada** na área da mídia. Vídeo conserva controles nativos. Escape, contenção e retorno de foco e interrupção ao fechar são preservados. Créditos vazios não são inventados nem exibidos como rótulos vazios.

O botão usa `type=button` e interrompe propagação/default do clique, sem chamar a função de seleção, submeter o formulário ou escrever na API. O modal continua em portal separado do editor e do salvamento de séries. Recarregue o aplicativo após cadastrar uma mídia se a lista/sessão já estava aberta, para obter a disponibilidade atual. Salve os rascunhos antes de recarregar; não há polling ou substituição automática dos campos em edição.

## Testar

```powershell
docker compose exec -T backend python manage.py test exercises.test_local_demonstrations exercises.test_media_review exercises.test_demonstrations
docker compose exec -T frontend node --experimental-strip-types tests/demonstrations.mjs
docker compose exec -T frontend npm run build
```

Os testes usam banco e MEDIA_ROOT temporários. `local_media_fixtures.py` contém um GIF animado e um MP4/H.264 reais, pequenos (padrões de cores de 32×32 e dois frames), gerados/decodificados uma vez com FFmpeg em ferramenta isolada de validação. O codificador não é dependência do app nem dos testes. Os testes verificam upload multipart pelo Admin, bytes completos/Range, respostas imediatas no catálogo/ficha/sessão e o bloqueio sem a opção ou sem DEBUG, sem modificar revisão/créditos/histórico.

Roteiro manual em <http://localhost:5173> e <http://localhost:8000/admin/>:

1. Com as duas opções true, edite um exercício no Admin, envie um GIF válido, mantenha **Permissão pendente** e deixe origem/licença vazias. Salve. Recarregue a consulta no app com usuário comum.
2. Abra o grupo correspondente. **Ver execução** deve estar habilitado; no seletor ele fica ao lado de **Adicionar**. Abra o modal, reproduza/pare o GIF e feche com Escape. Confira que nenhum exercício foi adicionado e nome/descrição/séries em edição permaneceram iguais.
3. Repita com MP4/WebM compatível. Use play/pause e a posição no vídeo; feche e confirme que a reprodução parou. Repita durante uma sessão sem perder carga/repetições e confirme o salvamento automático.
4. Num exercício sem mídia, confira o botão desabilitado e a mensagem exata. Navegue por Tab/Shift+Tab: apenas ações disponíveis recebem foco, e as seções continuam expansíveis com teclado.
5. Desative a opção e recrie o backend: a mídia pendente deve voltar a ser indisponível no app; detalhes/arquivo retornam 404, mas a prévia administrativa permanece disponível. Reative e confirme acesso sem mudar o status nem preencher créditos.
6. Confira desktop e largura de 390 px, ações sem overflow, modal, foco e fechamento. Em dados isolados, teste falha de arquivo/rede e continue editando/salvando.

Os resultados efetivamente obtidos e a limitação de acesso ao navegador estão em [validation.md](validation.md). Testes de HTML/bytes e decodificação dos fixtures não equivalem a assistir à reprodução no navegador.
