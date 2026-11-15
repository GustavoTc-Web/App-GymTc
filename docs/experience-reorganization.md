# Reorganização da experiência

## Branches e ordem de revisão

Em 15/11/2026, os PRs [#5](https://github.com/GustavoTc-Web/App-GymTc/pull/5) e [#6](https://github.com/GustavoTc-Web/App-GymTc/pull/6) continuam abertos. Base inspecionada: `feat/private-friend-groups`, commit `62cfde7`, sem alterações locais rastreadas. Não foram fornecidos os quatro prints mencionados: o anexo continha apenas o pedido em texto. A reorganização segue os requisitos escritos e a paleta existente.

As entregas têm branches e PRs separados, sem merge/deploy:

1. `feat/profile-and-security`, baseada em `feat/private-friend-groups`: perfil e segurança.
2. `feat/workouts-and-progress`, a criar a partir da primeira: fichas e progresso.
3. `feat/groups-navigation`, a criar a partir da segunda: navegação de grupos.

Cada PR deve mostrar apenas sua entrega contra a branch anterior. Revisar #5 → #6 → perfil → fichas/progresso → grupos. Ajustar a base dos PRs quando o anterior for integrado, sem force push ou reescrita nesta tarefa.

## Entrega 1 — perfil e segurança

O cabeçalho usa avatar/iniciais e nome, com links Meu perfil/Segurança e Sair. O perfil reutiliza `first_name` (150 caracteres) por `NameEditor.tsx`; e-mail fica somente para leitura. Meus treinos deixa de mostrar o editor de nome. Não foram adicionados outros dados pessoais.

`User.photo` é opcional, adicionado por `accounts/0002_user_photo`. Contas antigas recebem campo vazio; nome, e-mail, senha, IDs e sessões não mudam. A única dependência nova é **Pillow 13.0.0**, com hashes no lock, para verificar/decodificar imagens reais. Versão e wheel Python 3.13 conferidos no [PyPI oficial](https://pypi.org/project/pillow/13.0.0/); a [documentação Pillow](https://pillow.readthedocs.io/en/stable/reference/Image.html) explica verificação e limites de descompressão.

São aceitos JPEG/PNG/WebP de até 3 MB, 4096 × 4096 e um frame. O backend verifica conteúdo real, decodifica, corrige orientação e regrava em JPEG de até 512 × 512 sem metadados originais. SVG/GIF, animação, conteúdo falso, dimensões excessivas e campos extras são rejeitados. O nome do arquivo é UUID, nunca o nome original. O caminho `avatars/` usa **o mesmo MEDIA_ROOT e volume persistente exercise_media**; não há cópia para o Git/frontend nem alias público de `/media/`.

Upload/substituição e remoção exigem sessão e CSRF. O alvo é sempre a pessoa autenticada, sem ID selecionável. `photo_url` aparece nos dados básicos da conta; a rota autentica novamente e só entrega a versão atual do próprio usuário, com no-store/nosniff. Outro usuário não consegue abrir a URL. Substituir/remover desvincula no banco transacionalmente e limpa o arquivo antigo após commit. Se a limpeza de disco falhar, o arquivo órfão continua inacessível pela API e um aviso genérico é registrado; não há limpeza indiscriminada de mídia.

### Senhas e sessões

Troca autenticada usa `PasswordChangeForm`: exige senha atual, nova senha/confirmação e os validadores do Django. `update_session_auth_hash` mantém a sessão atual e renova sua chave; as outras sessões dessa conta são invalidadas pelo hash ao próximo acesso. Redefinição usa `PasswordResetForm`, `default_token_generator` e `SetPasswordForm`, conforme os [mecanismos nativos do Django 5.2](https://docs.djangoproject.com/en/5.2/topics/auth/default/).

O link expira em **uma hora**. Não há tabela de token puro nem token nas respostas comuns da API. UID/token ficam no fragmento `/#/redefinir-senha/<uid>/<token>`, enviado à confirmação somente no corpo JSON. O backend bloqueia a linha do usuário antes de conferir e salvar, tornando duas confirmações concorrentes de uso único. Mudar senha, redefinir ou um login posterior à geração invalidam o token pelo mecanismo nativo. Não há login automático após redefinir; a sessão desta aba é encerrada, e as demais da conta ficam inválidas pelo hash na próxima consulta. Recuperação não modifica nome/foto/e-mail.

E-mail existente, inexistente, inativo ou conta sem senha utilizável recebem a mesma resposta genérica. Formato de e-mail inválido retorna validação. Há limites DRF de 5 pedidos de redefinição/hora por IP, 10 confirmações/hora por IP, 10 trocas/hora por usuário e 30 alterações de foto/hora por usuário. São aproximados, por processo/cache local; antes de abrir ao público, usar limites na infraestrutura/cache compartilhado e revisar diferenças de tempo do envio síncrono que podem facilitar enumeração. Não registrar corpos, cookies ou links na infraestrutura.

No Compose local, **o backend de console imprime o e-mail e o link nos logs; não envia e-mail real**. Essa saída é intencional somente no desenvolvimento e deve permanecer privada. `APP_PUBLIC_ORIGIN` gera os links, sem usar Host recebido. Fora do Compose, o padrão com DEBUG=false é SMTP, que requer transporte configurado; nunca deixar console em produção. Verificação de e-mail ainda não foi implementada.

### Endpoints

Todos sob `/api/auth/`. Escritas exigem CSRF, inclusive pedidos/confirmações anônimos.

| Método / caminho | Dados |
| --- | --- |
| PATCH `me/` | Nome existente: `{first_name}` |
| POST `photo/` | Multipart com um campo `photo` |
| DELETE `photo/` | Corpo vazio ou `{}`; remove somente a própria foto |
| GET `photo/<version>/` | Arquivo atual privado; sem seleção de usuário |
| POST `password/change/` | `{current_password, new_password, new_password_confirmation}` |
| POST `password/reset/` | `{email}`; resposta genérica |
| POST `password/reset/confirm/` | `{uid, token, new_password, new_password_confirmation}` |

`Account.tsx` contém menu/perfil/formulários. `api.ts` renova CSRF antes da escrita e usa cookies na mesma origem. `accounts/profile_views.py` e `photos.py` validam/guardam/entregam a foto; `security_views.py` usa formulários/tokens do Django. `serializers.py` retorna o nome existente e a URL privada; o cabeçalho e o perfil atualizam após a resposta.

### Atualizar no notebook

Preserve `.env`, banco e volumes. Na raiz, com Docker Desktop aberto:

```powershell
git fetch origin
git switch feat/profile-and-security
git pull --ff-only
docker compose build backend frontend
docker compose up -d db
docker compose run --rm backend python manage.py migrate --noinput
docker compose up -d
docker compose exec -T backend python manage.py check --database default
docker compose exec -T backend python manage.py migrate --check
```

O rebuild do backend é necessário para instalar Pillow. O Compose já fornece os padrões abaixo; podem ser acrescentados ao `.env` existente sem sobrescrever credenciais:

```dotenv
APP_PUBLIC_ORIGIN=http://localhost:5173
DJANGO_EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
DJANGO_DEFAULT_FROM_EMAIL=GymTC <no-reply@localhost>
```

Em outro ambiente, configurar `DJANGO_EMAIL_BACKEND`, `DJANGO_DEFAULT_FROM_EMAIL` e, para SMTP, `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_HOST_USER`, `DJANGO_EMAIL_HOST_PASSWORD` e `DJANGO_EMAIL_USE_TLS` no processo do backend. O Compose atual é exclusivamente local e não publica esses parâmetros SMTP. Não colocar credenciais em variáveis VITE ou no Git. HTTPS/origens/cookies seguros continuam obrigatórios em produção.

### Roteiro manual da entrega 1

1. Use **conta de teste** em `http://localhost:5173`. Abra o menu por clique/teclado, Meu perfil, edite nome e confira cabeçalho/saudação após recarregar. E-mail não pode ser editado; Meus treinos não contém Editar nome.
2. Envie JPEG/PNG/WebP de teste, recarregue e confira a foto. Substitua e remova; iniciais retornam. Outro usuário/aba anônima não deve acessar a URL da foto. Tente texto renomeado para `.jpg`, GIF e arquivo acima de 3 MB: erro sem substituir a foto válida. Não use fotos/dados pessoais para validar.
3. Segurança: em conta de teste, senha atual errada e confirmação diferente devem falhar; troca válida mantém esta sessão. Outra janela autenticada dessa mesma conta deve pedir login no próximo acesso. Não altere a senha da conta principal para testar.
4. Em login, Esqueci minha senha. Peça para a conta de teste. Localize o e-mail com `docker compose logs --since=5m backend`, copie o link privadamente e redefina. E-mail inexistente deve ter a mesma resposta. Reutilizar o link falha; validade e concorrência são cobertas nos testes. Nada foi enviado a um servidor de e-mail real.
5. Confira Tab/Shift+Tab, Escape no menu, labels, foco visível dos controles, títulos sem contorno grande e largura de celular. Fotografias/senhas e envio completo no navegador ainda precisam desse roteiro; os testes automatizados usam dados isolados.

Para verificar sem usar o banco normal:

```powershell
docker compose exec -T backend python manage.py test --verbosity 1
docker compose exec -T frontend node --experimental-strip-types tests/account.mjs
docker compose exec -T frontend npm run build
```

Os resultados reais, incluindo limites da revisão visual, estão em [validation.md](validation.md). Localhost continua sem acesso dos amigos pela internet; não houve deploy.
