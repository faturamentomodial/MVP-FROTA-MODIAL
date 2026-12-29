# Etapa 1 — Central de Operações em Tempo Real

**MODIAL FROTAS · 28/12/2026 · branch `feature/central-logistica-v2`.**

**Implementação concluída, validações aprovadas e homologação técnica aprovada pelo solicitante.** A Etapa 2 não foi iniciada.

## 1. Referências, baseline e preservação

Referências: [Etapa 0](relatorio-etapa-0-central-logistica-v2.md), [Etapa 0.1 homologada](relatorio-etapa-0.1-central-logistica-v2.md) e [plano de evolução](evolucao-central-logistica.md). A aprovação recebida autoriza exclusivamente a Etapa 1.

A branch solicitada já estava associada ao worktree `C:\Users\MODIAL\Desktop\PROJETOS\MVP FROTA-central-logistica-v2`, HEAD `eec997787a0295debdf0db557e91f29d6593a69a`. O checkout original estava em `etapa-0.1-baseline-tecnica`, HEAD `04725279d30b9de1b120d3d08418e0e1a3486db1`. Nenhuma dessas referências foi movimentada.

As correções homologadas da Etapa 0.1 foram transpostas para a árvore de trabalho da feature, sem merge nem commit. A implementação do sequenciador com retorno independente, já existente nessa branch, foi conservada. Os testes adicionais locais da Etapa 0 também foram preservados. O teste manual de template e os testes de fronteira da Etapa 0.1 permanecem presentes, sem definições duplicadas de funções.

As três alterações locais originais — `backend/app/services/tracking.py`, `backend/tests/test_tracking.py` e `docs/rastreamento.md` — continuam **idênticas no checkout original**. Seus conteúdos foram copiados para a feature antes da evolução, inclusive a recuperação de posições por histórico e os respectivos testes. O novo controle persistido substitui os relógios e caches locais de sincronização; os testes foram adaptados para observar esse estado, preservando os cenários funcionais anteriores.

Foi salvo um backup dos arquivos locais preexistentes em `%TEMP%/modial-etapa-1-preservacao`. Os hashes e as referências estão em [preservacao.json](evidencias-etapa-1/preservacao.json). A `main` continua em `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`.

**Não houve commit, push, merge, deploy, conexão com banco de produção nem alteração de credenciais operacionais.** Dependências e lockfiles do produto não foram alterados.

## 2. Funcionalidades implementadas

### Central de Operações

Nova tela em `/admin/central-operacoes`, com entrada no menu de Gestor e Master. O visual conserva a marca, o laranja, o grafite e os fundos claros existentes.

- Mapa de frota com posições persistidas, ícones de veículos existentes e seleção por marcador ou lista. GPS antigo aparece em cinza e com indicação textual.
- Indicadores de motoristas em atividade, veículos disponíveis, veículos em viagem e saídas programadas em atraso.
- Rotas programadas, em andamento, finalizadas e canceladas, com links para os módulos existentes.
- Progresso individual, contagens de concluídas, não realizadas e pendentes e as três próximas paradas ainda não resolvidas.
- Entregas e coletas identificadas explicitamente nos dados operacionais, separadas em pendentes e concluídas.
- Detalhes do veículo selecionado: placa, modelo, motorista, último GPS, viagem atual e progresso da rota no período, com acesso ao cadastro e à viagem completa.
- Filtros por motorista, veículo, rota, início/fim do período, situação da rota e situação da frota. Incluem disponível, em viagem, sem comunicação, atenção e inativo.
- Identificação separada do horário da leitura da central, da última sincronização Pósitron bem-sucedida e da posição GPS original.
- Tratamento de carregamento, ausência de dados, falha de leitura e preservação da última resposta válida com aviso explícito.

Sem filtro de período, a central considera as rotas de hoje e inclui viagens ainda ativas iniciadas antes. Um período explícito considera saída/programação e aceita até 93 dias. Ocorrências ainda abertas da frota selecionada continuam visíveis para acompanhamento, mesmo quando antigas.

Progresso é a proporção de **paradas tratadas**, incluindo as não realizadas, conforme o comportamento operacional existente. A interface apresenta separadamente quantas foram concluídas e quantas não foram realizadas. Uma rota sem paradas apresenta progresso indisponível, em vez de 0% ou 100% inventados.

