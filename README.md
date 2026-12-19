# Farzat Community Apps for Umbrel

Community App Store independente para instalar aplicativos no umbrelOS, sem build de imagens e sem postar credenciais no GitHub.

- **SplitPro** — despesas compartilhadas e divisão de contas. Guia abaixo.
- **[Pocket ID](farzat-pocket-id/README.md)** — provedor OIDC self-hosted com passkeys, sem SMTP, integrável ao SplitPro. Inclui instruções para HTTPS privado via Tailscale Serve.

# SplitPro for Umbrel

**Estado:** primeira versão de empacotamento, validada estaticamente e com teste local da tela de configuração. Ainda não validada com uma instalação real no umbrelOS. Teste antes de migrar seu histórico de despesas.

## Instalar

Requer **umbrelOS 2.0 ou superior**, pois usa a interface de variáveis de ambiente e a opção de armazenamento por app.

1. Abra a App Store do Umbrel. No menu de opções, selecione **Community App Stores**.
2. Adicione este endereço:

   ```
   https://github.com/andrefarzat/umbrel-splitpro
   ```

3. Abra **Farzat Community Apps**, encontre **SplitPro** e clique em **Install**.
4. Clique no ícone do SplitPro no dashboard. A primeira abertura mostra as instruções de autenticação.
5. Volte ao dashboard: clique com o botão direito sobre SplitPro, selecione **Settings → Advanced → Environment variables**.
6. Escolha um dos provedores abaixo. Adicione as variáveis à service **server**, usando **Custom variables** para credenciais e campos não sugeridos.
7. Clique em **Apply and restart**. Abra o app novamente e faça seu primeiro login.

A porta local escolhida é **35873**. Por padrão, a origem é `http://<hostname-do-umbrel>.local:35873` (por exemplo, `http://umbrel.local:35873`).

## Configuração de autenticação

SplitPro utiliza NextAuth. Não existe usuário ou senha padrão. Configure pelo menos um provedor; não é necessário instalar todos.

### URL canônica (todos os provedores)

Em **NEXTAUTH_URL**, informe a origem exata usada no navegador de todos os usuários, incluindo o protocolo e a porta (quando não for a padrão). Não inclua um caminho nem uma barra final.

Para acesso remoto e uso como PWA no iPhone, prefira HTTPS com certificado confiável e acesso privado pelo Tailscale. Por exemplo, use o domínio HTTPS efetivamente configurado para o SplitPro na sua tailnet. Nenhum túnel, DNS, certificado ou OAuth externo é criado por este pacote.

Se alterar a origem, atualize também a URI de callback no provedor OAuth/OIDC. Não use `localhost:3000` como URL do navegador: 3000 é a porta interna do serviço.

### Opção A: e-mail (link e código de confirmação)

Defina:

| Variável | Exemplo (substitua pelos seus dados) |
|---|---|
| `FROM_EMAIL` | `SplitPro <noreply@example.com>` |
| `EMAIL_SERVER_HOST` | `smtp.example.com` |
| `EMAIL_SERVER_PORT` | `587` |
| `EMAIL_SERVER_USER` | Seu usuário SMTP |
| `EMAIL_SERVER_PASSWORD` | Sua senha SMTP (custom variable) |

Mantenha `EMAIL_TLS_REJECT_UNAUTHORIZED=1`. A senha deve ser configurada diretamente no Umbrel, nunca neste repositório. Use um provedor SMTP compatível e habilite convites com `ENABLE_SENDING_INVITES=true` somente se necessário. Após as duas contas entrarem pela primeira vez, considere `DISABLE_EMAIL_SIGNUP=true` para bloquear novos cadastros por e-mail.

### Opção B: Google OAuth

