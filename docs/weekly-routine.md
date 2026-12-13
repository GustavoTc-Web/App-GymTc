# Rotina semanal

Em **Meus treinos → Fichas**, cada conta pode guardar várias rotinas semanais, com até uma ativa. Cada rotina tem nome e sete dias de programação. Em cada dia, selecione uma ficha própria ou **Descanso**. **Criar ficha** abre o editor no contexto daquele dia. **Salvar treino** grava a ficha e a seleciona no rascunho do dia. **Salvar rotina** confirma a programação. Uma ficha criada continua em Fichas mesmo se você cancelar a edição da rotina.

Ao salvar uma nova rotina, a atual passa para **Consultar arquivadas**. O editor avisa antes de salvar. **Arquivar** libera o calendário ativo e guarda a rotina para consulta. **Reativar** recoloca a rotina no calendário e pede confirmação caso haja outra ativa. **Excluir** pede confirmação e remove a rotina e seus vínculos de calendário. As fichas, sessões, séries e dados de progresso são preservados.

A rotina se repete semanalmente. O dia atual usa o fuso `America/Sao_Paulo` e fica marcado como **Hoje**. Toque em qualquer dia para consultar a ficha programada e iniciar um treino. Cada treino entra no histórico pela data em que foi executado. Alterar a rotina preserva as sessões, as séries e o progresso já registrado.

O cartão cruza a ficha e a data do dia selecionado com as sessões da conta. Uma sessão em andamento aparece no dia em que começou. Uma sessão concluída aparece pela data de término usada em **Progresso → Sessões**. **Ver resumo** abre as séries salvas. Sessões canceladas ficam fora do cartão. Se houver mais de uma conclusão da mesma ficha na data, o resumo mostra a mais recente. Ao iniciar a ficha de outro dia, o app registra a sessão na data real do treino.

Uma ficha pode ser usada em vários dias. Arquivá-la mantém o vínculo e bloqueia o início até a reativação. Excluir a ficha remove seus vínculos na rotina e esses dias voltam a **Descanso**. As sessões concluídas e seus dados históricos seguem as regras de preservação existentes.

## API e atualização

`GET /api/workouts/routine/` retorna `routine: null` quando a conta ainda não tem rotina. `today` é um número ISO de 1 (segunda) a 7 (domingo). `dates` e `sessions` alinham os sete dias da semana atual. Cada sessão correspondente traz `id` e `status`. `PUT` recebe o nome e a lista completa de sete IDs de fichas ou `null` para descanso. Por exemplo, com IDs ilustrativos:

```json
{"name": "PPL – Upper/Lower", "days": [12, 13, 14, null, 15, 16, null]}
```

A API exige sessão, confere a propriedade das fichas e exige CSRF no PUT. Um salvamento inválido conserva a última semana gravada.

A interface usa `GET /api/workouts/routines/` para consultar calendário e arquivadas, e `POST` nessa rota para criar e ativar. Em `/api/workouts/routines/{id}/`, `PUT` edita a semana, `PATCH` recebe `{"is_active": true}` ou `{"is_active": false}` e `DELETE` exclui. A troca bloqueia a conta durante a transação, arquiva a anterior e ativa a escolhida. Uma restrição parcial do PostgreSQL garante no máximo uma ativa por conta. A rota singular continua oferecendo leitura e edição da rotina ativa.

A migração `workouts/0006_multiple_weekly_routines` mantém as rotinas anteriores como ativas e preserva IDs e dias. No Render, após integrar o PR à branch `feat/iron-book-online-beta`, faça o deploy manual desse commit e confirme a aplicação de `0006` nos logs. O APK online atual carrega a interface pelo site. Para atualizar uma instalação local, preserve o `.env` e os volumes e execute na raiz:

```powershell
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d
```

## Roteiro de revisão

1. Na conta de teste, abra a ficha Push já existente e confira seus exercícios. Crie a rotina **PPL – Upper/Lower** e vincule Push à segunda-feira.
2. Use **Criar ficha** na terça para montar Pull com exercícios de costas e bíceps. Faça o mesmo para os dias de Legs, Upper e Lower. Deixe quinta e domingo como **Descanso**. Salve a rotina e recarregue.
3. Confira o destaque em **Hoje** e toque em terça. Inicie Pull e veja apenas os exercícios dessa ficha. Registre uma série e finalize. A sessão aparece em Progresso na data real.
4. Selecione quinta e confira o descanso. Edite a rotina e confirme que a sessão de Pull continua em Progresso. Alterne entre **Fichas** e **Progresso** em 393 px e desktop e confira a linha da aba ativa, o alinhamento e o foco pelo teclado.
5. Arquive **PPL – Upper/Lower**. Crie **Upper/Lower 2×** com Upper na segunda e quinta, Lower na terça e sexta e descanso nos demais dias. Recarregue, saia e entre novamente. Abra **Consultar arquivadas** e confira os sete dias da PPL. Reative-a para verificar a troca e verifique em **Progresso → Sessões** se o treino antigo permanece. Use uma segunda conta para conferir o isolamento.
