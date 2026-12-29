# Etapa 6 — Publicação e homologação em produção do MODIAL FROTAS V2

Data: 29/12/2026. Branch de trabalho: `feature/central-logistica-v2`.

## Situação

**V2 publicada com sucesso e estabilidade técnica observada na janela de verificação.**
Homologação por API: 36/36 verificações aprovadas nos quatro perfis existentes,
sem dados operacionais artificiais. Permanecem as pendências contratuais e de
carga autorizadas pelo solicitante, além da conferência interativa do login com
senha, que não foi exercitada nesta sessão. Não se atesta monitoramento prolongado.

## Repositório e versão

Main remota verificada por fetch e API GitHub em `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`.
É ancestral direta da feature, sem alterações concorrentes nem conflitos de integração.
Preservados os commits `eec9977`, `b8e3ad4`, `4bf6542`, `c7f8e93` e `3e82769`.
Os documentos e evidências da Etapa 5 estavam sem commit e integram esta publicação.
Nenhum rebase, amend, force push ou descarte do checkout original foi realizado.
A API informa `main` sem proteção e lista vazia de rulesets; será usado PR para
registrar a integração.

- Preparação e evidências: `df85f52`; normalização textual de logs: `c873e2b`.
- [Pull Request #3](https://github.com/faturamentomodial/MVP-FROTA-MODIAL/pull/3),
  integrado por merge convencional, preservando os commits anteriores.
- Commit publicado: `d67ce4def5bfb4c91d34c70570241cee35ebbd52`.
- Imagem publicada: `modial-frota:d67ce4def5bfb4c91d34c70570241cee35ebbd52`.
- [Pipeline 52545457429](https://github.com/faturamentomodial/MVP-FROTA-MODIAL/actions/runs/52545457429):
  **success**, job de deploy em 2min49s, acionado uma vez por `push` após o merge.
- O relatório final e as evidências pós-deploy são registrados na feature em commit
  documental posterior, sem novo merge na main nem segundo deploy. O SHA acima
  identifica a versão executada, independentemente do commit posterior do relatório.

## Isolamento das pendências

- Compose Oracle usa `TRACKING_SYNC_ENABLED=false` por padrão; servidor fixado em
  `false`. O worker não consulta fornecedores nesse estado.
- Consultas sob demanda da tela de Rastreamento continuam disponíveis, com intervalo
  compartilhado de 60 segundos, superior ao intervalo anterior de 30 segundos.
- Recuperação automática de histórico condicionada ao coletor habilitado; não é
  acrescentada às consultas existentes enquanto a homologação contratual está pendente.
- Histórico solicitado pelo usuário permanece disponível. O pipeline não executa
  descoberta nem vinculação automática de rastreadores, preservando os vínculos existentes.
- Quatro parâmetros de campo/unidade Sankhya fixados vazios no servidor. A consulta
  fiscal homologada permanece; peso e cubagem não são inferidos de quantidade de volumes.
- Gestores mantêm preenchimento manual explícito. Ausência de carga/capacidade gera
  indicadores indisponíveis e alertas; a interface usa “Sequência calculada”, sem
  certificar capacidade ou restrições viárias com dados insuficientes.
- Posições exibem `recorded_at` original; dados antigos recebem estado sem comunicação,
  inclusive na Central, sem substituir o instante GPS pelo horário da consulta.

## Backup, migrations e recuperação

Backup real PostgreSQL custom: `backups/etapa6-20261229T144202Z/production.dump`,
no servidor, 12.276.663 bytes. SHA-256:
`be73015d41837d087426c515a0e182924332cf0bbe8d87c413902eeec5316084`.
Índice do arquivo verificado por `pg_restore --list`; cópia local conferida pelo hash
e restaurada integralmente em PostgreSQL isolado, sem publicar dados em evidências.
Os dados locais ficam em `storage/backups/etapa6/`, ignorado pelo Git; cluster encerrado.

Configuração `.env`, `.release.env`, Compose e Caddyfile preservados com permissões
restritas no mesmo diretório de backup. Imagem anterior:
`modial-frota:07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`, ID
`sha256:23263b3f53d12fee5ed8c1ad12b503d4a99225bb271f495801e970cd2d55cc5a`.
Arquivo de imagem anterior `previous-image.tar`, 82.352.640 bytes, preservado no servidor.

A cópia real passou de `20261112_0023` a `20261229_0026`; migrations aditivas 0024,
0025 e 0026 mantiveram as contagens das 24 tabelas anteriores. Foram criadas
`tracking_sync_state`, `cost_budgets` e `trip_expenses`, além de colunas nullable de veículos.
A aplicação anterior consultou veículos e viagens no schema migrado com sucesso.

O CMD padrão da imagem anterior executa Alembic e não conhece as novas revisões.
O rollback preserva o schema e usa override de comando para iniciar `uvicorn`
diretamente. O override e o comando estão preservados no servidor e documentados em
[isolamento e rollback](evidencias-etapa-6/isolamento-rollback.json). Usar somente
em falha crítica, com a imagem anterior e sua configuração, sem downgrade nem
restauração indiscriminada do banco. Não remover tabelas de custos ou movimentos
registrados após o backup. O retorno da imagem não disponibiliza a interface nova
de custos, embora mantenha seus dados para a correção e retomada da V2.

## Validações anteriores e adicionais

Reutilizados os resultados homologados da Etapa 4 (backend 322/322, frontend 19/19,
build, migrations e restauração isolada) e os seis casos focados da Etapa 5.
Não houve alteração de frontend, dependências ou migrations nesta etapa.

Regressão adicional de rastreamento: 28 casos únicos, 26 aprovados inicialmente e
dois casos de histórico ajustados para habilitar explicitamente o coletor que
pretendem exercitar; ambos aprovados na reexecução. Inclui novo caso que comprova
ausência de consultas em background, continuidade da consulta sob demanda,
respeito ao intervalo e ausência de histórico automático com coletor desativado.
Evidências: [rodada inicial](evidencias-etapa-6/tracking.xml) e
[recuperação com coletor habilitado](evidencias-etapa-6/tracking-recuperacao.xml).
As falhas iniciais eram expectativas dos testes para o modo agora desativado,
não falhas ocultadas nem testes removidos.

A primeira tentativa local de validar migrations manteve uma transação de leitura
aberta no runner, bloqueando o ALTER TABLE da mesma cópia. A consulta foi cancelada
somente no cluster local e o runner passou a usar autocommit nas leituras. A
validação final passou; nenhum bloqueio, cancelamento ou schema de produção foi
afetado. Evidência final: [restauração](evidencias-etapa-6/restauracao.json).

## Deploy e homologação

Pipeline existente: `.github/workflows/deploy-oracle.yml`, acionado pelo merge/push
na main. Não houve workflow manual adicional nem outro mecanismo de publicação.
Build, transferência, inicialização, health check HTTPS e limpeza de credenciais
do runner concluídos com sucesso. [Evidência do pipeline](evidencias-etapa-6/pipeline.json).

Produção atualizada de `20261112_0023` para `20261229_0026`; as três transições
constam no log de inicialização. App e PostgreSQL com estado `running/healthy`;
Caddy `running` (sem healthcheck Docker próprio), com proxy HTTPS validado.
Saúde pública `200 {"status":"ok"}`; frontend público HTTP 200 com raiz SPA.
Nas 60 linhas de log inspecionadas: inicialização concluída e zero linhas
ERROR/CRITICAL/Traceback. Não houve falha crítica nem necessidade de rollback.

Janela final: **29/12/2026 às 14:54:06 UTC / 11:54:06 em São Paulo**.
Endereço de acesso: **https://modialfrotas.com.br/**.

### Homologação não destrutiva

[Runner](evidencias-etapa-6/homologar_producao.py) e
[resultado agregado](evidencias-etapa-6/homologacao-producao.json).
Foram usados usuários ativos existentes, um por perfil, sem registrar nomes,
e-mails, IDs, tokens, senhas ou payloads brutos nas evidências. Tokens de cinco
minutos foram assinados dentro do container e mantidos somente em memória; a
API voltou a conferir usuário ativo e perfil no banco. Nenhum usuário foi criado
nem teve senha/perfil alterado.

| Módulo/verificação | Resultado em produção |
| --- | --- |
| Autenticação e perfis | `/auth/me` 200 e perfil correto para MASTER, ADMIN, MOTORISTA e COMPRAS |
| Acesso sem autenticação | Custos 401; formulário de login sem campos 422 |
| Dashboard | Consulta do dia 200 |
| Central de Operações | MASTER/ADMIN 200; MOTORISTA/COMPRAS 403 |
| Roteirizador Inteligente | Planejamentos e configuração de provedores 200; MOTORISTA 403 |
| Controle de Custos | MASTER/ADMIN 200; MOTORISTA/COMPRAS 403 |
| Rastreamento | 200; integração pronta; três veículos com timestamp GPS original; MOTORISTA 403 |
| Rotas estabelecidas | Consulta limitada a um registro 200 |
| Viagens | Consulta paginada 200; consulta da própria viagem do motorista 200 |
| Entregas | Consulta de entregas de viagem existente 200 |
| Coletas | Consulta do cadastro existente 200 |
| Tarefas | Consulta limitada 200 para Master e Compras; próprias tarefas do motorista 200 |
| Checklists | Itens e checklist existente 200; administração de itens por Compras 403 |
| Ocorrências | Consulta paginada 200 |
| Manutenção | Consulta paginada de veículo existente 200 |
| Sankhya | Uma consulta fiscal de nota já utilizada: 200, uma nota, carga física não inferida |

**36/36 verificações de API e permissões aprovadas.** Não foram criados seed,
usuários fictícios, planejamentos, viagens, entregas, despesas ou movimentações
financeiras para testar produção. Não se executou cálculo com gravação de
planejamento nem lançamento operacional. A consulta normal de Rastreamento pode
atualizar seu cache e estado técnico com dados reais, conforme comportamento do produto.
Foi feita uma consulta de Rastreamento e uma consulta fiscal de amostra existente;
não houve consulta de histórico GPS, geocodificação ou descoberta de frota.

As três posições retornadas estavam antigas e receberam `SEM_COMUNICACAO`;
não são evidência de GPS atual. O coletor permaneceu desligado e os quatro
parâmetros de carga permaneceram ausentes no processo em produção. Não houve
consulta extra de histórico para tentar transformar posições antigas em atuais.

A validação pós-deploy cobre consultas e autorização efetivas das APIs, serviços
e entrega pública da SPA. Não substitui uma nova rodada interativa de todos os
formulários ou uma sessão de login com senha real. Login com senha, fluxos de
edição e alterações operacionais permanecem cobertos pelos testes homologados
anteriores; não foram repetidos com gravações em produção.

## Pendências e riscos residuais

- Pósitron: cotas contratuais, liberação comercial/ambiente, unidade de velocidade
  e tratamento contratual de timestamp sem offset aguardam fornecedor.
- Sankhya: campos/unidades de peso e cubagem e conferência independente do ERP
  aguardam responsável; entradas manuais exigem informação confiável do gestor.
- A Central lê posições persistidas; com coletor desligado, podem envelhecer até
  uma consulta da tela de Rastreamento. O estado antigo permanece explícito.
- Na janela observada, todas as três posições estavam antigas. Atualidade das
  posições depende dos dados retornados pela Pósitron; não se certifica rastreamento
  contínuo ou atualização em tempo real nesta publicação parcial.
- Login interativo com senha e conferência visual dos formulários em produção
  não foram exercitados. As permissões dos quatro perfis foram verificadas pela API.
- Validação pontual não substitui observação operacional prolongada nem ensaio de carga.

**Parecer final:** publicação tecnicamente estável na janela observada, com pipeline,
migrations, inicialização, saúde pública, consultas dos módulos e permissões aprovados.
Homologação parcial permanece explícita para GPS atual, condições contratuais,
campos/unidades ERP e conferência interativa de login. Nenhuma nova funcionalidade
foi iniciada após o deploy; os registros posteriores são documentação e evidências.