Crie um OAuth Client ID do tipo Web application em [Google Cloud Console](https://console.cloud.google.com/), configure a tela de consentimento e restrinja os usuários autorizados sempre que possível. Use uma origem HTTPS que o Google aceite (por exemplo, um domínio próprio devidamente configurado).

- `GOOGLE_CLIENT_ID`
- `GOOGLE_CLIENT_SECRET` (custom variable)

Cadastre como *Authorized redirect URI*:

```
<NEXTAUTH_URL>/api/auth/callback/google
```

Substitua `<NEXTAUTH_URL>` pelo URL exato configurado. O Google pode rejeitar domínios privados ou de desenvolvimento; se isso acontecer, use e-mail ou um provedor OIDC privado. Não é necessário abrir a porta do Umbrel na internet.

### Opção C: OIDC genérico, Authentik ou Keycloak

Para OIDC genérico:

- `OIDC_NAME`: identificador em minúsculas, por exemplo `oidc`.
- `OIDC_CLIENT_ID`
- `OIDC_CLIENT_SECRET` (custom variable)
- `OIDC_WELL_KNOWN_URL`: URL completa do documento de descoberta OpenID.

Cadastre a URI `<NEXTAUTH_URL>/api/auth/callback/<OIDC_NAME>` no provedor e configure a aplicação para fornecer os escopos openid, email e profile, com e-mails verificados. O servidor do Umbrel precisa conseguir acessar o provedor e validar o TLS.

Para Authentik, alternativamente use `AUTHENTIK_ID`, `AUTHENTIK_SECRET`, `AUTHENTIK_ISSUER`. Para Keycloak, use `KEYCLOAK_ID`, `KEYCLOAK_SECRET`, `KEYCLOAK_ISSUER`. Cadastre o callback com `authentik` ou `keycloak` no último segmento, respectivamente. Todos podem ser variáveis customizadas do serviço server.

Deixe `OIDC_ALLOW_DANGEROUS_EMAIL_LINKING=false`.

## Segurança e acesso em família

- O pacote mantém o gateway de autenticação do Umbrel habilitado por padrão, além da autenticação do SplitPro.
- Para duas pessoas, use o compartilhamento de apps do umbrelOS e contas distintas do SplitPro. Não compartilhe a senha do proprietário do Umbrel.
- Se precisar desativar **Require Umbrel login** para clientes externos, faça isso apenas depois de configurar e testar o login próprio do SplitPro, restringir cadastros no provedor escolhido e limitar o acesso à rede privada.
- Use Tailscale para acesso externo, sem publicar a porta 35873 diretamente na internet. A URL canônica precisa funcionar nos dispositivos dos dois usuários.
- As credenciais PostgreSQL e NextAuth são distintas, derivadas da seed do Umbrel localmente. Não existe senha universal embutida. Nenhuma porta PostgreSQL é publicada.
- As configurações OAuth, SMTP e push não são enviadas ao GitHub por este pacote. Nunca as adicione ao repositório ou a screenshots públicos.

## Arquitetura

```text
Browser / PWA
    │
    ▼
Umbrel gateway :35873
    │
    ▼
SplitPro :3000 ──► PostgreSQL 17 + pg_cron :5432
    │                         │
    ▼                         ▼
data/uploads/            data/postgres/
```

- Imagem oficial SplitPro: `ghcr.io/oss-apps/splitpro:v2.1.6`, fixada pelo digest multi-arch.
- Imagem PostgreSQL do projeto SplitPro: `ossapps/postgres:17.7-trixie` (versão explícita recomendada pelo Compose upstream v2.1.6; digest do índice ainda não confirmado). Docker Hub lista amd64 e arm64.
- O banco e os comprovantes ficam em diretórios persistentes do armazenamento do app. O pg_cron usa UTC, seguindo o Compose da versão upstream.
- O app inicia uma página local de orientação se não houver configuração de provedor suficiente. Com um provedor configurado, executa o startup original do SplitPro, sem alterar sua aplicação ou autenticação.
- Não usa Docker socket, volumes de diretórios pessoais, modo privilegiado, builds locais ou credenciais públicas.
- Push notifications são opcionais e exigem HTTPS e chaves VAPID próprias (`WEB_PUSH_PUBLIC_KEY`, `WEB_PUSH_PRIVATE_KEY`, `WEB_PUSH_EMAIL`, como variáveis customizadas).
- O banco usa o próprio app como fonte da verdade. A importação do Splitwise na versão upstream é parcial; não importe esperando migrar automaticamente todas as despesas antigas.

## Backup e atualização

Ative os backups do Umbrel e inclua SplitPro. Antes de atualizar, faça um backup adicional e confirme que o banco, os comprovantes e a configuração de autenticação estão protegidos. Os dados em `data/postgres` e `data/uploads` são persistentes em reinícios e atualizações; a remoção do app pode excluir seus dados. Não faça downgrade de PostgreSQL nem altere a senha derivada sem migração apropriada.

Para manter a segurança, acompanhe as versões upstream e atualize os tags/digests somente após conferir as notas de release, as migrações e testar o pacote.

## Testes e status

A validação local não substitui um teste de instalação real em umbrelOS nem confirma o funcionamento de serviços externos.

Para repetir os testes estáticos e o teste da página de setup (Python 3, PyYAML, Node.js):

```bash
python3 tests/test_package.py
```

No Umbrel, verifique: instalação, página inicial, alteração de variáveis e reinício, login para duas contas, criação de um grupo e de despesas, upload de comprovante, configuração de recorrências, novo reinício e retenção dos dados. Teste também o acesso pela URL HTTPS definitiva.

O SplitPro e as imagens pertencem ao projeto original, que licencia o software sob MIT. Este é um pacote comunitário não oficial, não revisado pela equipe Umbrel.

## Referências

- [SplitPro v2.1.6](https://github.com/oss-apps/split-pro/tree/v2.1.6)
- [Docker Compose upstream](https://github.com/oss-apps/split-pro/blob/v2.1.6/docker/prod/compose.yml)
- [Autenticação](https://github.com/oss-apps/split-pro/blob/v2.1.6/docs/AUTHENTICATION.md)
- [Configuração](https://github.com/oss-apps/split-pro/blob/v2.1.6/docs/CONFIGURATION.md)
- [Docker Hub: PostgreSQL](https://hub.docker.com/r/ossapps/postgres/tags)
- [Template oficial Community App Store](https://github.com/getumbrel/umbrel-community-app-store)
- [Configurações do app no umbrelOS](https://umbrel.com/support/apps/app-settings)
