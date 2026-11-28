# Beta online do Iron Book

A branch `feat/iron-book-online-beta` parte de `b0c35bc`, a versão local com check-in por imagem e legenda, fotos dos membros e classificação mensal. O beta usa banco, arquivos, chaves e contas próprios.

## Hospedagem proposta

O `render.yaml` descreve um serviço web Render Starter com TLS, um PostgreSQL 17 gerenciado sem acesso externo e um disco separado para fotos e GIFs. O mesmo contêiner serve React e Django na mesma origem. O app usa o domínio HTTPS atribuído ao serviço para convites e recuperação de senha. Os arquivos privados são entregues pelas rotas autenticadas do Django. O disco de mídia só é montável por uma instância. [Render Blueprint](https://render.com/docs/blueprint-spec) · [Discos persistentes](https://render.com/docs/disks)

| Recurso | Estimativa mensal |
| --- | ---: |
| Web Starter | US$ 7,00 |
| PostgreSQL `0.1c-256mb` | US$ 6,00 |
| Armazenamento do PostgreSQL, 1 GB | US$ 0,30 |
| Disco de fotos e GIFs, 1 GB | US$ 0,25 |
| **Total estimado** | **US$ 13,55** |

Estimativa para o workspace de entrada, antes de impostos, excedentes de tráfego e eventual custo do provedor SMTP. A URL `.onrender.com` inclui HTTPS. Confira os valores apresentados pelo Render antes de criar recursos. [Tabela oficial do Render](https://render.com/pricing) · [Hospedagem Docker e TLS](https://render.com/hosting/docker)

## Publicar após aprovação do custo

1. Entre no [painel do Render](https://dashboard.render.com/) e conecte o GitHub com acesso somente a `GustavoTc-Web/App-GymTc`. Em **New → Blueprint**, escolha esse repositório, a branch `feat/iron-book-online-beta` e o arquivo `render.yaml`. Revise os recursos e a cobrança.
2. Preencha `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD` e `DJANGO_DEFAULT_FROM_EMAIL` no Render. Use credenciais novas e um remetente verificado no provedor de e-mail. O Blueprint usa porta 587 com STARTTLS. Guarde esses valores no painel.
3. O Render gera `DJANGO_SECRET_KEY` e injeta a conexão interna `DATABASE_URL`. A aplicação usa `RENDER_EXTERNAL_HOSTNAME` como origem HTTPS. Se for adotar um domínio próprio, configure o TLS nesse domínio e defina `APP_PUBLIC_ORIGIN` para ele. O mesmo hostname será usado nos convites, e-mails, cookies e verificação CSRF.
4. Aguarde o status saudável. Na inicialização, a imagem aplica migrações, preenche um catálogo vazio com 20 exercícios e reúne os arquivos estáticos do Admin. Uploads de GIFs exigem revisão de permissão no Admin. O disco preserva mídias entre reinícios. Configure a rotina de backup de banco e mídia antes de depender desses dados.
5. Confira o plano e a URL no painel. Abra `/api/health/` no domínio obtido e rode o teste de convite abaixo. Envie um e-mail real de recuperação de senha a uma conta de teste e abra seu link. A publicação deve ser validada pela URL atribuída pelo Render, com o notebook desligado.

Para administrar o catálogo e demonstrações, crie uma conta administrativa pelo shell do **serviço do beta** com `python manage.py createsuperuser --settings=config.beta`. Faça isso pelo acesso autenticado do provedor. As contas iniciais, o catálogo de demonstrações e as mídias do notebook ficam na instalação local.

## Convite, check-in e persistência

1. Com a primeira conta, crie um grupo e gere o convite nas configurações. Confira se a URL começa no domínio HTTPS do beta.
2. Abra o link deslogado com a segunda conta. Crie a conta ou entre. Se recarregar durante o login ou cadastro no mesmo endereço, a prévia continua disponível. Confira o nome do grupo, confirme em **Entrar no grupo** e verifique que a pessoa aparece em **Membros**.
3. Reabra o link autenticado e confira **Você já participa deste grupo**. Em **Grupos**, teste também **Entrar com convite** com o link completo copiado. Gere e revogue outro convite e confira a mensagem de revogação.
4. Com a segunda conta, publique uma foto com legenda. Recarregue como a primeira e abra a foto. Em uma terceira conta que não tenha entrado, a URL da foto deve retornar 404. Confira o catálogo ao adicionar um exercício a uma ficha.
5. Em um celular físico com o Wi-Fi desligado, abra o site e depois teste o APK. Confira galeria, câmera e a opção de colar o link recebido pelo WhatsApp no app.

## Gerar o APK de teste depois de conhecer a URL

Na worktree do beta, com Node, JDK e Android SDK disponíveis, use o endereço HTTPS confirmado no painel. O build instalável do beta usa o pacote `app.ironbook.mobile.beta`, separado do APK Wi-Fi.

```powershell
Set-Location frontend
$env:IRON_BOOK_BETA_ORIGIN = Read-Host 'Origem HTTPS publicada e verificada'
npm.cmd ci
npm.cmd run android:debug
```

O APK fica em `frontend/android/app/build/outputs/apk/debug/app-debug.apk`. Em caso de erro de cache do Gradle no Windows, use a [compilação Linux via Docker](android-development.md), passe também `-e IRON_BOOK_BETA_ORIGIN` ao `docker run` e use uma pasta de saída separada. O script Linux grava `Iron-Book-beta-debug.apk`. Abra o arquivo apenas nos dispositivos de teste.
