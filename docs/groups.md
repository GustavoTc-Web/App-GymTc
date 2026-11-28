# Grupos privados de amigos

Para check-ins com foto, classificação mensal, fotos dos membros e capa do grupo, consulte o [contrato atual e o roteiro de validação](../frontend/GROUPS-INTEGRATION.md). As regras de convites, participação, administração e saída descritas aqui continuam em vigor.

## Entregas e dependência

A entrega 1 atualiza o [PR #5](https://github.com/GustavoTc-Web/App-GymTc/pull/5), na branch `feat/local-pending-demonstrations`, com o commit `7194c05`: fechamento único do modal, controle único de GIF e orientação de peso **por halter**, sem conversão dos valores existentes.

A entrega 2 está em `feat/private-friend-groups`, criada desse commit. Seu PR tem **base `feat/local-pending-demonstrations`**, para mostrar somente grupos na revisão. Depende do #5 enquanto estiver aberto. Integrar/revisar #5 primeiro e depois ajustar a base do PR de grupos para main. Nesta tarefa não houve merge, reescrita de histórico ou deploy.

## Modelos e transações

O app Django `challenges` já instalado recebe quatro tabelas novas em `0001_initial`. Não é o `auth.Group` administrativo do Django.

| Modelo | Dados e regra |
| --- | --- |
| `PrivateGroup` | Responsável (`owner`), nome de até 100 caracteres, descrição opcional até 2.000, datas e `closed_at` opcional. Nome aparado, obrigatório e protegido por CHECK contra branco. |
| `GroupMembership` | ForeignKeys para grupo/usuário e data de entrada. UNIQUE(grupo, usuário) impede entradas duplicadas. O responsável também é membro. |
| `GroupInvite` | Grupo, criador, hash SHA-256 único, expiração de 7 dias e revogação opcional. Token aleatório de 32 bytes, gerado com `secrets.token_urlsafe(32)`. Não existe coluna com token puro. |
| `GroupActivity` | Grupo, autor, referência **interna** à sessão concluída, nome de exibição copiado no compartilhamento, data da conclusão e data de compartilhamento. UNIQUE(grupo, sessão) evita duplicação. |

Uma ForeignKey liga um registro a outro por sua identidade. A atividade aponta para a sessão para validar autoria e duplicatas, mas a resposta aos membros nunca expõe esse ID nem permite consultar a sessão. Apagar uma atividade não apaga a sessão referenciada.

O responsável é sempre `request.user` na criação. Campos extras (como owner, permissões ou nome de outra pessoa no compartilhamento) são rejeitados. As mutações são transacionais: criar grupo + participação, entrar, sair, remover, revogar, encerrar e compartilhar. Operações no mesmo grupo adquirem `select_for_update()` **primeiro no grupo** e reavaliam a participação depois do lock. Isso serializa entrada/remoção/revogação/encerramento, inclusive duas entradas simultâneas. Restrições de unicidade fornecem proteção adicional. Aceitar convite ou compartilhar de novo retorna o registro existente, sem duplicá-lo. Os testes usam PostgreSQL e concorrência real em conexões separadas.

## Convites e privacidade

Somente o responsável gera e revoga links. O token aparece uma vez na resposta de criação e na tela para copiar. Depois, a lista contém apenas datas/status: se perder o link, revogue-o e gere outro. Nenhum envio de mensagem/e-mail acontece. O grupo é acessível por seus membros; não membros recebem 404 para detalhes, lista de participantes e atividades. Ser staff não concede acesso pela API de grupos.

O link usa **APP_PUBLIC_ORIGIN**, definido no ambiente do backend. Exemplo local: `http://localhost:5173`. Não é derivado de Host/Referer da requisição. Deve conter só esquema, host e porta opcional; fora do desenvolvimento exige HTTPS. Ausência da configuração impede gerar link, sem inventar um destino. O Compose fornece a origem local por padrão.

O token fica no **fragmento** `/#/convite/<token>`: o navegador não envia essa parte ao servidor ou ao Referer. A API recebe o token no corpo JSON de POST para `invitation/preview/` e `invitation/accept/`; ele não entra em URL/query de API ou no armazenamento do navegador. Não registre corpos, cookies, cabeçalhos de segurança ou respostas com links de convite na infraestrutura. O código não registra esses valores, e as respostas têm `Cache-Control: no-store`.

Abrir um link mostra login quando necessário e depois uma prévia com nome do grupo e validade. A prévia não revela membros, descrição ou histórico. **Somente Confirmar entrada no grupo cria a participação.** GET nunca aceita o convite. Token inválido, expirado, revogado ou de grupo encerrado não permite entrar. A intenção é mantida em memória durante login/cadastro na mesma aba; ao recarregar a tela de login/cadastro depois de sair da URL original, reabra o link recebido. Na URL de convite, recarregar antes de entrar mantém a intenção pelo fragmento.

Gerar/listar convites tem limite básico de 60 requisições/hora por usuário via cache local do DRF. É por processo, aproximado e não substitui proteção contra abuso nem cache compartilhado entre workers. O token imprevisível protege contra adivinhação; a infraestrutura deve limitar tráfego e nunca registrar o corpo das requisições. Não existe mecanismo de banimento: remover alguém corta seu acesso atual, mas um convite ainda válido permite nova confirmação de entrada. Revogue os convites se não desejar reentrada. Revogar um convite não expulsa membros já aceitos.

## Saída, administração e encerramento

Somente o responsável edita nome/descrição, remove outros membros, gera/revoga convites e encerra o grupo. Não há troca de responsável nesta versão. Ele não pode remover a si mesmo nem sair enquanto houver outros membros; a interface explica a regra. Quando sozinho, sair encerra o grupo. Encerrar pede confirmação, marca `closed_at`, revoga convites e retira as atividades. O grupo/participações ficam preservados internamente, sem acesso/listagem pela API. Não há reativação de grupo nesta versão.

Sair ou ser removido apaga a participação e **somente os compartilhamentos dessa pessoa nesse grupo**. Reentrar não restaura publicações. Usuários, fichas, sessões, séries, histórico e mídias pessoais permanecem intactos. Encerrar também não altera esses dados. Exclusão de conta/gestão de retenção ficam para outra etapa; referências ao responsável/criador usam PROTECT.

## Compartilhamento explícito

Concluir treino não publica nada. Após concluir aparece **Compartilhar conclusão**; a mesma ação está nos detalhes privados de um treino concluído no histórico. A pessoa precisa abrir o formulário, escolher **um dos próprios grupos** e pressionar **Confirmar compartilhamento**. Sessões antigas também exigem essa escolha individual; nenhuma é compartilhada em massa ou automaticamente. A sessão deve pertencer à pessoa e estar concluída; em andamento/cancelada é recusada.

O feed inclui o nome de exibição, a data da publicação, a indicação de treino concluído quando vinculado e o conteúdo escolhido para o check-in. E-mail, nome da ficha, ID da sessão, duração, exercícios, séries, cargas e histórico continuam privados. Nome vazio de conta antiga usa **Participante**. O nome é copiado no momento do consentimento e a foto de perfil reflete a versão atual. A lista usa 20 atividades por página. O autor pode retirar o próprio post. O responsável pode remover um membro, o que também retira as publicações dessa pessoa. Recompartilhar após retirar exige nova confirmação.

## API e caminho pela interface

Todas as rotas abaixo ficam sob `/api/groups/` e exigem sessão. Escritas exigem CSRF. O encerramento preserva o registro do grupo.

| Método / caminho | Operação |
| --- | --- |
| GET / POST (raiz) | Listar próprios grupos / criar com name e description |
| GET / PATCH `<id>/` | Detalhes com membros / editar nome e descrição como responsável |
| POST `<id>/leave/` / `<id>/close/` | Sair / encerrar como responsável |
| POST `<id>/members/<user_id>/remove/` | Remover um membro desse grupo como responsável |
| GET / POST `<id>/invites/` | Listar metadados / gerar convite como responsável |
| POST `<id>/invites/<invite_id>/revoke/` | Revogar somente convite desse grupo |
| POST `invitation/preview/` / `invitation/accept/` | Prévia / confirmação; corpo `{token}` |
| GET `<id>/activity/?page=1` | Atividades paginadas, somente membros |
| POST `<id>/activity/` | Publicar check-in por multipart ou compartilhar explicitamente com JSON `{session_id}` |
| POST `<id>/activity/<activity_id>/remove/` | Retirar publicação própria desse grupo |
| GET `<id>/ranking/?month=YYYY-MM` | Classificação de membros por dias no mês |
| POST / DELETE `<id>/photo/` | Atualizar ou remover a foto do grupo como responsável |
| GET `<id>/photo/<version>/`, `<id>/members/<user_id>/photo/<version>/`, `<id>/activity/<activity_id>/photo/` | Ler as fotos do grupo, do membro ou da publicação, com participação verificada |

As demais ações POST recebem `{}`. `Groups.tsx` controla carregamento, formulários, prévia/confirmação, convites, membros e paginação. `ShareCompletion.tsx` controla o consentimento individual a partir de `Training.tsx`. `api.ts` pede CSRF novo e envia cookie de sessão na mesma origem via proxy Vite. `challenges/urls.py` escolhe a view; `views.py` verifica participação/responsabilidade e autoria da sessão; os serializers limitam campos; a transação grava os modelos. A resposta mínima volta ao React. A navegação para Grupos mantém o treino montado em painel oculto, preservando rascunho e salvamento automático. Modal/demonstrações continuam em portal independente.

## Atualizar e testar no notebook

Preserve alterações locais e `.env`. Com Docker Desktop aberto, na raiz:

```powershell
git fetch origin
docker compose config --quiet
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py migrate --check
```

O Compose aplica o padrão `APP_PUBLIC_ORIGIN=http://localhost:5173`; opcionalmente acrescente essa linha ao `.env` existente, sem sobrescrever as credenciais. `up -d` recarrega ambiente; `restart` sozinho não recarrega variáveis. Não remova volumes. Para rodar verificações (testes criam banco isolado, sem limpar o normal):

```powershell
docker compose exec -T backend python manage.py test --verbosity 1
docker compose exec -T frontend node --experimental-strip-types tests/demonstrations.mjs
docker compose exec -T frontend node --experimental-strip-types tests/groups.mjs
docker compose exec -T frontend npm run build
```

**Localhost continua restrito ao notebook.** Copiar um convite local não publica a aplicação nem permite que amigos na internet a acessem. Hospedagem, domínio, HTTPS, origens/cookies e configuração segura de produção continuam uma tarefa separada. Não houve deploy.

## Roteiro manual com três contas

Use dados seus de teste, sem editar o catálogo/GIFs normais. Use perfis/janelas independentes para A (responsável), B (membro) e C (não membro), ou saia/entre a cada troca.

1. A cria “Amigos de teste”, edita a descrição, gera e copia um convite. B abre o link deslogado, entra e consulta a prévia. Antes de confirmar, A ainda deve ver só A na lista. Confirme como B: aparecem A/B, sem e-mails nem treinos.
2. Como C, tente abrir os IDs de grupo/atividade na API: 404 após autenticar; sem sessão, 403. Abrir um convite válido mostra só a prévia até confirmar. GET de accept não entra. Repita aceitação: só uma participação. Revogue um link como A e tente usá-lo como C. Expiração é coberta pelos testes isolados; não altere o relógio nem o banco normal para simular.
3. B tenta editar/remover/revogar/encerrar: API 403. A não pode sair com B presente e vê a explicação. B não pode acessar fichas/sessões de A mesmo sendo membro.
4. B conclui um treino de teste. Nada deve aparecer no grupo até abrir Compartilhar conclusão, escolher o grupo e confirmar. A vê apenas nome de exibição e data. Confira que não há ficha, exercícios ou cargas na resposta de atividades. B retira a publicação; seu histórico continua. Sessões canceladas/em andamento não podem ser compartilhadas.
5. Compartilhe novamente como B e saia ou remova B como A. A publicação some e B perde acesso ao grupo, mantendo o histórico. Reentrada por convite válido não restaura publicações. A encerra com confirmação; grupo some e links deixam de funcionar.
6. Pelo Insomnia, mantenha cookie jar: GET `/api/auth/csrf/`; copie `csrfToken` para `X-CSRFToken`, faça login POST e busque **novo token** após login. Use o mesmo cookie jar nos endpoints acima. Envie tokens de convite somente no JSON. Remova o cabeçalho/cookie CSRF em cada escrita: 403, sem mudança. Não compartilhe exports com cookies, senhas ou convites.
7. Desktop e largura aproximada de 390 px: Tab/Shift+Tab com foco visível, labels de nome/descrição/grupo, confirmação/cancelamento, copiar e fallback manual. Simule falha de conexão: campos devem permanecer e Tentar novamente deve funcionar. Durante um treino, alterne Grupos/Exercícios/Meus treinos sem perder séries. GIF deve alternar Reproduzir/Parar animação, mostrar Animação parada, fechar no topo/Escape e devolver foco; vídeo deve parar ao fechar.

Resultados históricos estão em [validation.md](validation.md). A classificação mensal e as fotos foram adicionadas na integração de check-ins. Consulte [GROUPS-INTEGRATION.md](../frontend/GROUPS-INTEGRATION.md) para o roteiro atual.
