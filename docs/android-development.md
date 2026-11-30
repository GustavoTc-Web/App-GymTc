# Iron Book no Android pelo Wi-Fi

O APK debug abre o React servido pelo Vite no notebook. O Android acessa uma única origem, por exemplo `http://192.168.15.162:5173`. As chamadas relativas a `/api/` passam pelo proxy do Vite para o Django. Sessão e CSRF usam os cookies e a origem desse endereço. O IP é configurado na compilação e fica nos recursos da variante debug.

Use uma rede Wi-Fi privada e uma conta de teste. Nesse modo, o tráfego é HTTP e o Django roda com configuração de desenvolvimento. O Compose publica apenas a porta do Vite no IP Wi-Fi. A porta do Django continua vinculada ao loopback do notebook e o PostgreSQL fica na rede interna do Docker. A configuração debug do Android permite HTTP. A configuração normal do Capacitor mantém a origem padrão, sem o endereço Wi-Fi.

## Ligar os serviços

Na raiz, com o Docker Desktop ativo e o `.env` do projeto configurado, use `ipconfig` para localizar o IPv4 do adaptador Wi-Fi. Use o mesmo valor para ligar os serviços e compilar o APK.

```powershell
$env:IRON_BOOK_WIFI_IP = '192.168.15.162'  # Use o IPv4 atual do notebook
docker compose -f compose.yaml -f compose.android-dev.yaml up -d db
docker compose -f compose.yaml -f compose.android-dev.yaml run --rm backend python manage.py migrate
docker compose -f compose.yaml -f compose.android-dev.yaml up -d
```

Mantenha `db`, `backend` e `frontend` rodando enquanto usa o APK. Antes de instalar, abra `http://192.168.15.162:5173/api/health/` no navegador do celular conectado à mesma rede. Se o telefone não alcançar a origem, confira o IP, isolamento de clientes do roteador e se o firewall permite TCP 5173 para a rede privada. O app precisa da origem acessível para abrir a interface e salvar séries. Se o IP mudar, ajuste a variável, reaplique o Compose e recompile o APK.

Para voltar ao modo local, reaplique a configuração base com `docker compose -f compose.yaml up -d`.

## Compilar no Windows

Use Node 22, JDK 21, Android SDK Platform 36 e Build Tools 35.0.0. Instale a plataforma e as ferramentas pelo SDK Manager e aceite os termos do SDK. Defina `JAVA_HOME` e `ANDROID_HOME` para as pastas instaladas. O projeto inclui o Gradle Wrapper 8.14.3. O APK requer Android 7.0 (API 24) ou superior com WebView atualizado. [Requisitos do Capacitor](https://capacitorjs.com/docs/getting-started/environment-setup).

```powershell
$env:JAVA_HOME = 'C:\caminho\do\jdk-21'
$env:ANDROID_HOME = 'C:\caminho\do\Android\Sdk'
$env:IRON_BOOK_WIFI_IP = '192.168.15.162'
Set-Location frontend
npm.cmd ci
npm.cmd run android:debug
```

O Gradle grava o APK em `frontend/android/app/build/outputs/apk/debug/app-debug.apk`. Use um cabo USB em modo de transferência de arquivos para copiar o APK para Downloads no Android. Abra o arquivo no gerenciador de arquivos e confirme a instalação de **Iron Book**. O Android pode pedir permissão para instalar apps por esse gerenciador. Com depuração USB já autorizada, também é possível instalar pelo comando `adb install -r frontend/android/app/build/outputs/apk/debug/app-debug.apk` a partir da raiz do projeto.

### Quando o Gradle não consegue mover o cache no Windows

Use o Docker Desktop com contêineres Linux para compilar em um sistema de arquivos separado. O contêiner usa as licenças já aceitas do SDK local. No PowerShell, dentro de `frontend`, com `IRON_BOOK_WIFI_IP` e `ANDROID_HOME` configurados:

```powershell
npm.cmd run android:prepare
$source = (Get-Location).Path
$licenses = (Resolve-Path (Join-Path $env:ANDROID_HOME 'licenses')).Path
$artifacts = New-Item -ItemType Directory -Force ../.local/android-artifacts
docker run --rm `
  --mount "type=bind,source=$source,target=/src,readonly" `
  --mount "type=bind,source=$licenses,target=/licenses,readonly" `
  --mount "type=bind,source=$($artifacts.FullName),target=/out" `
  eclipse-temurin:21-jdk-jammy@sha256:b2711c65970c1227197c29c46e669bfdbb137524e9da0e664703a140ec25a040 `
  bash /src/scripts/android-build-linux.sh
```

Copie `.local/android-artifacts/Iron-Book-debug.apk` para o aparelho. A chave de assinatura debug fica na mesma pasta para permitir reinstalar builds posteriores. [Problema de cache relatado no Gradle](https://github.com/gradle/gradle/issues/31438).

## Roteiro de teste

1. Abra o Iron Book e entre com a conta de teste.
2. Em **Criar treino**, monte **Push** com Peck Deck e Supino com halteres. Reordene, abra **Ajustar meta** no Supino, altere para **2 × 9–11**, recolha e salve.
3. Inicie Push. Registre **18,5 kg por halter × 8** no Supino, marque a série como feita e espere **Progresso salvo**. Reabra o app e retome para conferir a série.
4. Finalize. Em **Progresso → Sessões**, abra Push e confira a série feita. Abra a ficha e confirme a meta **2 × 9–11**. Inicie outra sessão e confira **Última vez** e os campos de hoje vazios.
