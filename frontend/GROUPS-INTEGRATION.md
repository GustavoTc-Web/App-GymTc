# Grupos e check-ins no Iron Book

## Prévia local

Na pasta `frontend` da worktree, execute `npm ci` e `npm run dev -- --host 127.0.0.1 --port 5178`. Abra `http://127.0.0.1:5178/groups-preview.html`. Abra **Clube do Ferro** para ver publicações e o ranking de exemplo. A prévia não precisa de autenticação ou Django. Mídias escolhidas, publicações e remoções ficam em memória e são descartadas ao recarregar. A página de prévia é exclusiva do servidor Vite de desenvolvimento.

No app autenticado, abra `/#/grupos` e escolha um grupo. Em **Fazer check-in**, tire uma foto ou escolha uma imagem da galeria (inclusive um print), confira a prévia e acrescente uma legenda se quiser. A publicação funciona com zero fichas e sessões. O app aguarda a confirmação da API antes de mostrar sucesso e preserva o formulário se o envio falhar.

## API e persistência

- **Publicação.** `POST /api/groups/{group_id}/activity/` aceita multipart com `photo`, `caption` e `session_id`. Exige foto ou sessão própria concluída. Continua aceitando o JSON `{"session_id": 42}` para compartilhar só a sessão. A legenda tem até 500 caracteres.
- **Dia e unicidade.** O dia de uma sessão é o de seu início em `America/Sao_Paulo`. Para foto avulsa, vale o dia da publicação. Foto e treino na mesma publicação contam como um dia. A API usa transação com bloqueio do grupo e uma restrição no banco para permitir um novo check-in por pessoa, grupo e dia. Uma nova publicação no mesmo dia recebe `409`. Repetir o envio da mesma sessão, sem foto ou legenda, retorna a publicação já existente.
- **Atividades antigas.** A migração `challenges.0002` adiciona campos sem reescrever as atividades. O feed preserva todas as entradas, inclusive duplicatas no mesmo dia. A classificação deriva o dia dessas entradas da sessão e conta cada dia uma vez. Ao remover uma publicação, o dia continua contando se houver outra entrada naquele dia.
- **Feed e privacidade.** A leitura continua paginada e exige participação ativa. Os campos `photo_url` e `author_photo_url` são URLs privadas. A resposta informa se há treino vinculado e quando foi concluído. Nome da ficha, IDs de sessões, exercícios, cargas e séries ficam no histórico pessoal. Só o autor pode remover o próprio post.
- **Classificação.** `GET /api/groups/{group_id}/ranking/?month=YYYY-MM` considera todo o mês, inclui membros com zero e usa posições como `1, 2, 2, 4`. A leitura exige participação ativa.
- **Fotos.** A saída é JPEG com orientação normalizada e metadados de origem removidos. O servidor valida JPEG, PNG ou WebP até 5 MB e 4096 px por lado. Cada grupo pode ter uma foto própria, alterada por `POST /api/groups/{group_id}/photo/` com um campo multipart `photo`, ou removida por `DELETE` na mesma rota. Ambas as operações exigem CSRF e o responsável. A foto de cada membro usa o arquivo de perfil já salvo, sem recorte adicional. As três rotas de imagem verificam a participação no grupo a cada leitura e impedem cache compartilhado ou persistente. Os arquivos usam o volume de mídia existente, fora de uma rota estática pública.

Exemplo de check-in com imagem, usando a sessão de login e o CSRF exigidos pelas escritas:

```http
POST /api/groups/7/activity/
Content-Type: multipart/form-data
X-CSRFToken: <token>

photo=<arquivo PNG>
caption=Treino de perna
```

```json
{
  "id": 61,
  "display_name": "Luana Martins",
  "published_at": "2026-11-26T18:30:00-03:00",
  "completed_at": null,
  "is_own": true,
  "caption": "Treino de perna",
  "photo_url": "/api/groups/7/activity/61/photo/",
  "author_photo_url": null,
  "workout_linked": false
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

## Teste local e APK

Aplique as migrações com o Compose antes de subir esta versão. Mantenha o nome do projeto Compose e a configuração Wi-Fi do [guia Android](../docs/android-development.md) para reutilizar a base e as mídias locais. O APK de desenvolvimento abre a interface servida pelo Vite pela rede Wi-Fi. Mantenha o endereço da LAN e a porta gravados no APK. O navegador e o WebView usam a mesma origem para carregar a interface, abrir a sessão e obter o CSRF.

No PowerShell, use o `compose.yaml` da worktree como primeiro arquivo. Ele define qual pasta será montada em `/app` pelos dois contêineres. Passe o arquivo Wi-Fi e o `.env` da instalação local. Ajuste os caminhos se o clone estiver em outra pasta. O valor de `IRON_BOOK_WIFI_IP` deve corresponder ao endereço do notebook gravado no APK.

```powershell
$root = 'C:\Users\gusta\Desktop\App-GymTc'
$tree = Join-Path $root '.local\worktrees\groups-real-check-ins'
$docker = 'C:\Users\gusta\AppData\Local\Programs\DockerDesktop\resources\bin\docker.exe'
$env:IRON_BOOK_WIFI_IP = '192.168.15.162'
$compose = @('compose', '-p', 'gymtc', '--env-file', "$root\.env", '-f', "$tree\compose.yaml", '-f', "$root\compose.android-dev.yaml")
& $docker @compose build backend frontend
& $docker @compose up -d db
& $docker @compose run --rm --no-deps backend python manage.py migrate --noinput
& $docker @compose up -d --no-deps --wait backend
& $docker @compose up -d --no-deps --wait frontend
```

No computador, abra `http://localhost:5173/#/grupos`. No celular, conectado ao mesmo Wi-Fi, teste `http://192.168.15.162:5173/api/health/` no navegador, então reabra o APK existente. O projeto Compose `gymtc` reaproveita os volumes atuais e só o Vite é acessível pelo Wi-Fi.

1. Abra **Grupos**, entre no grupo e publique um print com legenda opcional. Use uma conta sem ficha ou sessão criada.
2. Recarregue como outro membro e confira a publicação e a foto. Em outra sessão autenticada, sem participação, tente abrir o mesmo endereço da foto e confirme o bloqueio.
3. Confira **Classificação**, troque de mês e remova a publicação pela conta autora. Confira a contagem após recarregar.
4. Em **Membros**, confira a foto de perfil e as iniciais. Como responsável, abra **Configurações**, selecione **Alterar foto do grupo**, confira a prévia e salve. Confira a imagem no cabeçalho e na lista. Volte para trocar ou remover a foto.
5. No APK, confira galeria, câmera, permissões, cancelamento e retorno ao formulário. O seletor nativo depende do Android e do WebView do aparelho.
