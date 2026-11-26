# Grupos e check-ins no Iron Book

## Prévia local

Na pasta `frontend` da worktree, execute `npm ci` e `npm run dev -- --host 127.0.0.1 --port 5178`. Abra `http://127.0.0.1:5178/groups-preview.html`. Abra **Clube do Ferro** para ver publicações e o ranking de exemplo. A prévia não precisa de autenticação ou Django. Mídias escolhidas, publicações e remoções ficam em memória e são descartadas ao recarregar. A página de prévia é exclusiva do servidor Vite de desenvolvimento.

No app autenticado, **Vincular treino** usa a lista paginada de sessões concluídas da própria pessoa. A publicação sem foto ou legenda usa `POST /api/groups/{group_id}/activity/` com `{ "session_id": 42 }`. O feed e a remoção seguem os endpoints atuais. O app aguarda a confirmação da API antes de mostrar sucesso. Foto, legenda e classificação mensal ficam na prévia até a integração abaixo.

## Contrato proposto para o Django

- **Publicação.** Amplie `POST /api/groups/{group_id}/activity/` para aceitar multipart com `photo`, `caption` e `session_id` opcionais. Exija foto ou sessão. Preserve o JSON atual para clientes que compartilham só a sessão. Use a pessoa autenticada e confirme participação ativa e propriedade da sessão concluída, caso vinculada. Limites propostos para alinhar com o formulário: JPEG, PNG ou WebP até 5 MB e legenda até 500 caracteres. Valide o conteúdo do arquivo no servidor e ofereça uma URL de leitura protegida pela associação ao grupo.
- **Dia e unicidade.** Grave o dia do treino em `America/Sao_Paulo` com base no início da sessão. Para foto sem sessão, use o dia da publicação. Imponha unicidade de pessoa, grupo e dia de treino de forma transacional. Responda `409` com `detail` em caso de repetição, inclusive em tentativas simultâneas. Defina a migração de atividades antigas com mais de uma ocorrência no dia. O total por dias distintos permite preservá-las no feed.
- **Feed e remoção.** Mantenha a resposta paginada. Inclua `published_at`, `caption`, `photo_url`, `workout_linked` e, se disponível, `author_photo_url`. Para atividades antigas, preserve `display_name`, `completed_at` e `is_own`. Foto sem sessão terá `completed_at: null`. Exponha somente o indicador de conclusão para membros. Preserve a rota de remoção e autorize o autor no servidor, retirando a foto do acesso do grupo e descontando a publicação do ranking quando for aplicável.
- **Classificação.** Sugestão de leitura em `GET /api/groups/{group_id}/ranking/?month=YYYY-MM`. Calcule dias distintos no mês inteiro, fora da paginação do feed. Retorne todos os membros atuais, inclusive com zero, em ordem por dias decrescentes, com posição de competição `1, 2, 2, 4`. Inclua nome, avatar autorizado opcional, quantidade de dias e posição. Confirme participação no grupo antes de retornar dados.

Exemplo de publicação com foto e treino, usando a sessão e o CSRF já exigidos pelas escritas:

```http
POST /api/groups/7/activity/
Content-Type: multipart/form-data
X-CSRFToken: <token>

photo=<arquivo JPEG>
caption=Treino feito
session_id=42
```

```json
{
  "id": 61,
  "display_name": "Luana Martins",
  "published_at": "2026-11-26T18:30:00-03:00",
  "completed_at": "2026-11-26T18:15:00-03:00",
  "is_own": true,
  "caption": "Treino feito",
  "photo_url": "/api/groups/7/activity/61/photo/",
  "workout_linked": true
}
```

Exemplo de resposta da classificação para `month=2026-11`:

```json
{
  "month": "2026-11",
  "results": [
    {"member_id": 12, "display_name": "Camila", "photo_url": null, "rank": 1, "check_in_days": 4},
    {"member_id": 18, "display_name": "Bruno", "photo_url": null, "rank": 2, "check_in_days": 3},
    {"member_id": 23, "display_name": "Luana", "photo_url": null, "rank": 2, "check_in_days": 3},
    {"member_id": 27, "display_name": "Beatriz", "photo_url": null, "rank": 4, "check_in_days": 0}
  ]
}
```

No APK físico, use o Wi-Fi configurado para abrir o app autenticado e conferir seleção da sessão, confirmação do servidor e remoção. Em build de desenvolvimento, abra a página de prévia para testar galeria e câmera do WebView, incluindo permissões, cancelamento e a retomada do formulário após voltar do seletor nativo.