### Previsões e atrasos verificáveis

Chegada e retorno apresentam `null` e uma explicação quando não há dados suficientes. O modelo atual conserva duração total de planejamento, mas não fornece duração validada de cada trecho restante nem tempo de atendimento. Não foi usado o total da rota como se fosse uma previsão a partir do GPS atual; também não foram inventados dados para tornar uma estimativa calculável.

O atraso calculado exige execução programada com horário explícito de saída, ainda não iniciada, e horário atual posterior ao programado. Uma reserva do dia inteiro não gera atraso a partir da meia-noite. Uma viagem sem compromisso horário não ganha minutos de atraso arbitrários. Ocorrências de atraso relatadas permanecem visíveis pelo registro de origem.

### Rastreamento contínuo

O lifespan do backend inicia o coletor independentemente de páginas ou conexões WebSocket. O coletor e a API existente utilizam o mesmo `sync_latest` e o mesmo `PositronTrackingProvider`.

- Consultas periódicas configuráveis e espaçamento compartilhado para cada requisição HTTP, inclusive autenticação e renovação de token.
- Exclusão mútua entre processos por advisory lock em PostgreSQL, mantido em conexão dedicada durante os commits da sessão de trabalho. O encerramento do processo libera o bloqueio. SQLite local usa lock do sistema operacional.
- Estado técnico persistido com última tentativa, último sucesso, próxima tentativa, número de falhas, diagnóstico e orçamento de chamadas.
- Retentativas com espera exponencial e jitter; respeito a `Retry-After` numérico ou em data HTTP. Erros 429/503 em histórico/listagem manual também adiam o orçamento compartilhado das outras chamadas.
- Recuperação de veículos omitidos no último lote pelo histórico de 24 horas, limitada a **um veículo por tick**, em rodízio, para evitar rajadas proporcionais ao tamanho da frota.
- Inserção em lotes de até 100 posições, com `ON CONFLICT DO NOTHING` sobre a unicidade existente por veículo e horário GPS. Horários são normalizados para UTC, inclusive quando o mesmo instante chega em fusos diferentes. Contagem das inserções por IDs retornados, compatível com PostgreSQL e SQLite.
- Revalidação do vínculo do rastreador antes da gravação, evitando associar uma resposta antiga a um veículo cujo rastreador foi trocado durante a consulta.
- Preservação das posições anteriores nas falhas; nenhuma gravação simulada no produto. São mantidas as validações de coordenadas, velocidade, GPS real e exclusão de posições estimadas; horários além de cinco minutos no futuro são rejeitados.

O valor padrão de consulta é 60 segundos, com mínimo configurável de 30 segundos; a separação HTTP padrão é 1 segundo. O limiar de GPS antigo é 300 segundos. São parâmetros locais, **não uma afirmação de cota contratual Pósitron**. A documentação de configuração está em [rastreamento.md](rastreamento.md).

### Central de alertas

Alertas de posição antiga/primeira posição não recebida, atendimento não realizado, ocorrência aberta/em análise, saída programada atrasada, checklist com problemas e integração Pósitron não configurada, com falha ou sem sucesso recente.

Cada alerta recebe ID determinístico por origem, categoria, prioridade e link para o registro. Uma entrega não realizada ligada a uma ocorrência aparece uma única vez, com link direto para a ocorrência. Não foi criado um segundo cadastro de alertas nem um canal novo de notificações push. A ordenação prioriza alta, média e baixa; a tela permite filtrar prioridade.

Não são inferidas falhas históricas do Sankhya sem diagnóstico persistido que as comprove. Paradas genéricas não são classificadas como coleta apenas por serem paradas: a identificação exige informação explícita de retirada no planejamento ou no atendimento.

## 3. Arquitetura adotada

