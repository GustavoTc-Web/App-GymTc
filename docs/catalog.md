# Catálogo de exercícios

## Atualização — grupos e demonstrações (13/11/2026)

Catálogo e seletor agora usam seções por grupo, inicialmente recolhidas, com contagens filtradas, subdivisões de **Pernas** e linhas compactas no seletor. A API acrescenta `has_demonstration` aos exercícios e `muscle_group_sections` aos metadados, mantendo códigos, rótulos e lista completa. Os GETs autenticados `/api/exercises/{id}/demonstration/` e `/api/exercises/{id}/media/` entregam conteúdo somente quando solicitado. Veja [decisões, contrato, persistência, migração e roteiro no Admin](exercise-demonstrations.md) e os [resultados atuais](validation.md). As seções anteriores abaixo registram a entrega inicial; suas referências a cartões, serializer intacto, ausência de migração ou de navegador descrevem aquela etapa.

## Escopo e estado atual

A entrega adiciona a tela protegida **Exercícios**, a navegação junto de **Meus treinos**, busca e filtros no banco e um endpoint de opções de classificação. Preserva modelo, Admin, serializer, migração e exercícios cadastrados manualmente. Nenhum dado foi inserido automaticamente no catálogo e nenhuma dependência nova foi instalada.

**Estado atual:** os erros do rascunho de Workout foram corrigidos pelo autor. O módulo de fichas foi completado em etapa posterior autorizada e a validação atual carrega todos os aplicativos. O bloqueio e a validação limitada da entrega anterior permanecem apenas como histórico em [validation.md](validation.md). Não use exclusão de módulos para validar a aplicação atual.

## Contrato da API

`GET /api/exercises/` exige sessão Django de usuário comum, sem exigir acesso ao Admin. Consulta sempre exercícios ativos, em ordem de nome e ID. A resposta real existente é uma lista JSON, sem paginação, com estes campos por item:

- `id` e `name`.
- `muscle_group`: código; `muscle_group_label`: rótulo em português.
- `equipment`: código; `equipment_label`: rótulo em português.

O serializer manual continua intacto. Na inspeção do banco existente, a resposta continha **Supino Inclinado**, **Peito**, **Halteres**, com códigos `chest` e `dumbbell`; nenhum registro foi criado para produzir esse resultado.

Parâmetros opcionais:

| Parâmetro | Consulta |
| --- | --- |
| `search` | Parte do nome por `icontains`; remove espaços externos e ignora diferenças de maiúsculas. Não faz remoção de acentos |
| `muscle_group` | Código exato de `Exercise.MuscleGroup` |
| `equipment` | Código exato de `Exercise.Equipment` |

Os três critérios são combinados com AND. Omitir ou enviar vazio remove aquele critério. Classificações desconhecidas ou rótulos enviados no lugar de códigos retornam 400. `is_active=false` não permite consultar inativos.

Exemplo que corresponde ao exercício existente na inspeção:

```http
GET /api/exercises/?search=supino&muscle_group=chest&equipment=dumbbell
```

`GET /api/exercises/metadata/` também exige sessão. Retorna `muscle_groups` e `equipment`, cada um com uma lista de objetos `{ "value": código, "label": rótulo }`, derivados das escolhas do modelo. O React não mantém cópias das classificações.

GETs não exigem CSRF. A API é somente de leitura: POST, PUT, PATCH e DELETE autenticados com CSRF válido retornam 405. Sem autenticação, a consulta retorna `403 / not_authenticated`. A manutenção permanece no Django Admin.

Não foi introduzida paginação para mudar o formato manual existente. Os filtros ficam em `get_queryset()`, antes da etapa de paginação do `ListAPIView`. Um teste habilita paginação somente dentro do teste para comprovar que a busca e os filtros alcançam todo o catálogo. Uma futura mudança do contrato para uma resposta paginada exigirá adaptar o cliente; o cliente atual respeita a lista completa existente.

## React → API → banco

1. `ExerciseCatalog.tsx` recebe busca e seleções, cujos valores são códigos e textos são os rótulos de metadados. Os critérios são aplicados ao pressionar **Buscar** ou Enter. **Limpar busca e filtros** restaura a consulta completa de ativos.
2. `api.ts` usa `URLSearchParams`, faz GET relativo em `/api/exercises/` e envia os cookies com `credentials: same-origin`. O proxy Vite já existente encaminha a chamada para o Django. Não há tokens de autenticação no armazenamento do navegador.
3. `ExerciseListView.get_queryset()` combina `is_active=True`, `name__icontains`, `muscle_group` e `equipment` no ORM. O PostgreSQL aplica esses critérios na consulta; o React não filtra apenas os itens que já recebeu.
4. `ExerciseSerializer` mantém códigos e rótulos de apresentação. A tela usa `name`, `muscle_group_label` e `equipment_label` nos cartões.
5. `403 / not_authenticated` usa o tratamento de sessão expirada existente em `App.tsx`. Carregamento, catálogo vazio, nenhum resultado e falha de conexão têm textos próprios. Erro tem **Tentar novamente**. A página de catálogo não tem ações de treino. Dentro do editor de fichas, o mesmo componente recebe `onSelect` e mostra **Adicionar à ficha**, que adiciona um item real ao formulário. Não há botão de iniciar treino.

## Aplicar e verificar a atualização

O projeto atual inicializa com workouts. Execute na raiz, preservando `.env` e volumes:

```powershell
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d --build
docker compose exec backend python manage.py check --database default
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py test
docker compose exec frontend npm run build
```

A migração manual `exercises/0001_initial.py` foi preservada. A etapa de fichas acrescenta `workouts/0001_initial.py`, sem recriar o banco. O test runner cria/remove apenas o banco de testes isolado. Não remova volumes para aplicar a atualização.

## Roteiro curto para amanhã

Com os serviços em execução:

1. Entre com usuário comum. Alterne **Meus treinos → Exercícios → Meus treinos**; a saudação e a edição do nome devem continuar disponíveis.
2. Em **Exercícios**, confira nomes e rótulos dos registros que você cadastrou. Busque parte de um nome, escolha grupo/equipamento e pressione **Buscar**. Na aba Network, confira os códigos em `search`, `muscle_group` e `equipment`.
3. Use critérios sem correspondência para ver **Nenhum resultado**. Pressione **Limpar busca e filtros** e confirme que os exercícios ativos voltam. O estado de catálogo vazio foi coberto no banco de teste; não limpe o banco real para experimentá-lo.
4. Confira desktop e largura de 360 px, usando Tab/Shift+Tab/Enter, labels e foco visível. Não deve haver botões de treino ainda não implementados.
5. Com a página carregada, simule conexão offline, faça uma busca e aguarde o erro. Reative a conexão e use **Tentar novamente**.
6. Saia da conta e tente acessar `#/exercicios` e `/api/exercises/`: a tela deve direcionar ao login e a API deve negar a consulta anônima.

Não houve revisão visual nesta entrega: a ferramenta de navegador informou `The browser access host is unavailable`. Os testes e o build não comprovam apresentação ou navegação real em celular/desktop.
