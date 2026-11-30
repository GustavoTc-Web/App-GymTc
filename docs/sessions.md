# Registro de treinos realizados

**Atualização de 15/11/2026:** a reorganização implementa exclusão confirmada de ficha sem apagar histórico e progresso paginado em área própria. GET sessions passa a resposta paginada. Este guia preserva o contrato da etapa original abaixo; as regras/comandos atuais e a dependência do PR #7 estão em [experience-reorganization.md](experience-reorganization.md#entrega-2--fichas-e-progresso).

## Modelos e caminho dos dados

Uma **ficha** (`Workout` com seus `WorkoutExercise`) descreve o que você planeja fazer. Uma **sessão** (`WorkoutSession`) representa uma execução com proprietário, nome copiado da ficha, início, fim, situação, revisão e chave do pedido de início. Cada `SessionExercise` copia nome, grupo, equipamento, rótulos, ordem, quantidade de séries e faixa prevista. Cada `SessionSet` representa uma posição de série com carga/repetições opcionais e conclusão explícita. A série existe desde o início como planejamento; só `completed=true` registra sua realização.

```mermaid
flowchart LR
    R[React: Training e SessionRunner] -->|cookies e CSRF por api.ts| V[Views e serializers DRF]
    V --> S[session_services: regras e transações]
    S --> DB[(PostgreSQL)]
    DB --> WS[WorkoutSession]
    WS --> SE[SessionExercise: cópia do planejamento]
    SE --> SS[SessionSet: carga, repetições e conclusão]
```

1. `Training.tsx` busca a sessão em andamento e o histórico. `Workouts.tsx` oferece início apenas em fichas ativas com exercícios. Ao clicar, o React gera um UUID e conserva essa chave para repetir o pedido em caso de falha.
2. `api.ts` obtém um CSRF novo e envia POST relativo a `/api/`, com os cookies de sessão. O Vite encaminha à API. O middleware valida CSRF, inclusive origem; DRF recupera o usuário pela sessão.
3. `StartSessionSerializer` valida apenas `workout_id` e `start_key`. O serviço busca a ficha dentro de `owner=request.user`, verifica ativa/não vazia, bloqueia as linhas necessárias e copia o planejamento na mesma transação. Não aceita proprietário ou objetos de catálogo do cliente.
4. O PostgreSQL confirma sessão, exercícios e séries juntos. Restrições protegem a única sessão em andamento, a chave de início, posições, faixas, valores e consistência entre situação e fim. Uma falha desfaz o conjunto inteiro.
5. `SessionRunner.tsx` mantém os campos como strings, para preservar inclusive entradas inválidas. Após 800 ms sem edição, envia as séries e a revisão; também há salvamento manual. Vírgula decimal é normalizada para ponto. O backend converte carga para decimal exato e valida os valores.
6. Atualizações são sequenciais na tela. Uma resposta confirma somente o conteúdo enviado; uma edição feita durante essa requisição continua pendente para o próximo envio. O servidor bloqueia a sessão durante gravação e encerramento, verifica os IDs pelo pai e aumenta a revisão. Uma revisão obsoleta com mudanças recebe 409, sem sobrescrever a outra aba; uma repetição com valores já salvos é uma operação sem alteração.
7. Ao recarregar, os campos são reconstruídos da sessão no banco. Ao finalizar, a tela aguarda o salvamento mais recente e pede a transição. O servidor exige ao menos uma série concluída e define o fim com seu próprio relógio. Não altera as demais séries. A duração é `ended_at - started_at`, em segundos, incluindo pausas.
8. O histórico lê somente cópias da sessão. Referências à ficha/catálogo usam `SET_NULL`, sem apagar o histórico se uma origem for removida pelo ORM. Não existe exclusão dessas origens na API de fichas. A conta continua sendo o proprietário obrigatório; exclusão/retenção de contas requer política própria antes de virar recurso público.

Não se modificaram modelos de usuário/catálogo, migrações anteriores, dependências ou dados antigos. `0002` só cria as três novas tabelas e restrições. O app `workouts` permanece carregado junto com todos os outros.

## Contrato da API

Todas as rotas exigem sessão; POST e PUT também exigem CSRF. Obtenha `csrfToken` em `GET /api/auth/csrf/` e envie `X-CSRFToken` com o cookie correspondente. As respostas usam `Cache-Control: no-store`.

