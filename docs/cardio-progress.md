# Registro e progresso de cardio

Em **Meus treinos → Cardio**, selecione **Registrar cardio**. Escolha a modalidade e a duração em minutos inteiros. A data começa em hoje no fuso `America/Sao_Paulo` e pode ser ajustada para um dia anterior. A distância em km é opcional e aceita até três casas decimais. Caminhada e corrida com distância exibem o ritmo médio, calculado como segundos de duração divididos pelos quilômetros e arredondados ao segundo.

Cada atividade salva conta como uma sessão. É possível registrar mais de uma por dia, inclusive em dias sem ficha, e os registros pertencem apenas à conta que os criou. Use **Editar** ou **Excluir** no histórico para corrigir um lançamento.

Em **Meus treinos → Progresso → Cardio**, consulte o resumo da semana atual, de segunda a domingo. O gráfico mostra oito semanas, incluindo a atual e as semanas sem registro. O filtro por modalidade vale para o resumo, o gráfico e o histórico. O histórico é paginado e ordenado da data mais recente para a mais antiga. Registros do mesmo dia aparecem em ordem inversa de criação. Ao salvar, editar ou excluir na aba principal **Cardio**, a consulta é atualizada ao voltar para **Progresso**.

## API e migração

O modelo `CardioSession` pertence diretamente à conta. A migração aditiva `workouts/0004_cardio_session` cria sua tabela e seus índices. Fichas, rotinas, sessões de musculação e séries continuam nas tabelas existentes.

`GET /api/workouts/cardio/?modality=running&page=1` aceita filtro e página opcionais. Retorna a data de hoje, os totais agrupados por semana, as modalidades e o histórico paginado. `POST /api/workouts/cardio/` cria uma atividade. `GET`, `PUT` e `DELETE` em `/api/workouts/cardio/{id}/` consultam, substituem e excluem somente registros próprios. As rotas exigem sessão e as escritas exigem CSRF.

```json
{"modality": "running", "performed_on": "2026-11-30", "duration_minutes": 30, "distance_km": "5"}
```

Para atualizar uma instalação local, preserve o `.env` e os volumes e execute na raiz:

```powershell
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d
```

## Roteiro de revisão

1. Abra **Progresso**. Confira que **Musculação** abre por padrão e que o histórico e os filtros existentes funcionam.
2. Na aba principal **Cardio**, registre corrida de 30 min e 5 km. Em **Progresso → Cardio**, confira **30 min**, **1 sessão** e o ritmo de **6:00 min/km**, usando uma conta de teste sem outros registros nesta semana.
3. Volte à aba principal **Cardio**, edite a corrida para 35 min e abra **Progresso → Cardio**. Confira **35 min** e **1 sessão** sem recarregar.
4. Registre mais 15 min de escada sem distância. Em Progresso, confira **50 min** e **2 sessões**. Filtre por corrida e confira **35 min**. Exclua um registro na aba principal **Cardio** e veja o total atualizado em Progresso.
5. Entre com outra conta de teste. Confira que ela pode registrar cardio sem nenhuma ficha e que o histórico da primeira conta está privado.

[Captura da entrega original do cardio em 393 px](images/cardio-393.png)