```mermaid
flowchart LR
    UI[Central administrativa] --> API[GET /api/operations]
    API --> P[Projeção de leitura agrupada]
    P --> D[(Viagens, notas, planos, execuções, frota, checklist e ocorrências)]
    P --> GPS[(Posições GPS e estado técnico)]
    L[Lifespan do backend] --> S[Serviço de rastreamento existente]
    S --> LOCK[Bloqueio e orçamento compartilhados]
    LOCK --> POS[Provedor Pósitron existente]
    S --> GPS
    GPS --> V[Versões transacionais existentes]
    D --> V
    V --> WS[WebSocket existente]
    WS --> UI
```

`GET /api/operations` é o único endpoint novo. Consolida os módulos, não chama provedores externos e não escreve entidades. Os contratos dos endpoints anteriores foram preservados. A API de rastreamento continua disponível com sincronização manual compatível, coordenada com o coletor.

As leituras são feitas em lotes, com `selectinload` das notas, consulta agrupada da última posição por veículo e mapas em memória para associação. `raiseload` impede carregamento implícito de relacionamentos na projeção. Não há consulta por veículo, motorista, nota ou ocorrência. O período limita o histórico das rotas; a frota e as pendências operacionais são consultadas coletivamente.

Uma programação que atravessa a meia-noite continua vinculada à viagem real, ainda que a saída esteja fora do dia consultado. As referências adicionais são resolvidas em um lote, mantendo o status, o checklist e o progresso corretos e evitando falso alerta de saída não iniciada. Esse caso pode acrescentar duas consultas agrupadas às 12 da massa de desempenho; não acrescenta uma consulta por rota.

Os cálculos ficam no backend. O React apresenta progresso, contagens, atraso e qualidade GPS recebidos; não recalcula essas regras. As versões transacionais e os tópicos existentes de rastreamento, viagens, rotas, veículos, motoristas, ocorrências, checklist e tarefas invalidam a leitura da central. Uma atualização de segurança a cada 30 segundos também permite refletir envelhecimento de GPS e passagem do horário programado.

### Reutilização e duplicação eliminada

| Recurso | Reutilização efetiva |
| --- | --- |
| `FleetMap` | Extraído do mapa de Rastreamento e usado pelas duas telas; mantém histórico, ícones por veículo e tratamento de redimensionamento. Nenhum segundo renderizador de frota foi copiado. |
| `invoice_destination` | Resolução de endereço de uma nota/parada/tarefa compartilhada entre inserção de tarefas e projeção operacional. |
| `projected_execution_status` | Regra de situação compartilhada com o serviço de programação existente, sem consultas por execução na central. |
| `position_quality` | Mesma classificação de vínculo, primeira posição e GPS antigo para Rastreamento e Central. |
| `UNRESOLVED` e `ACTIVE_TRIP_STATUSES` | Constantes de domínio existentes usadas para pendências e viagens ativas. |
| `sync_latest`, `persist_positions`, `PositronTrackingProvider` | Evoluídos no serviço já existente; sem integração ou provedor paralelo. |
| `useRealtimeEffect`, `api`, `require_admin` e layouts | Clientes, eventos, segurança e apresentação existentes. |

Foram removidos os relógios/caches locais de sincronização substituídos por estado compartilhado, a renderização de frota antes embutida em `TrackingPage` e os imports sem uso `CheckCircle2`/`useMemo` do dashboard. Não foram removidas APIs públicas ou dependências sem comprovação de obsolescência. Todos os novos serviços e componentes possuem consumidores reais.

## 4. Banco de dados e segurança

Uma única migration nova: `20261228_0024_tracking_sync.py`, posterior a `20261112_0023`.

Cria somente `tracking_sync_state`, com chave `provider` e os campos técnicos `last_attempt_at`, `last_success_at`, `next_attempt_at`, `next_request_at`, `failures`, `error` e `history_cursor`. Nenhuma nova entidade de viagem, veículo, entrega, coleta ou ocorrência foi criada. A unicidade e os índices de `tracking_positions` já existentes foram reutilizados.

O upgrade considera a particularidade histórica da migration inicial, que cria o metadata atual em instalações vazias. Foram testados instalação vazia, upgrade repetido e downgrade/upgrade entre a revision anterior e a nova, preservando o veículo de controle. O downgrade remove apenas o estado técnico de sincronização.

