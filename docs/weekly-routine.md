# Rotina semanal

Em **Meus treinos → Fichas**, crie uma rotina com nome livre. Cada conta tem uma rotina semanal, de segunda a domingo. Em cada dia, selecione uma ficha própria ou **Descanso**. **Criar ficha** abre o editor da ficha no contexto daquele dia, com adição de exercícios em lote. **Salvar treino** grava a ficha e a seleciona no rascunho do dia. **Salvar rotina** confirma a programação. Uma ficha criada continua em Fichas mesmo se você cancelar a edição da rotina.

A rotina se repete semanalmente. O dia atual usa o fuso `America/Sao_Paulo` e fica marcado como **Hoje**. Toque em qualquer dia para consultar a ficha programada e iniciar um treino. Cada treino entra no histórico pela data em que foi executado. Alterar a rotina preserva as sessões, as séries e o progresso já registrado.

O cartão cruza a ficha e a data do dia selecionado com as sessões da conta. Uma sessão em andamento aparece no dia em que começou. Uma sessão concluída aparece pela data de término usada em **Progresso → Sessões**. **Ver resumo** abre as séries salvas. Sessões canceladas ficam fora do cartão. Se houver mais de uma conclusão da mesma ficha na data, o resumo mostra a mais recente. Ao iniciar a ficha de outro dia, o app registra a sessão na data real do treino.

Uma ficha pode ser usada em vários dias. Arquivá-la mantém o vínculo e bloqueia o início até a reativação. Excluir a ficha remove seus vínculos na rotina e esses dias voltam a **Descanso**. As sessões concluídas e seus dados históricos seguem as regras de preservação existentes.

## API e atualização

`GET /api/workouts/routine/` retorna `routine: null` quando a conta ainda não tem rotina. `today` é um número ISO de 1 (segunda) a 7 (domingo). `dates` e `sessions` alinham os sete dias da semana atual. Cada sessão correspondente traz `id` e `status`. `PUT` recebe o nome e a lista completa de sete IDs de fichas ou `null` para descanso. Por exemplo, com IDs ilustrativos:

```json
{"name": "PPL – Upper/Lower", "days": [12, 13, 14, null, 15, 16, null]}
```

A API exige sessão, confere a propriedade das fichas e exige CSRF no PUT. Um salvamento inválido conserva a última semana gravada.

A migração aditiva `workouts/0003_weekly_routine` cria as tabelas da rotina. Para atualizar uma instalação local existente, preserve o `.env` e os volumes e execute na raiz:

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
