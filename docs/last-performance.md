# Referência do último desempenho

## Base e dependências

Em 14/11/2026, os [PRs #1](https://github.com/GustavoTc-Web/App-GymTc/pull/1) (sessões) e [#2](https://github.com/GustavoTc-Web/App-GymTc/pull/2) (agrupamento/demonstrações) continuavam abertos, sem merge. Esta entrega usa `feat/last-exercise-performance`, criada a partir de `feat/exercise-groups-demonstrations`, commit `cb6b7cce55795a40076f36503dcb3a0ce3b80f79`. O novo PR tem a branch do #2 como base para mostrar somente este incremento. Ordem de dependência: **#1 → #2 → referência histórica**. Após integrar as bases, ajuste a base do PR remanescente para `main` e repita as verificações. Não foi feito merge ou deploy.

Não há migração nova, alteração de modelo, convenção de carga, mídia, versão de dependência ou lock nesta funcionalidade. A instalação precisa das migrações já incluídas nos PRs anteriores: `workouts/0002` e `exercises/0002`. As cópias históricas, IDs, cargas e repetições permanecem intactos.

## Regra da referência

- Identidade é o **ID `SessionExercise.source_exercise_id`**, nunca nome, grupo, equipamento ou posição da ficha. Exercícios distintos com o mesmo nome não se misturam. Renomear o catálogo não perde a ligação. Um exercício desativado continua podendo ter referência histórica.
- Para cada origem presente na sessão atual, buscar a sessão do próprio usuário com `status=completed`, pelo menos uma série `completed=true` daquele exercício e `ended_at <= started_at` da sessão atual. A referência fica ancorada no início do treino, sem buscar execuções futuras ou misturar séries atuais. O ID da sessão consultada é explicitamente excluído, inclusive se ela já estiver concluída.
- Ordenar por conclusão (`ended_at`) decrescente, com ID da sessão decrescente como desempate. A data mostrada é a conclusão dessa sessão, no fuso local do navegador. Se uma sessão mais recente concluiu somente outros exercícios, continuar procurando a execução anterior elegível deste ID.
- Retornar somente as séries realizadas do exercício escolhido. Séries preenchidas sem marcação, sessões canceladas/em andamento e ocorrências sem nenhuma série realizada não servem de referência. Não renumerar as séries: se só a série 3 foi realizada, ela continua sendo a série 3.
- **Sem histórico elegível, com origem conhecida:** mostrar “Primeiro registro deste exercício”. Isso significa primeiro registro comparável segundo estes critérios; dados de outra pessoa ou de outro exercício não são usados.
- **Sem origem (`source_exercise=null`):** mostrar “Referência histórica indisponível: exercício sem vínculo de origem”. É um estado diferente de ausência confirmada de histórico; não é possível afirmar que seja a primeira execução. Não tentar reconstruir a identidade por nome. O registro atual e a consulta do histórico continuam disponíveis.
- **Exercício repetido na ficha atual:** as ocorrências compartilham uma referência por origem, sem uma chamada por ocorrência. O texto informa isso. **Repetido na sessão anterior:** retornar separadamente todas as ocorrências com séries realizadas, identificadas pela posição original. Não somar, escolher o melhor bloco, mesclar ou renumerar séries.

As cargas são strings decimais do registro existente, sem reinterpretar a convenção usada no registro. A orientação atual para novos registros é peso de cada halter; dados antigos podem ter seguido a soma orientada antes. Veja `sessions.md`. A tela só troca o separador decimal para apresentação em português. Não há conversão por equipamento, arredondamento, cálculo de volume, recorde, porcentagem ou sugestão. Nenhum valor preenche automaticamente os campos atuais.

## API e consultas em lote

`GET /api/workouts/sessions/{id}/last-performance/` exige autenticação por sessão e limita o alvo a `owner=request.user`. Sessões alheias/inexistentes retornam 404; anônimos recebem 403 `not_authenticated`. A rota só permite leitura, com resposta `no-store`; GET não exige CSRF. Os endpoints de escrita existentes continuam exigindo CSRF e não aceitam alterar a referência. A API de detalhe da sessão acrescenta o campo somente de leitura `source_exercise` (ID ou null).

Exemplo de resposta (IDs ilustrativos, sem inserir dados):

```json
{
  "references": [
    {
      "source_exercise_id": 12,
      "last_performance": {
        "session_id": 31,
        "ended_at": "2026-11-12T15:30:00+00:00",
        "occurrences": [
          {
            "position": 2,
            "sets": [
              { "id": 88, "position": 1, "load_kg": "12.500", "repetitions": 8, "completed": true }
            ]
          }
        ]
      }
    },
    { "source_exercise_id": 13, "last_performance": null }
  ]
}
```

Cada origem não nula aparece uma vez. Origens ausentes não recebem item na lista. O servidor determina os IDs a partir da sessão própria; o cliente não envia uma lista arbitrária de exercícios/usuários.

`performance.py` usa uma consulta para as origens distintas, uma para as ocorrências elegíveis (com subconsulta correlacionada para selecionar a sessão mais recente de cada origem) e uma para todas as séries realizadas via `Prefetch`. A subconsulta faz parte de **um SQL**, não uma ida ao banco por exercício. Com a busca do alvo na view, são **até 4 consultas de dados**; a autenticação normal acrescenta 2. Sem histórico/origens, consultas desnecessárias são omitidas. Um teste compara **6 consultas totais tanto com 1 quanto com 13 exercícios** e outro comprova 3 no serviço com origens repetidas. Os índices de ForeignKey existentes são reaproveitados; não se adicionou índice ou dependência sem necessidade medida. Ainda não houve benchmark de grande histórico.

## Caminho até a interface

`SessionRunner.tsx` chama `useLastPerformances` uma vez por montagem da sessão (e nova tentativa explícita). O hook usa `api.ts`, o proxy `/api/` e os cookies existentes. Há uma resposta para todas as origens. Não há polling nem chamada por cartão; a montagem dupla de desenvolvimento do StrictMode pode iniciar uma chamada adicional, cancelada/ignorada no cleanup.

`LastPerformance.tsx` mostra uma seção nativa `details/summary` compacta por exercício: **Último treino**, data e **Referência histórica**, com séries ao expandir. O estado das referências é separado dos rascunhos, revisão, filas e erros do salvamento automático. Erro de rede mostra um aviso e um único botão de tentar carregar as referências; campos e salvamento permanecem utilizáveis. Requisições obsoletas são canceladas/ignoradas. Não há troca de foco automática nem formulário aninhado. Demonstrações e registro de séries foram mantidos.

## Atualizar e verificar

Preserve `.env`, banco e volumes, incluindo mídia. Execute na raiz:

```powershell
docker compose up -d db
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d --build
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py makemigrations --check --dry-run
docker compose exec -T backend python manage.py test workouts.test_performance workouts.test_sessions exercises
docker compose exec -T frontend npm run build
```

O migrate só aplica as migrações de base que ainda faltarem; não há arquivo novo nesta entrega. Use o banco de testes separado do Django. Não apague dados/volumes nem gere outra migração para esta funcionalidade.

## Roteiro manual curto

1. Na conta A, conclua uma sessão de um exercício conhecido: realize a série 1 com 12,5 kg/8 repetições; preencha outra sem marcar realizada. Inicie outra sessão com o mesmo ID. Expanda **Último treino**: deve mostrar data e somente a série realizada, sem preencher campos atuais.
2. Registre dados atuais e aguarde o salvamento automático; recarregue. Eles devem permanecer independentes da referência. Abra/feche a demonstração e a referência pelo teclado. Teste desktop e largura de 390 px, foco e ausência de rolagem horizontal.
3. Cancele uma sessão mais recente com valores preenchidos. Ela não deve substituir a referência concluída. Conclua uma sessão que realize apenas outro exercício: o primeiro deve continuar usando a execução anterior elegível.
4. Repita o mesmo exercício em duas posições da ficha. Ambas devem usar a mesma referência; repetições no treino anterior devem aparecer separadas pela posição. Um exercício de outro ID/equipamento com nome igual deve mostrar apenas seu próprio histórico. Renomear o catálogo não deve romper a referência do mesmo ID.
5. Com DevTools, bloqueie somente a rota `last-performance`, mantendo a rede do salvamento: confirme o aviso, edite/marque uma série e confira persistência. Desbloqueie e tente carregar novamente; os campos atuais não podem ser substituídos. Não confunda indisponibilidade com primeiro registro.
6. Na conta B, o histórico de A não deve aparecer. Consultar a rota usando o ID de uma sessão de A deve retornar 404. Casos sem origem e ausência de histórico também são cobertos automaticamente, sem apagar exercícios reais para experimentá-los.

Os testes e limites efetivamente verificados estão em [validation.md](validation.md). O navegador automatizado estava indisponível nesta entrega; este roteiro visual e de interação continua pendente, sem alegar validação em desktop/celular.
