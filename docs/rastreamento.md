# Rastreamento

O item fica entre Viagens e Ocorrências. `/rastreamento` redireciona para `/admin/rastreamento`, protegido para gestores. A tela consulta o backend a cada 30 segundos, apresenta todos os veículos cadastrados, filtros, mapa Leaflet/OpenStreetMap, detalhes e rota das últimas 24 horas. Atualização da consulta não significa atualização do GPS; cada posição exibe sua data própria. O mapa requer acesso à internet para carregar os tiles.

No cadastro de Veículos, abra **Editar veículo** para salvar separadamente o vínculo com o ID do rastreador Pósitron. Para um veículo novo, salve o cadastro antes de vincular. IDs são únicos. Trocar o ID remove posições anteriores daquele veículo para evitar misturar equipamentos.

Migration: `20261009_0007`, tabelas `vehicle_tracking` e `tracking_positions`. Execute `alembic upgrade head` no backend antes de iniciar a nova versão. Nenhum banco de produção foi alterado durante o desenvolvimento.

API interna, somente gestores:

- `GET /api/tracking`: frota, posição mais recente e viagem/motorista atuais.
- `PUT /api/tracking/{vehicle_id}/link`: `provider: POSITRON`, `tracker_id`, `active`.
- `GET /api/tracking/{vehicle_id}/history?hours=24`: histórico ordenado, até 168 horas e 10.000 pontos.

Sem posição: aguardando primeira posição. Posição com mais de cinco minutos: sem comunicação. Sem velocidade: velocidade indisponível, sem inferir veículo parado. Não há posições demonstrativas ou endpoint público para inserir localizações. Origem/destino não existem no modelo atual de viagem e não são inventados.

## Positron Sync