| Método | Endpoint | Corpo / resultado |
| --- | --- | --- |
| POST | `/api/workouts/sessions/` | `{ "workout_id": 1, "start_key": "UUID" }`; 201 na criação, 200 na repetição da mesma chave |
| GET | `/api/workouts/sessions/current/` | `{ "session": objeto }` ou `{ "session": null }` |
| GET | `/api/workouts/sessions/` | Lista simples dos próprios concluídos, mais recentes primeiro; resumo sem séries |
| GET | `/api/workouts/sessions/{id}/` | Própria sessão completa com exercícios e séries, inclusive se cancelada |
| PUT | `/api/workouts/sessions/{id}/` | `{ "revision": 0, "sets": [...] }`; salva as séries enviadas atomicamente |
| POST | `/api/workouts/sessions/{id}/` | `{ "revision": 1, "action": "completed" }` ou `"cancelled"`; retorna a sessão encerrada |

Exemplo de progresso (use IDs reais das séries da sessão):

```json
{
  "revision": 0,
  "sets": [
    { "id": 10, "load_kg": "0", "repetitions": 12, "completed": true },
    { "id": 11, "load_kg": "12.500", "repetitions": 8, "completed": false },
    { "id": 12, "load_kg": null, "repetitions": null, "completed": false }
  ]
}
```

`load_kg` usa `DecimalField(max_digits=8, decimal_places=3)`: de **0 a 99999.999**, sem negativos, NaN/infinito ou mais de três casas. A resposta usa string decimal, preservando precisão. Repetições são inteiros de **1 a 2.147.483.647**. Ambos podem ser `null` enquanto a série não estiver concluída; concluir exige ambos, e carga 0 é preenchimento válido. A orientação atual inclui barra/anilhas quando aplicável, **peso de cada halter, sem somar os dois**, e valor nominal indicado na máquina. Nenhum valor existente foi convertido; registros antigos podem seguir a soma dos halteres anteriormente orientada. Peso corporal não é adicionado automaticamente. Não há conversão de libras, inferência de assistência, convenções configuráveis, volume ou comparações nesta etapa.

IDs duplicados, campos extras e séries de outra sessão (mesmo do mesmo usuário) retornam 400 sem gravação parcial. Sessões/fichas alheias retornam 404. Não há endpoints independentes para editar/excluir exercícios da sessão ou alterar as cópias. Sessão ausente retorna 403 `not_authenticated`; CSRF ausente/inválido retorna 403 `csrf_failed`.

## Concorrência e estados

O início bloqueia a linha estável do usuário para serializar inclusive dois primeiros pedidos simultâneos, depois a ficha e os exercícios do catálogo por ID, na mesma ordem de bloqueio usada no editor. A restrição parcial de unicidade por proprietário protege `in_progress` no banco. A chave `(owner, start_key)` é única e permanece válida após encerrar: repetir o mesmo pedido retorna a mesma sessão, sem criar outra. Outra chave enquanto houver treino em andamento recebe 409. A mesma chave usada para outra ficha também recebe 409.

Salvar/encerrar bloqueiam a sessão. Transições aceitas: `in_progress → completed` e `in_progress → cancelled`. Repetir a mesma transição devolve o mesmo fim/revisão; tentar trocar uma situação terminal recebe 409. Não se pode editar uma sessão encerrada. Não há reabertura nem correção posterior de histórico nesta etapa.

Conflitos entre abas não são mesclados. A tela preserva o rascunho e oferece **Carregar valores do servidor**, com confirmação antes de substituir campos locais. Finalizar aguarda o progresso mais recente. Cancelar espera eventual envio em andamento e preserva o que já foi salvo; a confirmação avisa que alterações locais ainda pendentes serão descartadas. Permite cancelar mesmo com um rascunho inválido.

O limite de início é **2.000 séries por sessão**, para impedir que um inteiro muito grande de uma ficha existente gere bilhões de linhas. Isso não modifica, apaga ou impede editar as fichas antigas. Não há funcionamento offline: erros mantêm o formulário somente na memória da página, com nova tentativa. Antes de recarregar/fechar com alterações pendentes, o navegador oferece seu aviso padrão; ignorá-lo pode perder campos não salvos. Expiração de sessão ou saída da conta também encerra a tela. O histórico ainda não tem paginação. A interface foi validada em Chromium desktop e com viewport de celular; isso não comprova todos os navegadores nem um aparelho físico.

