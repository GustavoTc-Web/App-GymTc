# Testar autenticação e praticar back-end

## Preparar a atualização

Inicie o Docker Desktop e execute na raiz, preservando `.env` e volumes:

```powershell
docker compose up -d db
docker compose run --rm backend python manage.py migrate
docker compose up -d --build
docker compose exec backend python manage.py check --database default
docker compose exec backend python manage.py test
docker compose exec frontend npm run build
```

Nenhuma migração nova é esperada nesta etapa. Os testes usam um banco de teste separado, criado e removido pelo Django; não execute a suíte com credenciais de produção. Não remova volumes nem recrie o banco de uso para testar autenticação.

## Roteiro no navegador

Use sempre `http://localhost:5173` neste roteiro. Trocar para `127.0.0.1` troca o host dos cookies.

1. Abra uma janela privada e visite `http://localhost:5173/#/meus-treinos`. A aplicação deve mostrar carregamento antes de levar ao login, sem exibir a página privada.
2. Vá para **Criar conta**. Preencha **Como você quer ser chamado?**; teste nome vazio/só espaços, e-mail inválido, senha curta/comum/só numérica e confirmação diferente. Confira mensagens junto dos campos e foco no primeiro campo inválido. O nome tem limite de 150 caracteres.
3. Cadastre um endereço de teste com senha forte. Deve aparecer confirmação e a tela de login com o e-mail preenchido; o cadastro não deve autenticar automaticamente.
4. Tente cadastrar novamente o mesmo e-mail, alterando maiúsculas e minúsculas. A conta duplicada deve ser recusada.
5. No login, teste a senha incorreta e um e-mail inexistente. A mensagem deve ser a mesma. Depois entre com as credenciais válidas, usando maiúsculas no e-mail.
6. Em **Meus treinos**, confira a saudação pelo nome, suas fichas (ou estado vazio, se não houver nenhuma) e o botão **Sair**. Se cadastrou Gustavo, deve ver **Olá, Gustavo!**. Recarregue: nome e sessão devem permanecer. Uma conta antiga sem nome deve continuar entrando e ver apenas **Olá!**. O roteiro das fichas está em [workouts.md](workouts.md).
7. Clique em **Editar nome**, teste vazio/só espaços e depois salve `  Ana-María d’Ávila O'Connor  `. A saudação deve atualizar e remover apenas espaços externos. Recarregue para conferir persistência. Teste também Cancelar: o nome salvo deve continuar igual. A conta deve permanecer autenticada depois de salvar.
8. Abra a mesma página em outra aba. Saia pela primeira. Ao voltar para a outra, ela deve conferir a sessão e retornar ao login com aviso. O backend recusa a sessão imediatamente; a aba visível também verifica a cada minuto.
9. Para testar perda do cookie, entre novamente e remova apenas `sessionid` deste host nas ferramentas do navegador. Volte à página ou recarregue: deve pedir login. A expiração no servidor também é coberta nos testes automatizados.
10. Clique em **Sair**. Verifique a mensagem de sucesso e que uma recarga ou navegação para `#/meus-treinos` continua pedindo login.
11. Nas ferramentas de rede, confira: GET CSRF antes de cada POST/PATCH; cookie `sessionid` HttpOnly; cookie CSRF HttpOnly; cabeçalho `X-CSRFToken`; nenhuma senha em URL e nenhuma credencial em localStorage/sessionStorage. A senha aparece apenas no corpo da requisição de autenticação, protegido por HTTPS em produção.
12. Para falha de conexão, após carregar a página use o modo offline das ferramentas do navegador e envie o formulário. Deve aparecer erro de conexão e o botão voltar a aceitar tentativa após a resposta/timeout. Reative a conexão ao terminar. Cliques repetidos enquanto aparece **Entrando…**, **Criando conta…**, **Salvando…** ou **Saindo…** não devem disparar novas escritas.
13. Confira em desktop e larguras de 360/390 px: sem rolagem horizontal, campos legíveis, botões alcançáveis, mensagens sem corte. Use apenas Tab, Shift+Tab e Enter para preencher e enviar. Foco deve ser visível em inputs, links e botões. Zoom de 200% não deve esconder a funcionalidade.

## Roteiro no Insomnia

Use **No Auth**: a autenticação acontece por cookies, sem bearer token. Mantenha o armazenamento e envio de cookies do cliente ativados. O Insomnia não compartilha automaticamente o cookie jar com o navegador.

Defina a base como `http://localhost:5173`, para passar pelo mesmo proxy do React. Para os POSTs e PATCH, configure:

```http
Content-Type: application/json
Origin: http://localhost:5173
X-CSRFToken: TOKEN_MASCARADO_OBTIDO_NO_GET_CSRF
```

O cookie `csrftoken` precisa seguir automaticamente junto com o cabeçalho. Apenas o cabeçalho sem o cookie, ou apenas o cookie sem o cabeçalho, não basta. O fato de o Insomnia não impor as restrições de mesma origem do navegador não elimina a validação CSRF feita no servidor.

### 1. Consultar sessão antes de entrar

`GET /api/auth/me/` → `403`, com `code: not_authenticated`.

### 2. Obter CSRF