PostgreSQL **16.16**, cluster novo em `%TEMP%/modial-etapa-1/pgdata`, escuta exclusiva em `127.0.0.1:55441`, usuário de teste `etapa1` e bancos com prefixo aleatório `etapa1_`. O cluster exclusivo foi encerrado após a validação. O ambiente de interface usa outro SQLite descartável e credenciais fictícias de teste. Não foram reutilizados dados ou configurações de produção.

O endpoint exige `require_admin`, que aceita Gestor e Master. Compras e Motorista são bloqueados também pela API; ocultar o menu não é o controle de segurança. Os acessos anteriores de Compras ao rastreamento e às viagens continuam preservados. O teste de navegador cobre menu, URL direta e resposta HTTP 403.

## 5. Validação e resultados

| Verificação | Resultado |
| --- | --- |
| Backend completo, rodada anterior ao endurecimento final | 269/269 aprovados, 21 avisos, 435,14 s |
| Backend completo, fechamento final | **273/273 aprovados**, zero falhas/erros/ignorados; 21 avisos; 411,85 s |
| Fechamento focado sobre o código final de projeção/rastreamento | **45/45 aprovados**, zero falhas/erros/ignorados; 71,23 s |
| Complementares da baseline, mesmos 31 casos | **31/31 aprovados**, zero falhas/erros/ignorados; 42,52 s |
| Frontend | **16/16 aprovados**, incluindo os 12 anteriores e quatro casos de permissões |
| Build de produção | **Aprovado**, `tsc -b && vite build` |
| TypeScript com `noUnusedLocals` e `noUnusedParameters` | **Aprovado** após remoção dos dois imports conhecidos |
| PostgreSQL isolado | Instalação, atualização, preservação, concorrência e orçamento compartilhado aprovados; evidência JSON vinculada abaixo |
| Navegador Chromium | **Nove verificações aprovadas**, zero exceções JavaScript |
| Responsividade | Desktop 1440×1000, mobile 390×844 e tablet 768×1024; sem overflow horizontal nos tamanhos móveis |
| Análise estática | Sintaxe de 69 módulos Python aprovada; nenhuma função de teste duplicada nos módulos revisados; novos componentes e funções com consumidores |
| Integridade | `git diff --check` aprovado; preservação do checkout original e da main conferida |

Os **275 resultados da baseline** representam 232 execuções do backend completo + 31 execuções complementares de casos já contidos nele + 12 execuções frontend. Não são 275 testes únicos. A comparação de JUnit conserva os 232 casos do backend, normalizando apenas dois IDs parametrizados com tokens fictícios gerados a cada execução e preservando sua multiplicidade. Nenhum caso foi removido, desabilitado ou marcado como falha esperada para obter aprovação.

A árvore final coleta **274 casos backend**. A regressão completa aprovou 273; a rodada focada posterior exercitou os módulos finais de projeção e rastreamento, repetindo 44 casos e acrescentando um caso de programação atravessando a meia-noite. A união dos JUnit cobre **274/274 casos backend**, além dos **16/16 frontend**. O crescimento sobre a baseline é de nove casos da Etapa 0 preservados na feature, 33 casos backend da Etapa 1 e quatro casos frontend. As repetições focadas e complementares não são contadas como testes únicos novos. A lista coletada e a comparação estão em [coleta-final.log](evidencias-etapa-1/coleta-final.log) e [baseline-comparison.json](evidencias-etapa-1/baseline-comparison.json).

Os nove testes de sequenciador/template da Etapa 0 presentes na feature foram mantidos além da baseline da Etapa 0.1. Os demais acréscimos validam a Etapa 1: coleta sem interface, início pelo lifespan sem requisição, falha e recuperação, espera progressiva, 429 compartilhado, posições duplicadas, concorrência, troca de rastreador durante consulta, orçamento do histórico, GPS futuro/antigo, progresso, coletas, alertas, permissões, ausência de estimativas, períodos e filtros.

### PostgreSQL e desempenho

O script usa processos Python independentes para provar: apenas um coletor chama o provedor por intervalo; outro processo não adquire o bloqueio; encerramento forçado do dono libera o advisory lock; duas persistências concorrentes não duplicam posições; espaçamento HTTP e pausa por limitação são compartilhados.