## Atualização e validação

Na raiz, mantendo `.env`, banco e volumes existentes:

```bash
docker compose up -d db
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d --build
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py migrate --check
docker compose exec -T backend python manage.py showmigrations workouts
docker compose exec -T backend python manage.py test --verbosity 1
docker compose exec -T frontend npm run build
```

Não gerar outra migração nem recriar o banco. A suíte cria/remove somente seu banco de teste e usa todos os apps instalados. Os novos casos estão em `backend/workouts/test_sessions.py`; os resultados reais, incluindo navegador, estão em [validation.md](validation.md).

## Roteiro manual curto

Use duas contas em perfis separados e o mesmo host, por exemplo <http://localhost:5173>. Repita em desktop e largura de 390 px.

1. Na conta A, confirme que fichas vazias/arquivadas não iniciam. Inicie uma ficha ativa com dois ou mais conjuntos de séries; clique repetidamente. Deve existir uma só sessão e os demais botões de início ficam desabilitados.
2. Sem preencher nada, tente finalizar: confirme e confira o erro sem encerramento. Preencha 0 kg e 10 repetições na primeira série, marque concluída. Na segunda, preencha 12,5 kg e 8 repetições sem marcar. Espere **Progresso salvo no servidor** e recarregue: ambos os valores e a distinção entre concluída/rascunho permanecem.
3. Interrompa a rede, edite um campo e aguarde a falha. Os valores devem permanecer; restaure a rede e use **Tentar salvar novamente**. Teste negativo, decimal com quatro casas e repetição fracionária: o servidor recusa sem gravar parcialmente. Corrija e salve.
4. Abra a mesma sessão em outra aba, salve alterações diferentes nas duas. A segunda deve receber conflito, manter os campos e pedir confirmação antes de carregar o servidor.
5. Cancele a confirmação de finalizar; o treino segue em andamento. Confirme depois: o histórico tem data, duração, primeira série concluída e segunda não realizada. Repetir o POST de finalizar na API não muda o fim nem duplica histórico.
6. Edite nome, ordem e prescrição da ficha; se desejar, altere um exercício de teste no Admin. Recarregue o histórico: o contexto e os valores da execução anterior devem continuar iguais. Inicie outra sessão e cancele com confirmação: a contagem de concluídos não aumenta.
7. Na conta B, confirme que não há ficha/sessão/histórico de A. Usando os cookies de B, tente GET/PUT/POST no ID da sessão de A: 404. Envie na própria sessão de B um ID de série de A: 400, sem gravação. Faça o mesmo entre duas sessões de B.
8. Na API, retire `X-CSRFToken` de cada escrita: 403, sem alteração. Teste com origem indevida. Sem cookie de sessão, leituras/escritas com CSRF válido devem retornar 403 `not_authenticated`.
9. Confira teclado, labels, foco visível, botões de pelo menos 48 px e ausência de rolagem horizontal. Navegar para **Exercícios** e voltar deve conservar os campos da sessão aberta.

## Referência histórica durante o treino (14/11/2026)

O detalhe de cada exercício acrescenta o campo de leitura `source_exercise` (ID ou null). `GET /api/workouts/sessions/{id}/last-performance/` carrega, em lote, as referências das origens dessa sessão própria. A interface mostra **Último treino** sem preencher dados atuais, com erro/retry independente do salvamento. Somente sessões concluídas antes do início da atual e séries realizadas são elegíveis; a própria sessão é excluída. Contrato, origens ausentes, repetições e roteiro: [last-performance.md](last-performance.md).

## Demonstrações atuais (13/11/2026)

Cada exercício de sessão acrescenta `demonstration_exercise` (ID, nome atual e `has_demonstration`) ou `null` quando a origem estiver ausente. O botão de execução consulta conteúdo atual do catálogo, sem copiar mídia para o histórico e sem alterar cargas, prescrição ou snapshots. As respostas com `source_exercise` nulo continuam utilizáveis. Consulte [demonstrações e preservação histórica](exercise-demonstrations.md).
