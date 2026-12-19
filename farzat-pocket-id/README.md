# Pocket ID for Umbrel

Provedor de identidade OIDC com passkeys, sem SMTP. Este pacote comunitário usa a imagem oficial Pocket ID **v3.2.0-debian**, fixada pelo digest multi-arquitetura, e SQLite. Requer umbrelOS 2.0+; planejado para uso com umbrelOS 2.1 e Tailscale.

> **Importante:** escolha a URL HTTPS definitiva **antes de criar o administrador ou registrar uma passkey**. Se você trocar o hostname mais tarde, as passkeys registradas podem deixar de funcionar.

## 1. Instalar

Na App Store do Umbrel, abra **Farzat Community Apps** (o mesmo repositório do SplitPro), atualize a listagem, escolha **Pocket ID** e clique em **Install**.

A porta interna do container é 1411. A porta do app no Umbrel é **35874**.

Não crie o primeiro usuário ainda. Por padrão, a origem é o HTTPS local do Umbrel, mas mudaremos para o endereço definitivo da sua tailnet.

## 2. Criar uma URL HTTPS privada com Tailscale Serve

Ative MagicDNS e HTTPS Certificates em https://login.tailscale.com/admin/dns.

No SSH do Umbrel, identifique o nome do container Tailscale:

```sh
sudo docker ps --format '{{.Names}}' | grep tailscale
```

Confira as rotas existentes antes de criar uma nova; não sobrescreva outra aplicação que já use estas portas.

```sh
sudo docker exec tailscale_web_1 tailscale serve status
```

Se o nome do container for diferente, substitua `tailscale_web_1` nos comandos. Se a porta 8444 estiver livre:

```sh
sudo docker exec tailscale_web_1 tailscale serve \
  --bg --https=8444 http://127.0.0.1:35874
```

O comando mostra a URL da sua tailnet, por exemplo `https://umbrel.tail12345.ts.net:8444`. Use a URL real informada pelo Tailscale, não o exemplo.

Se ainda não configurou HTTPS para SplitPro e a porta 8443 estiver livre:

```sh
sudo docker exec tailscale_web_1 tailscale serve \
  --bg --https=8443 http://127.0.0.1:35873
```

Tailscale **Serve**, não Funnel: os serviços continuam privativos à tailnet e às suas regras de acesso. Não encaminhe as portas no roteador. Os nomes associados aos certificados HTTPS aparecem em registros públicos de transparência, mas isso não dá acesso aos serviços.

## 3. Definir a URL e criar o administrador

1. No dashboard do Umbrel, clique com o botão direito em Pocket ID → Settings → Advanced → Environment variables.
2. Defina `APP_URL` com a origem HTTPS exata fornecida pelo Tailscale Serve, incluindo a porta 8444.
3. Aplique as mudanças e reinicie o app.
4. Acesse **essa URL** a partir de um navegador conectado à tailnet. Se o gateway de Umbrel pedir login, autentique-se como proprietário.
5. Crie sua conta de administrador e registre uma passkey. Registre uma segunda passkey em outro dispositivo ou gerenciador confiável como recuperação.
6. Crie os demais usuários/grupos permitidos. SMTP não é necessário para a criação do administrador ou uso de passkeys.

A primeira pessoa que concluir o setup torna-se administradora. Não desabilite o gateway de login do Umbrel antes de concluir a criação do administrador.

## 4. Integrar SplitPro com Pocket ID

No Pocket ID, abra a administração e adicione um cliente OIDC **confidencial** chamado SplitPro. Selecione os usuários/grupos permitidos.

Defina a Callback URL completa. Se as URLs forem as do exemplo anterior:

```text
https://umbrel.tail12345.ts.net:8443/api/auth/callback/pocketid
```

Copie o Client ID e o Client Secret para um gerenciador de senhas. Em SplitPro → Settings → Advanced → Environment variables, configure o serviço **server**:

| Variável | Valor de exemplo |
|---|---|
| NEXTAUTH_URL | https://umbrel.tail12345.ts.net:8443 |
| OIDC_NAME | pocketid |
| OIDC_CLIENT_ID | Client ID gerado no Pocket ID |
| OIDC_CLIENT_SECRET | Client secret (custom variable no serviço server) |
| OIDC_WELL_KNOWN_URL | https://umbrel.tail12345.ts.net:8444/.well-known/openid-configuration |
| OIDC_ALLOW_DANGEROUS_EMAIL_LINKING | false |

Substitua o domínio de exemplo pelas suas URLs reais. Não copie credenciais para o repositório, logs públicos ou chat.

Clique em Apply and restart. Abra a URL HTTPS do SplitPro e selecione Pocket ID. Cada pessoa deve usar uma conta própria. Se o gateway Umbrel continuar habilitado para os dois apps, a outra pessoa também precisará ter acesso compartilhado a esses apps no Umbrel.

O pacote mantém o gateway ativo e libera somente os caminhos de descoberta, chaves públicas, token e userinfo necessários para o protocolo OIDC. Se quiser usar Pocket ID como única tela de login de um app, avalie desabilitar Require Umbrel login nas configurações daquele app **após** conferir sua autenticação própria e restringir o acesso à tailnet. Não desative a autenticação do Pocket ID.

## 5. Diagnóstico OIDC

O servidor do SplitPro, não apenas o seu navegador, precisa acessar a descoberta do Pocket ID. No SSH do Umbrel, substitua a URL abaixo pela real:

```sh
sudo docker exec farzat-splitpro_server_1 node -e \
'fetch(process.argv[1]).then(async r => { console.log(r.status,r.headers.get("content-type")); if (!r.ok) process.exitCode=1; else console.log((await r.json()).issuer) }).catch(e => { console.error(e.message); process.exitCode=1 })' \
'https://umbrel.tail12345.ts.net:8444/.well-known/openid-configuration'
```

O resultado esperado é HTTP 200, JSON e o issuer HTTPS configurado. Uma página HTML, redirect ou erro DNS indica que o fluxo servidor-a-servidor ainda precisa ser resolvido. Não ignore a validação TLS. Pocket ID também suporta INTERNAL_APP_URL para separar endpoints internos e públicos; use somente se necessário, considerando a segurança da rede interna e mantendo APP_URL/issuer externos coerentes.

## Persistência e backup

- `data/database`: banco SQLite, usuários, clientes, passkeys, configurações e arquivos. Deve ser incluído no backup.
- `data/cache`: cache regenerável, excluído do backup.
- A chave ENCRYPTION_KEY é derivada pelo umbrelOS da seed local específica do app; não existe chave compartilhada nem pública. Mantenha uma cópia segura da chave efetiva separada dos dados e nunca a altere durante uma atualização. Ao migrar para outro Umbrel, preserve a chave original e o hostname final, seguindo a documentação upstream.
- Não desinstale/reinstale para solucionar erros antes de salvar os dados e a chave. Isso pode apagar o provedor de identidade utilizado pelos outros apps.

Validação desta versão: estrutura, manifesto, Compose e digest multi-arch verificados. Ainda não testada em instalação real no umbrelOS, nem validada com um fluxo de login OIDC completo. O encapsulamento não modifica o software Pocket ID.

## Referências oficiais

- https://pocket-id.org/docs/setup/installation
- https://pocket-id.org/docs/setup/first-admin
- https://pocket-id.org/docs/setup/connect-an-app
- https://pocket-id.org/docs/reference/oidc
- https://pocket-id.org/docs/setup/backups
- https://tailscale.com/docs/reference/tailscale-cli/serve

Pocket ID é distribuído sob a licença BSD-2-Clause. Este é um pacote comunitário independente, não um pacote oficial do Umbrel.