A massa de desempenho é sintética e isolada: **200 veículos, 400 viagens, 4.000 notas e 10.100 posições GPS**, com 20 projeções. A rodada final executou **12 consultas**, mediana de **271,07 ms**, percentil 95 de **484,38 ms**, máximo de **624,10 ms** e resposta de aproximadamente **424 kB**. A última posição agrupada teve execução de aproximadamente **5,31 ms** no `EXPLAIN ANALYZE`. Os números de reprodução estão em [postgresql.json](evidencias-etapa-1/postgresql.json) e [postgres-explain.txt](evidencias-etapa-1/postgres-explain.txt).

Esses números descrevem o ambiente local de teste, não um SLA ou teste de carga concorrente de produção. A suíte funcional geral usa SQLite; PostgreSQL real foi utilizado nas migrations, bloqueios, persistência concorrente e projeção de desempenho.

### Interface e tempo real

O teste de navegador usa o build de produção servido pelo FastAPI local, autenticação real e bancos descartáveis. Seleciona um marcador, abre a viagem, filtra rota/frota/prioridade e altera uma nota em outra sessão do banco. O progresso muda de **50% para 75% sem recarregar a página**, em até dez segundos, por invalidação do WebSocket existente, antes do intervalo de atualização de 30 segundos.

Foram verificados Master, Gestor, Compras e Motorista, menu mobile, mapa de Rastreamento após extração do componente, ausência de overflow e exceções JavaScript. Os nove resultados estão em [interface.json](evidencias-etapa-1/interface.json).

### Evidências e reprodução

- [Backend completo](evidencias-etapa-1/backend-completo.xml), [log](evidencias-etapa-1/backend-completo.log), [comparação da baseline](evidencias-etapa-1/baseline-comparison.json).
- [Rodada focada final](evidencias-etapa-1/backend-focado.xml), [log](evidencias-etapa-1/backend-focado.log), [consolidação dos gates](evidencias-etapa-1/verificacao-final.json).
- [Complementares](evidencias-etapa-1/backend-complementar.xml), [lista exata dos 31 casos](evidencias-etapa-1/complementares-nodeids.json).
- [Frontend](evidencias-etapa-1/frontend.log), [build](evidencias-etapa-1/build.log), [TypeScript adicional](evidencias-etapa-1/typescript-unused.log), [análise estática](evidencias-etapa-1/analise-estatica.json).
- [Inventário dos arquivos](evidencias-etapa-1/arquivos.json), com identificação dos arquivos locais preexistentes.
- [Script PostgreSQL](evidencias-etapa-1/validar_postgresql.py), [resultado](evidencias-etapa-1/postgresql.json), [log](evidencias-etapa-1/postgresql.log).
- [Script de interface](evidencias-etapa-1/validar_interface.py), [resultado](evidencias-etapa-1/interface.json), [log](evidencias-etapa-1/interface.log).

```powershell
# Worktree da feature, diretório backend; Python da venv local existente.
& $pythonTeste -m pytest -v --junitxml=../docs/evidencias-etapa-1/backend-completo.xml
& $pythonTeste -m pytest tests/test_operations.py tests/test_tracking_worker.py tests/test_tracking.py -q --junitxml=../docs/evidencias-etapa-1/backend-focado.xml
& $pythonTeste ../docs/evidencias-etapa-1/validar_postgresql.py
& $pythonTeste ../docs/evidencias-etapa-1/validar_interface.py

# Diretório frontend.
npm test
npm run build
npx --no-install tsc -p tsconfig.app.json --noUnusedLocals --noUnusedParameters --incremental false
```

O script PostgreSQL requer o cluster descartável em loopback indicado no próprio arquivo; não lê uma URL operacional. O script da interface cria seu próprio SQLite, inicia um servidor em `127.0.0.1:18081` e o encerra ao terminar. Playwright já estava instalado na venv de validação; não foi acrescentado às dependências do produto. As execuções pytest precisam ser sequenciais, pois a fixture histórica compartilha `backend/test_fleet.db`; trocar apenas `basetemp` não isola esse banco.

