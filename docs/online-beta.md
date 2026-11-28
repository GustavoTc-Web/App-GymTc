# Beta online do Iron Book

A branch `feat/iron-book-online-beta` parte de `b0c35bc`, a versão local com check-in por imagem e legenda, fotos dos membros e classificação mensal. O beta usa banco, arquivos, chaves e contas próprios.

## Hospedagem com orçamento de R$ 0

O Blueprint cria um serviço web Docker no **Render Free**, com HTTPS no subdomínio atribuído. React e Django usam a mesma origem. Banco e arquivos ficam em um projeto separado no **Supabase Free**. A recuperação de senha pode ser ativada depois com **Brevo Free** por HTTPS. [Render Free](https://render.com/docs/free) · [Preços do Supabase](https://supabase.com/pricing) · [Brevo Free](https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan)

Use um workspace Render Hobby sem método de pagamento para que exceder franquias suspenda o serviço ou novos builds. Confira o plano antes de aplicar o Blueprint. O Render adormece após 15 minutos sem tráfego e pode suspender serviços Free com tráfego externo incomum. O Supabase Free inclui 500 MB de banco e 1 GB de arquivos e pode pausar projetos inativos por uma semana. O Brevo Free admite até 300 envios diários. [Limites do Render](https://render.com/docs/free) · [Supabase Free](https://supabase.com/pricing)

## Configurar as contas e publicar

1. No [Supabase Dashboard](https://supabase.com/dashboard), crie um projeto novo em uma organização **Free**, desative a **Data API** em **Advanced Options** e use uma senha nova de banco. Em **Connect**, copie a URI do **Session pooler** (porta 5432) para `DATABASE_URL` no Render. Preencha a senha na URI, codificando caracteres especiais. O pooler funciona por IPv4 no plano gratuito. [Conexão PostgreSQL](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. No mesmo projeto, em **Storage → New bucket**, crie `iron-book-private` com **Public bucket** desligado. Deixe o bucket sem políticas de leitura ou escrita para clientes. Em **Storage → Settings → S3 Connection**, habilite S3 e gere um par de chaves exclusivo do beta. No Render, configure `SUPABASE_S3_ENDPOINT`, `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY_ID` e `SUPABASE_S3_SECRET_ACCESS_KEY`. As chaves ficam no servidor. O Django lê os objetos pelas rotas autenticadas, sem links públicos ou assinados. [Chaves S3](https://supabase.com/docs/guides/storage/s3/authentication) · [Buckets privados](https://supabase.com/docs/guides/storage/buckets/fundamentals)
3. No [Render Dashboard](https://dashboard.render.com/), conecte o GitHub com acesso somente a `GustavoTc-Web/App-GymTc`. Em **New → Blueprint**, escolha a branch `feat/iron-book-online-beta` e `render.yaml`. Confira que aparece um único serviço **Free** e nenhum disco ou banco Render. Preencha as variáveis diretamente no painel. O Render gera `DJANGO_SECRET_KEY`. O aplicativo usa o subdomínio atribuído como origem de convites, cookies, CSRF e recuperação.
4. Aguarde o deploy saudável. A imagem aplica as migrações e, em um catálogo vazio, carrega 20 exercícios. Abra `/api/health/` no domínio fornecido e execute o roteiro abaixo.

O Render Free não oferece shell. Para criar uma conta administrativa, use um terminal confiável conectado **ao banco do beta** pelo Session pooler. Na pasta `backend`, instale `requirements.txt`, configure a variável `DATABASE_URL` e uma chave Django temporária no processo local e rode `python manage.py createsuperuser`. Nenhum arquivo de configuração local precisa ser alterado. GIFs só ficam disponíveis aos usuários depois da autorização no Admin.

## Ativar a recuperação de senha

Enquanto faltar a chave ou o remetente, **Esqueci minha senha** mostra “Recuperação de senha por e-mail temporariamente indisponível”. Login, cadastro e alteração de senha em **Segurança** continuam disponíveis.

Para ativar, selecione o plano **Free** no [Brevo](https://app.brevo.com/). Em **Settings → Senders, Domains & Dedicated IPs → Senders**, verifique um remetente. Em **SMTP & API → API Keys**, gere uma chave. Em **Render → serviço iron-book-beta → Environment**, adicione `BREVO_API_KEY` e `DJANGO_DEFAULT_FROM_EMAIL` com o remetente verificado. Desative o rastreamento de links no Brevo. Depois de aplicar as variáveis, solicite uma recuperação com uma conta de teste real e confirme que o link abre no domínio do beta e só funciona uma vez. [API de envio](https://developers.brevo.com/reference/send-transac-email)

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
