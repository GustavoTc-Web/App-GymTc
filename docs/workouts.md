# Fichas planejadas

**Atualização de 15/11/2026:** a reorganização implementa exclusão confirmada de ficha sem apagar histórico e progresso paginado em área própria. GET sessions passa a resposta paginada. Este guia preserva o contrato da etapa original abaixo; as regras/comandos atuais e a dependência do PR #7 estão em [experience-reorganization.md](experience-reorganization.md#entrega-2--fichas-e-progresso).

## O que foi implementado

Cada usuário autenticado pode criar, consultar, editar, arquivar e reativar suas próprias fichas. As fichas podem ser vazias. Não há execução de treino, carga, histórico ou exclusão definitiva pela API.

O modelo manual `Workout` foi reaproveitado, incluindo seus nomes de campos e relações. A nova migração `workouts/0001_initial.py` cria as tabelas de fichas e itens, com dependências nas migrações existentes do usuário e catálogo. Não altera contas, senhas, sessões ou exercícios. A validação atual usa todos os aplicativos; o bloqueio antigo está registrado como histórico em `validation.md`.

## Entendendo as relações

- **Workout** é a ficha: `owner`, `name`, `description`, `is_active`, `created_at` e `updated_at`. O nome tem até 100 caracteres; a API remove espaços nas extremidades e recusa vazio/só espaços. A descrição opcional tem limite de 5.000 caracteres na API e no formulário; o TextField manual foi preservado.
- **WorkoutExercise** é uma inclusão na ficha: ficha, exercício, posição, quantidade de séries e repetições mínimas/máximas. Repetir o exercício cria outra inclusão com outro ID e posição. Não significa que houve execução de qualquer série.
- **ForeignKey** é uma referência a uma linha de outra tabela. `Workout.owner_id` aponta para o usuário; `WorkoutExercise.workout_id` aponta para a ficha; `WorkoutExercise.exercise_id` aponta para o catálogo. O banco impede referências inexistentes. `related_name="items"` permite consultar `workout.items.all()`.
- **Proprietário** vem de `request.user`, recuperado da sessão. O cliente não escolhe essa relação. O item herda o acesso da ficha, sem repetir owner em sua tabela. Toda busca por ficha é limitada ao proprietário antes de procurar o ID.
- **Transação** reúne as alterações como uma unidade: nome/descrição, inclusões, remoções e posições são confirmados juntos ou desfeitos juntos. `select_for_update()` bloqueia a ficha durante sua alteração; a unicidade de posição é conferida pelo PostgreSQL ao concluir a transação, permitindo trocar posições 1 e 2 sem conflito intermediário. Consulte [atomic no Django](https://docs.djangoproject.com/en/5.2/topics/db/transactions/) e [restrições adiáveis](https://docs.djangoproject.com/en/5.2/ref/models/constraints/#deferrable).

Posição, séries e repetições são inteiros de 1 a 2.147.483.647, e o máximo deve ser maior ou igual ao mínimo. As posições precisam ser únicas por ficha; a API aceita lacunas, enquanto a interface envia a sequência 1, 2, 3 conforme a ordem visual. Há validação nos serializers e no modelo e restrições de banco para nome não branco, valores positivos, faixa e unicidade.

`exercise` usa `PROTECT`: um exercício vinculado não pode ser apagado pelo ORM/Admin; desative-o. As fichas continuam retornando esse exercício com `is_active=false`. Seu item existente pode ser mantido, reordenado, ajustado ou removido; novas inclusões e trocas para exercícios inativos são recusadas. Se removê-lo e salvar, não poderá adicioná-lo novamente enquanto estiver inativo.

## Contrato da API

Todas as rotas exigem sessão. POST, PUT e PATCH também exigem o cookie CSRF e `X-CSRFToken`. Obtenha o token em `GET /api/auth/csrf/`, como no fluxo de login existente. GET não exige CSRF. Não existem endpoints independentes de escrita de itens.

| Método | URL | Corpo/regra |
| --- | --- | --- |
| GET | `/api/workouts/` | Fichas ativas próprias, ordenadas por nome e ID |
| GET | `/api/workouts/?status=archived` | Próprias fichas arquivadas; `all` retorna ambas |
| POST | `/api/workouts/` | `name`, `description` opcional e `items` opcional (padrão vazio); sempre cria ativa |
| GET | `/api/workouts/{id}/` | Ficha própria, ativa ou arquivada |
| PUT | `/api/workouts/{id}/` | `name`, `description` opcional (padrão vazio) e **lista completa** de `items` obrigatória |
| PATCH | `/api/workouts/{id}/` | Somente `{ "is_active": false }` para arquivar ou `true` para reativar |

Exemplo de criação; substitua `exercise_id` por um ID real do catálogo:

```json
{
  "name": "Treino A",
  "description": "Peito e costas",
  "items": [
    { "exercise_id": 1, "position": 1, "sets": 3, "repetitions_min": 8, "repetitions_max": 12 }
  ]
}
```

POST retorna 201. GET/PUT/PATCH retornam 200. Cada ficha retorna `id`, `name`, `description`, `is_active`, `created_at`, `updated_at`, `items`. Cada item tem `id`, `position`, `sets`, `repetitions_min`, `repetitions_max` e `exercise` com os seis campos do catálogo mais `is_active`. Os rótulos de grupo/equipamento continuam vindo da API. A listagem atual é uma lista JSON sem paginação.

Para editar/reordenar, envie no PUT o `id` dos itens existentes. Omita o ID nas novas inclusões. Os itens existentes omitidos são removidos **da ficha**, sem apagar o exercício do catálogo. `items: []` limpa a ficha de forma intencional. IDs duplicados, desconhecidos, de outra ficha do mesmo usuário ou de outro usuário retornam 400 antes de gravar. O payload não aceita `owner`, `owner_id`, `workout`, campos administrativos ou objetos de exercício para escrita. GET/PUT/PATCH de ficha alheia retornam 404; DELETE não é exposto.

PATCH preserva os itens e só muda a situação/data. PUT de ficha arquivada preserva seu estado arquivado. Leituras usam duas consultas de dados (fichas e itens com join de exercícios), além das consultas de sessão/autenticação. As respostas de fichas têm `Cache-Control: no-store`.

Há bloqueio transacional de escritas simultâneas, mas não há mesclagem de edições de duas abas ou controle de revisão: o último salvamento completo prevalece. Rascunhos ficam somente na memória da tela, preservados durante falhas de salvamento; sair/recarregar a página perde alterações ainda não salvas.

## Caminho entre formulário e banco

1. `App.tsx` mantém a navegação, a sessão e a saudação. `Workouts.tsx` consulta as fichas próprias e abre `WorkoutEditor.tsx` para criar/editar. A abertura de ficha existente busca novamente seu detalhe.
2. O editor reutiliza `ExerciseCatalog.tsx`. Busca e filtros são enviados por `api.ts` a `/api/exercises/`; `ExerciseListView` combina os critérios no banco e retorna somente ativos. Os metadados vêm das escolhas do modelo, sem duplicação no React.
3. **Adicionar à ficha** cria um item no rascunho; séries e faixa podem ser ajustadas. **Subir/Descer** muda a ordem local. Ao salvar, o editor calcula `position=index+1` e envia os IDs que já existem.
4. `api.ts` obtém um CSRF novo e faz POST ou PUT relativo sob `/api/`, enviando cookies automaticamente. O Vite encaminha ao Django sem armazenamento de tokens de autenticação no navegador.
5. As views em `workouts/views.py` exigem sessão/CSRF e limitam o alvo ao proprietário. `serializers.py` valida campos, números, posições, IDs e disponibilidade; a gravação ocorre dentro da transação.
6. O PostgreSQL confirma o conjunto. O serializer de leitura devolve a ficha salva com itens e rótulos; o React volta à lista e mostra sucesso. Se houver erro, o banco desfaz a operação e o editor conserva os valores para correção/reenvio.

## Atualizar e validar

Na raiz do projeto, com Docker Desktop iniciado e `.env` existente:

```powershell
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d --build
docker compose exec backend python manage.py check --database default
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py migrate --check
docker compose exec backend python manage.py test
docker compose exec frontend npm run build
docker compose ps
```

Não é preciso gerar migrações localmente: a migração nova já faz parte da entrega. Não remova volumes nem use `--fake`. A suíte cria/remove somente o banco de testes isolado. Para logs pontuais, use `docker compose logs --tail=100 backend frontend db`; para parar preservando dados, `docker compose stop`.

## Roteiro manual com duas contas

Use uma conta A em uma janela normal e uma conta B em janela anônima/perfil separado. Mantenha o mesmo host (`localhost`) e acesse <http://localhost:5173>.

1. **Base:** confirme login, saudação, edição de nome e navegação para **Exercícios** nas duas contas. Busque parte de um nome e combine grupo/equipamento; confira os rótulos e limpe os filtros.
2. **Criar:** na conta A, crie e salve uma ficha vazia. Abra **Editar**, preencha descrição, adicione dois itens pelo catálogo (pode repetir o exercício), ajuste séries e repetições e salve. Recarregue e confirme persistência.
3. **Reordenar/validar:** mova itens para cima/baixo, remova um e salve. Teste nome só com espaços, séries 0, número decimal e máximo menor que mínimo: deve haver erro sem gravar parcialmente. Corrija os valores e salve.
4. **Falha:** com o editor aberto, simule conexão offline nas ferramentas do navegador, tente salvar e confirme que o rascunho permanece. Volte à rede e salve. Enquanto salva, os controles de escrita devem ficar bloqueados. A resposta a falhas de banco é verificada automaticamente por falhas simuladas apenas no banco de teste.
5. **Arquivar:** cancele uma confirmação de arquivamento e confirme que a ficha continua ativa. Depois confirme, consulte **Arquivados**, confira todos os itens e reative. Editar uma ficha arquivada deve mantê-la arquivada.
6. **Isolamento:** a conta B não deve listar fichas de A. Na API/Insomnia, anote o ID de uma ficha e de um item de A; usando cookies da conta B, GET/PUT/PATCH da ficha de A devem retornar 404. No PUT de uma ficha de B, inserir ID de item de A (ou de outra ficha de B) deve retornar 400 e manter a ficha intacta. Enviar `owner_id` deve retornar 400.
7. **Inativo:** se quiser testar manualmente, escolha conscientemente um exercício já usado em sua ficha e desative-o no Admin. A ficha deve conservá-lo com aviso; o catálogo não deve oferecê-lo. Reative-o depois se desejar. A exclusão via Admin deve ser protegida enquanto houver vínculo. Não é necessário alterar seu catálogo real: esse comportamento já está coberto no banco de teste.
8. **CSRF e sessão:** no Insomnia, mantenha o cookie jar, faça GET CSRF, POST login e **novo GET CSRF após o login**, pois o segredo é rotacionado. Use o token mascarado no cabeçalho das escritas. Remover o cabeçalho deve retornar `403 / csrf_failed`, sem alteração. Saia por POST com CSRF; novo GET de fichas deve retornar `403 / not_authenticated`.
9. **Acessibilidade:** confira largura de 360 px e desktop, Tab/Shift+Tab/Enter, labels, foco visível, nomes acessíveis de Subir/Descer/Remover e mensagens de carregamento/erro/sucesso. Fichas ativas e não vazias agora oferecem **Iniciar treino**; confira o [roteiro de execução](sessions.md).

A ferramenta de navegador estava indisponível na entrega original das fichas. A etapa seguinte validou execução, persistência e histórico em Chromium desktop e celular simulado; resultados em [validation.md](validation.md). A revisão manual mais ampla das fichas continua útil.