Durante a implementação, testes intermediários identificaram a adaptação necessária das fixtures ao controle persistido, o repasse ausente de `Retry-After` e a inadequação de `rowcount` para contar inserções pelo driver PostgreSQL. As causas foram corrigidas antes da execução final. A validação visual também corrigiu rótulos com codificação inválida e ajustou o ambiente de teste para e-mails válidos e origem WebSocket explícita, sem relaxar validações do produto. Foi acrescentado um teste de limite de dia em São Paulo, com normalização dos parâmetros de período para UTC antes das consultas.

Uma rodada intermediária foi invalidada por erro de execução: dois processos pytest compartilharam o mesmo SQLite descartável e as fixtures de recriação do schema interferiram entre si. Os processos foram encerrados e os resultados descartados; a suíte final foi reiniciada sozinha, sobre o schema recriado. Não se atribui essa interferência ao produto nem se contabilizam suas aprovações parciais. O log está em `iteracao-interferencia-sqlite.log`. Resultados intermediários não substituem os gates finais.

## 6. Capturas de tela

Todas as capturas identificam **ambiente isolado com dados de teste**; não representam frota real, sucesso de conexão com a Pósitron nem posições simuladas inseridas no produto.

### Desktop — mapa, veículo selecionado, alertas e rotas

![Central de Operações em desktop, com dados de teste](evidencias-etapa-1/central-desktop.png)

### Mobile — indicadores e filtros

![Central de Operações em mobile](evidencias-etapa-1/central-mobile.png)

### Mobile — rotas e progresso após atualização em tempo real

![Rotas e progresso em mobile](evidencias-etapa-1/central-mobile-rotas.png)

## 7. Arquivos criados, modificados e removidos

### Criados para a Etapa 1

| Arquivo | Finalidade |
| --- | --- |
| `backend/app/api/operations.py` | Endpoint consolidado de leitura, filtros e acesso administrativo. |
| `backend/app/services/operations.py` | Projeção, progresso, pendências, contagens, alertas e filtros. |
| `backend/app/services/route_stops.py` | Resolução compartilhada do destino de uma parada operacional. |
| `backend/app/models/tracking_sync.py` | Estado técnico da integração. |
| `backend/migrations/versions/20261228_0024_tracking_sync.py` | Migration incremental do estado técnico. |
| `backend/tests/test_operations.py` | Regras, filtros, consultas agrupadas, estimativas e permissões. |
| `backend/tests/test_tracking_worker.py` | Coletor, lifespan, idempotência, concorrência e recuperação. |
| `frontend/src/components/FleetMap.tsx` | Mapa de frota compartilhado. |
| `frontend/src/pages/admin/OperationsPage.tsx` | Nova interface administrativa. |
| `frontend/src/pages/admin/operations.css` | Estilos e responsividade da central. |
| `frontend/tests/access.test.mjs` | Permissões da nova tela e preservação dos acessos anteriores. |
| `docs/relatorio-etapa-1-central-logistica-v2.md` | Este relatório. |
| `docs/evidencias-etapa-1/` | Scripts de reprodução, resultados, logs, XML, JSON, análise de consultas e três capturas. |

### Modificados nesta implementação

| Arquivo | Alteração |
| --- | --- |
| `.env.example` | Parâmetros do coletor. |
| `.gitignore` | Arquivos locais de lock SQLite. |
| `backend/app/api/router.py` | Registro do único endpoint novo. |
| `backend/app/api/tracking.py` | Reutilização da qualidade GPS, diagnóstico e controle compartilhado de histórico. |
| `backend/app/core/config.py` | Configuração e validação dos intervalos. |
| `backend/app/models/__init__.py` | Registro do modelo técnico. |
| `backend/app/services/realtime.py` | Coletor no lifespan e versionamento do estado técnico no tópico existente. |
| `backend/app/services/route_scheduling.py` | Regra pura de situação reutilizada pela projeção. |
| `backend/app/services/task_routing.py` | Resolução compartilhada de destinos; preservação da correção de provedor da baseline. |
| `backend/app/services/tracking.py` | Coleta compartilhada, exclusão entre processos, retentativas, orçamento e upsert. |
| `backend/tests/conftest.py` | Fixture MASTER homologada e isolamento do coletor nos testes convencionais. |
| `backend/tests/test_tracking.py` | Cenários locais preservados e adequação das expectativas ao agendamento persistido. |
| `frontend/src/App.tsx` | Rota da Central de Operações. |
| `frontend/src/layouts/AdminLayout.tsx` | Entrada administrativa no menu. |
| `frontend/src/pages/admin/TrackingPage.tsx` | Consumo do mapa compartilhado. |
| `frontend/src/pages/admin/DashboardPage.tsx` | Remoção de dois imports sem uso conhecidos. |
| `docs/rastreamento.md` | Conteúdo local preservado e documentação do novo funcionamento. |