`GET /api/auth/csrf/` → `200`, com `{"csrfToken":"..."}`. Copie o valor JSON para `X-CSRFToken`. Confira o cookie `csrftoken` no cookie jar; não remova nem altere seu valor. A resposta não deve ser armazenada em cache.

### 3. Cadastrar

`POST /api/auth/register/`, com cookie, token e JSON:

```json
{
  "first_name": "Gustavo",
  "email": "Aluna@example.com",
  "password": "Treino#Seguro_2026!",
  "password_confirmation": "Treino#Seguro_2026!"
}
```

Espere `201` e mensagem para entrar. `GET /api/auth/me/` ainda deve retornar `403`. Se já cadastrou esse endereço em outro teste, use um novo endereço de teste; não apague usuários existentes para repetir o roteiro.

### 4. Entrar

Busque novamente o CSRF e atualize o cabeçalho. Envie `POST /api/auth/login/`:

```json
{
  "email": "ALUNA@example.com",
  "password": "Treino#Seguro_2026!"
}
```

Espere `200` com `user` contendo somente `id`, `email` normalizado e `first_name`. Confira o cookie `sessionid`, com HttpOnly e SameSite=Lax. O cookie CSRF é renovado no login; para o próximo POST obtenha outro token. O identificador de sessão não é retornado no JSON.

`GET /api/auth/me/` deve retornar `200` com os mesmos dados básicos. Sem cookie de sessão, retorna `403`.

### Editar o próprio nome

Com a sessão válida, busque outro CSRF e envie `PATCH /api/auth/me/`:

```json
{
  "first_name": "  Gustavo  "
}
```

Espere `200` com `user.first_name` igual a `Gustavo`. Uma nova consulta GET deve manter esse valor, e o cookie de sessão deve continuar o mesmo. O corpo aceita somente `first_name`: incluir `id` ou `user_id` de outra pessoa, e-mail, senha ou permissões deve retornar `400`, sem alterar nada. Nome vazio/só espaços, nulo, ausente ou com mais de 150 caracteres também retorna `400`.

Com sessão, mas sem `X-CSRFToken`, o PATCH deve retornar `403 / csrf_failed`. Em outro cookie jar sem sessão, obtenha CSRF e envie o PATCH com o token correto: deve retornar `403 / not_authenticated`. Isso verifica a autenticação sem confundi-la com a ausência de CSRF. Não existe rota de edição por ID de usuário.

### 5. Recusar CSRF incorreto e sair corretamente

Envie `POST /api/auth/logout/` com corpo `{}`, mantendo os cookies, mas removendo `X-CSRFToken`: deve retornar `403 / csrf_failed`. A sessão deve continuar válida em `GET /api/auth/me/`.

Busque novo CSRF, atualize o cabeçalho e repita `POST /api/auth/logout/` com `{}`: deve retornar `200` e mensagem de saída. O cookie de sessão é removido/expirado, e uma nova consulta a `me` retorna `403`. `GET /api/auth/logout/` não executa logout; com sessão válida retorna `405`.

### 6. Casos negativos adicionais

- Cadastro sem token ou sem cookie CSRF: `403 / csrf_failed`, inclusive anônimo.
- Login sem token ou com token inválido: `403 / csrf_failed`, inclusive anônimo.
- Token e cookie corretos, mas `Origin: https://origem-nao-permitida.example`: `403 / csrf_failed`.
- Senha fraca, confirmação diferente, e-mail duplicado ou inclusão de `is_staff`, `is_superuser`, `groups` ou `user_permissions`: `400` no cadastro, sem criar conta privilegiada.
- E-mail desconhecido, senha incorreta ou conta inativa no login: `401`, com a mesma mensagem.
- Mais de 10 logins/minuto ou 5 cadastros/hora do mesmo IP: `429`, com `Retry-After`. Tentativas inválidas também contam; atrás do Vite a cota é compartilhada. Aguarde o prazo em vez de reiniciar o processo para contornar o limite.

Em HTTP local, os cookies não têm Secure porque `DJANGO_DEBUG=true`. Em produção, `DEBUG=false` exige HTTPS, ativa Secure nos dois cookies e requer hosts/origens HTTPS reais. HttpOnly continua ativo nos dois ambientes. Não relaxe essas flags para corrigir um proxy de produção mal configurado.

## Caminho do nome no código

1. `frontend/src/AuthForm.tsx` coleta **Como você quer ser chamado?** e envia `first_name`; `NameEditor.tsx` coleta a edição, chama `updateName` em `api.ts` e usa PATCH com cookie de sessão e CSRF.
2. `backend/accounts/serializers.py` valida obrigatoriedade, espaços e limite. No cadastro, `RegisterSerializer` passa o nome ao manager; na edição, `UpdateNameSerializer` grava somente `first_name`.
3. `backend/accounts/views.py` fornece a instância `request.user` ao PATCH; `accounts.User.first_name` já existe no PostgreSQL, sem migração nova. `UserSerializer` inclui o nome nas respostas de login, consulta e edição.
4. `frontend/src/App.tsx` usa o usuário retornado para mostrar **Olá, Gustavo!** ou **Olá!**, sem fallback para o e-mail. Depois de recarregar, consulta novamente o nome persistido pela API.