Contrato validado em 14/10/2026: [Swagger oficial](https://webservices.positronrt.com.br/srb-external-ws/swagger-ui/index.html), OpenAPI 1.0.10. O perfil LOGISTICS atende ao rastreamento. Teste real: login aceito, ambiente DEVELOPMENT, cinco veiculos e cinco posicoes. Esses dados pertencem ao fornecedor, e nao a frota Modial.

Configure `POSITRON_LOGIN` e `POSITRON_PASSWORD` exclusivamente no backend com as credenciais proprias. Os arquivos Compose encaminham essas variaveis. No Azure, configure as variaveis do servico. As credenciais de teste nao foram gravadas nem ativadas automaticamente.

Endpoints usados: POST /api/v1/auth/token (login/password e token Bearer, renovado apos HTTP 401), GET /api/v1/vehicle/list, GET /api/v1/position/latest?withAddress=true e POST /api/v1/position/history (idVehicle, start, end, withDetailedAddress).

Gestores podem consultar `GET /api/tracking/provider/vehicles` para obter placas e idVehicle autorizados. No cadastro, o campo existente tracker_id deve receber o **idVehicle**, e nao o PIN/serial do rastreador. Confira os vinculos anteriores. Nunca vincule veiculos de teste aos caminhoes reais.

Com a tela aberta, a consulta da frota sincroniza e persiste as ultimas posicoes, no maximo uma vez a cada 30 segundos por processo. Nao ha coletor continuo com a tela fechada. O botao de rota recupera o historico remoto das ultimas 24 horas. O endpoint realtime nao e utilizado: ele consome os eventos ao ler.

Se um veiculo vinculado nao aparecer na resposta de ultimas posicoes, a sincronizacao consulta seu historico das ultimas 24 horas, no maximo uma vez a cada cinco minutos por rastreador e processo. Isso recupera posicoes omitidas pelo endpoint principal, sem trocar vinculos nem alterar a data GPS. Em 15/12/2026, o STS6H84 estava ausente de latest, mas tinha registros mais recentes em history. Se o proprio historico estiver atrasado, a tela continua indicando a data real e o status sem comunicacao.

A data GPS e moduleDatetime, interpretada como UTC quando nao tem offset, conforme o padrao de datas documentado. Posicoes explicitamente sem GPS ou estimadas sao ignoradas. Falhas preservam as posicoes existentes e exibem aviso; erros no historico sao apresentados ao gestor. A persistencia evita duplicacao por veiculo/data. Tokens e senhas permanecem no backend.

Antes de producao, confirmar com a Positron: acesso a frota Modial, limites de consulta, UTC para moduleDatetime sem offset, unidade da velocidade e eventual liberacao de IP.

Resposta sugerida ao fornecedor:

> Bom dia! Avaliamos a documentacao Sync e validamos o login e as consultas de veiculos e ultimas posicoes com o usuario de teste LOGISTICS. Precisamos consultar posicoes e historico dos caminhoes Modial. Solicitamos credenciais proprias no perfil LOGISTICS, com acesso a nossa frota, e a relacao de placas com seus idVehicle. Poderiam confirmar os limites de consulta, o fuso de moduleDatetime sem offset, a unidade da velocidade e eventual necessidade de liberacao de IP? Obrigado!


## Validacao com credenciais Modial em 22/10/2026

Login real aceito com perfil LOGISTICS. A resposta de autenticacao identifica o ambiente como DEVELOPMENT; confirmar com a Positron a liberacao para uso em producao. A consulta de veiculos e de ultimas posicoes retornou quatro registros. Credenciais configuradas somente no .env local, ignorado pelo Git; nao foram aplicadas ao servidor de producao.

O teste real de historico revelou HTTP 400 (JSON invalido) quando as datas possuem microssegundos. O cliente agora envia UTC no formato YYYY-MM-DDTHH:MM:SSZ, validado com retorno de historico real. Ha teste de regressao para conversao de fuso e remocao de microssegundos.

Publicacao pendente: configurar POSITRON_LOGIN e POSITRON_PASSWORD no .env do servidor, publicar a versao corrigida e vincular cada veiculo pelo idVehicle correspondente a placa. O GitHub CLI local apresentou autenticacao invalida durante esta validacao. Nao houve alteracao no banco de producao.


## Configuracao de producao pelo deploy

O workflow Deploy Oracle exige os secrets POSITRON_LOGIN e POSITRON_PASSWORD no GitHub. Eles sao transferidos por SSH para o .env privado da VM antes de recriar o container; nao fazem parte da imagem nem do repositorio. Apos o health check, python -m app.configure_tracking consulta a Positron, cria vinculos somente para placas identicas (ignorando hifen, espacos e caixa), preserva todos os vinculos existentes e persiste as posicoes reais. Placas ambiguas ou sem correspondencia sao reportadas sem vinculo automatico. A verificacao falha se a frota nao apresentar nenhuma posicao utilizavel. A conta ainda deve ter seu ambiente DEVELOPMENT confirmado com o fornecedor.
# Central de Operações — Etapa 1

A Central de Operações está disponível em `/admin/central-operacoes`, para Gestor
e Master. `GET /api/operations` é uma projeção de leitura: não consulta provedores
externos e não altera viagens, notas, checklist, ocorrências ou planejamentos.

O lifespan do backend inicia o coletor Pósitron mesmo sem navegador ou WebSocket
conectado. O mesmo serviço `sync_latest` atende o coletor e a API de rastreamento
existente. A consulta manual continua compatível e respeita a programação compartilhada.

Configuração no backend:

| Variável | Padrão | Uso |
| --- | --- | --- |
| `TRACKING_SYNC_ENABLED` | `true` | Habilita o coletor independente. |
| `TRACKING_POLL_SECONDS` | `60` | Intervalo entre sincronizações; mínimo de 30 segundos. |
| `TRACKING_REQUEST_INTERVAL_SECONDS` | `1` | Espaçamento mínimo compartilhado entre chamadas HTTP, inclusive autenticação. |
| `TRACKING_STALE_SECONDS` | `300` | Idade GPS a partir da qual a posição é sinalizada como antiga. |
| `TRACKING_RETRY_MAX_SECONDS` | `3600` | Teto base da espera progressiva; `Retry-After` pode exigir uma espera maior. |

Os valores são parâmetros locais, não uma declaração da cota contratual da conta.
Ajustar ao contrato Pósitron antes da operação real. Uma resposta 429/503 posterga
também o orçamento compartilhado de chamadas, inclusive quando vem do histórico
ou da listagem de veículos. O coletor aplica backoff exponencial com jitter e
respeita `Retry-After` em segundos ou data HTTP.

Em PostgreSQL, uma conexão dedicada mantém um advisory lock durante cada tick,
mesmo quando a sessão de persistência faz commit. Outro processo não coleta em
paralelo; encerramento do processo libera o lock. Instalações SQLite locais usam
um lock do sistema operacional ao lado do arquivo do banco. O histórico de
recuperação é limitado a um veículo ausente por tick, em rodízio, e somente
executa com `TRACKING_SYNC_ENABLED=true`. Com o coletor desativado, a tela
mantém a consulta de posições sob demanda, limitada pelo orçamento compartilhado,
sem acrescentar recuperação automática de histórico.

Na publicação parcial da Etapa 6, o Compose Oracle usa coletor desativado por
padrão e o servidor deve manter `TRACKING_SYNC_ENABLED=false` até a confirmação
das cotas contratuais. O pipeline não executa descoberta nem vinculação automática
de rastreadores. Os vínculos existentes são preservados.

A migration `20261228_0024` acrescenta somente `tracking_sync_state`, uma tabela
técnica com tentativas, último sucesso, próxima tentativa, falhas, mensagem,
orçamento HTTP e cursor de recuperação. Não cria entidades operacionais paralelas.
Aplicar as migrations antes de executar a versão nova do backend.

As posições usam a unicidade existente `(vehicle_id, recorded_at)` com inserção
em lote e `ON CONFLICT DO NOTHING`. Um vínculo alterado durante uma consulta é
revalidado antes da gravação. Não são aceitas posições futuras além de cinco
minutos de tolerância, posições estimadas nem coordenadas fora do contrato.

Uma falha conserva o último GPS válido e o último sucesso de sincronização.
`generated_at`/`checked_at` significam leitura do sistema, enquanto `recorded_at`
é o horário original do GPS. A central apresenta os dois conceitos separadamente.
As gravações usam as versões transacionais e os tópicos WebSocket existentes;
não há um segundo barramento de eventos.

Sem período explícito, a central mostra rotas de hoje e inclui viagens ainda
ativas de dias anteriores. Períodos explícitos filtram as rotas pela saída ou
pela programação, com limite de 93 dias. Ocorrências ainda abertas da frota
selecionada continuam visíveis para acompanhamento. Filtros disponíveis:
`start`, `end`, `driver_id`, `vehicle_id`, `route_id`, `status` e `situation`.

Progresso significa paradas tratadas, incluindo não realizadas. Concluídas,
pendentes e não realizadas aparecem separadamente. Coletas são identificadas
por informação explícita de retirada no planejamento ou atendimento; uma parada
genérica não é transformada silenciosamente em coleta. Chegada e retorno ficam
indisponíveis quando faltam duração por trecho e tempo de atendimento; a duração
total planejada não é convertida em uma previsão falsa a partir do GPS atual.

Alertas são uma projeção com IDs estáveis por registro, sem notificações push
novas. Uma entrega não realizada ligada a uma ocorrência aparece uma única vez,
com link para a ocorrência. Atraso automático exige horário de saída programado
e execução ainda não iniciada. Ocorrências de atraso relatadas continuam acessíveis
pela origem, sem inventar minutos de atraso para uma viagem sem compromisso horário.
