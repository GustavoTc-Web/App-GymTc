# Acesso e sessão do Iron Book

## Revisão visual

Capturas do build servido por HTTPS em ambiente isolado, com uma conta fictícia no Edge. A largura de 393 px foi simulada com toque e movimento reduzido.

| Fluxo | Celular | Desktop |
| --- | --- | --- |
| Entrar | [393 px](images/acesso/login-393.png) | [1440 px](images/acesso/login-1440.png) |
| Criar conta | [393 px](images/acesso/cadastro-393.png) | [1440 px](images/acesso/cadastro-1440.png) |
| Recuperar senha | [393 px](images/acesso/recuperacao-393.png) | [1440 px](images/acesso/recuperacao-1440.png) |
| Excluir ficha | [393 px](images/acesso/confirmacao-393.png) | [1440 px](images/acesso/confirmacao-1440.png) |
| Finalizar treino | [393 px](images/acesso/finalizar-393.png) | — |
| Sobre o Iron Book | [393 px](images/acesso/sobre-393.png) | [1440 px](images/acesso/sobre-1440.png) |
| Conectando | [393 px](images/acesso/carregamento-393.png) | [1440 px](images/acesso/carregamento-1440.png) |

A imagem de halteres em `frontend/src/assets/halter.jpg` foi gerada especificamente para este projeto com OpenAI ImageGen e codificada em JPEG. Não depende de um servidor externo. A marca original, os desenhos dos ícones e a fonte DM Sans do projeto foram mantidos. Sobre usa a versão do pacote web em `frontend/package.json`, independente da versão Android.

## Duração e segurança

O login aceita `remember_me` booleano. O navegador começa com a opção desmarcada e o Capacitor Android com ela marcada. Sem a opção, inclusive em clientes antigos, continuam valendo as oito horas. Desmarcar não transforma o cookie em um cookie descartado ao fechar a janela.

Na opção de 30 dias, a primeira resposta autenticada bem-sucedida da API depois de uma hora renova o prazo. O limite evita uma escrita no banco a cada verificação da aba. O prazo conta a partir da última renovação. Não há tarefa em segundo plano. A aba visível já consulta a sessão a cada minuto e verifica de novo ao retornar.

O Django guarda a sessão no banco e o identificador permanece no cookie HttpOnly, SameSite Lax e Secure no beta. O WebView sincroniza o armazenamento de cookies em `onStop`. A troca de senha mantém a sessão atual e invalida as outras. A redefinição invalida as anteriores. Sair encerra a sessão no servidor. Falhas de rede, 5xx e erros CSRF não são tratados como expiração. Apenas o código de sessão ausente do Django leva ao login na verificação.

## Abertura e confirmações

- O navegador só consegue mostrar a marca depois de receber HTML. Enquanto o serviço gratuito dorme, o Render pode apresentar sua própria página. Não há tarefa para impedir a suspensão.
- O APK apresenta uma camada local sobre o WebView enquanto o documento remoto carrega. Uma falha inicial permite tentar novamente. Após abrir o app, o React repete a consulta da sessão sem recarregar o treino. O app requer internet.
- Os diálogos usam `showModal()`, com foco inicial na opção segura, Escape antes do envio e proteção contra envio repetido. O retorno de foco usa o acionador quando ele ainda existe. Erros de regra que exigem outra ação, como uma ficha com treino em andamento, continuam na tela de origem.
- A saída da página com edições pendentes continua usando `beforeunload`. O navegador decide quando exibir esse aviso, controla o texto e pode omiti-lo ao encerrar o processo móvel.

## Conferência local

1. Use um banco de teste. Cadastre uma conta, solicite a recuperação em uma caixa de teste e entre com a senha nova.
2. Em Fichas, crie uma ficha vazia. No menu da ficha, abra Excluir ficha. Use Tab e Escape e confirme o retorno do foco. Repita, induza uma falha na primeira exclusão e tente novamente. A função `testConfirmation(page)` de `frontend/tests/browser/confirmation.mjs` automatiza essa verificação com uma página Playwright autenticada no localhost, aberta em Fichas.
3. Enquanto edita outra ficha, simule perda da rede e volte à janela. Reconecte e tente novamente. O nome digitado deve continuar no formulário.
4. No APK, entre com a opção de 30 dias, retire o cartão de Recentes, reabra e reinicie o dispositivo. Confira a conta e depois saia. Reabrir deve levar ao login. Repita a abertura sem rede e use Tentar novamente ao reconectar.

## Resultados da revisão

- Django com PostgreSQL descartável de testes passou nos 265 testes. As verificações de sistema e de migrações passaram. A janela de renovação usou relógio simulado. Não houve espera real de 30 dias.
- Os seis scripts Node passaram, assim como o build TypeScript e Vite. O teste de confirmação rodou no Edge com 393 e 1440 px. Um clique duplo gerou uma única exclusão, que recebeu 503 simulado. O erro ficou no diálogo e a nova tentativa funcionou. Foco inicial, Tab, Escape, retorno ao menu, preservação do rascunho e logout foram verificados. Na largura menor também foram testados cadastro, recuperação com SMTP capturado, nova senha, revalidação sem internet, finalização e cancelamento de treino.
- O emulador Android 15 usou uma variante isolada, HTTPS local e banco de QA. O login persistiu após encerramento do processo, remoção da tarefa ativa via ADB e reinício do Android. Com o túnel interrompido, a tela nativa permitiu tentar novamente. Após reconectar, a conta voltou autenticada. O logout persistiu após reabrir. O gesto de deslizar em Recentes não foi conclusivo. Conferir esse gesto, teclado do aparelho, troca de rede e 4G/5G no celular.
- O Gradle compilou o módulo com `:app:assembleDebug`. A tarefa agregada offline também tenta empacotar bibliotecas e encontrou o lint do Capacitor fora do cache. O APK online teve origem, identificador e certificado de assinatura verificados. O ambiente publicado e o envio real pelo Brevo ficaram fora deste teste.

## Depois da aprovação

Integre o PR e atualize a branch usada pelo Render. Faça o deploy manual do commit integrado. Não há migração ou variável nova. A configuração de e-mail atual continua valendo. Verifique a página HTTPS e instale o APK beta sobre a versão anterior, sem desinstalar nem limpar os dados. O pacote online mantém `app.ironbook.mobile.beta` e usa a chave de depuração da versão anterior. O modo Wi-Fi permanece separado. A sessão de oito horas já aberta não muda sozinha. Entre novamente com a opção marcada para ativar os 30 dias.