### Transposição da Etapa 0.1 e arquivos preexistentes

Além dos arquivos acima, foram transpostos os ajustes homologados de `backend/pytest.ini`, `backend/tests/test_master_role.py`, `test_purchasing_role.py`, `test_purchasing_route_map.py`, `test_users.py`, `test_route_plans.py`, `test_route_templates.py` e `test_tasks.py`, e copiado `docs/relatorio-etapa-0.1-central-logistica-v2.md`. São correções da baseline, identificadas separadamente para não atribuí-las à nova funcionalidade.

Os arquivos locais `docs/relatorio-etapa-0-central-logistica-v2.md`, `docs/baseline-central-logistica-v2/`, o teste manual adicional de template e as alterações de `backend/tests/test_routing_optimizer.py` já existiam nesse worktree. Foram preservados; não são novos entregáveis criados pela Etapa 1. O sequenciador extraído já fazia parte do HEAD da feature.

**Arquivos versionados removidos: nenhum.** A eliminação de duplicações ocorreu dentro dos módulos e na extração compartilhada, sem excluir contratos públicos.

## 8. Limitações, riscos e parecer

- Não foram feitas chamadas com credenciais reais à Pósitron ou ao Sankhya. Falha, recuperação, autenticação e limitação foram exercitadas com respostas de teste; a conexão real e a cota específica da conta precisam ser conferidas no ambiente autorizado de operação. Os intervalos padrão não certificam essa cota.
- O coletor continua com a aplicação backend ativa e credenciais configuradas. Fechar a interface não o interrompe; encerrar todos os processos backend interrompe a coleta. Não foi criado um serviço externo separado nem executado deploy.
- Chegada e retorno ficam indisponíveis enquanto não houver dados suficientes de deslocamento restante e atendimento. A arquitetura não fabrica estimativas para preencher campos.
- Coletas só são contadas quando explicitamente identificadas; paradas genéricas e tarefas sem essa informação continuam como paradas. Não há reconstrução retrospectiva de dados ausentes.
- Checklist com problemas representa o registro existente, não uma inferência de manutenção atual resolvida. Ocorrências respeitam seu status de origem. Não há notificações novas fora da central.
- A leitura é agrupada, mas não foi introduzida paginação de toda a projeção. O limite de período e o benchmark cobrem a massa descrita; frotas/históricos muito superiores exigem medição própria. Não há SLA de produção derivado desse teste local.
- Permanecem os avisos preexistentes de depreciação de Starlette/AnyIO e da configuração Alembic. O Vite avisa sobre o bundle JavaScript acima de 500 kB; o build passa. Não foi incluída uma refatoração geral de bundles.
- As tabelas legadas sem modelos registradas na Etapa 0 não foram removidas. A validação da migration não equivale a restaurar ou migrar um backup operacional real.
- A prova de responsividade usa Chromium e tamanhos emulados; não certifica todos os aparelhos físicos e navegadores.

**Parecer técnico: favorável à homologação da Etapa 1 no escopo implementado e validado, com as limitações explícitas acima.** Não há teste aplicável em falha aceito como exceção. A conectividade real, a cota contratual da integração e a validação sobre dados operacionais não foram atestadas por ensaios isolados e devem ser conferidas antes de operação autorizada.

**Homologação técnica da Etapa 1 aprovada expressamente pelo solicitante nesta conversa.** A aprovação refere-se ao escopo implementado e validado neste relatório, com as limitações registradas acima.

As alterações permanecem locais na branch `feature/central-logistica-v2`, sem commit, push, merge ou deploy. A `main` e o banco de produção foram preservados. A homologação técnica não autoriza essas operações nem o início da Etapa 2, que permanece não iniciada.
