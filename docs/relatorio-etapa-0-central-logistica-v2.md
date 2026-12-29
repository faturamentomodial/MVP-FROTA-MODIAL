# MODIAL FROTAS — Etapa 0: diagnóstico e baseline

Data: 28/12/2026. Escopo: exclusivamente diagnóstico e preparação.

**Resultado: diagnóstico executado e baseline registrada; gate de regressão
reprovado por quatro falhas preexistentes. A Etapa 0 não está homologada e a
Etapa 1 não foi iniciada.** Build, testes frontend, testes complementares de
roteirização e validação das migrations em PostgreSQL passaram.

## 1. Repositório e preservação

- Origem conferida com `git ls-remote`:
  `https://github.com/faturamentomodial/MVP-FROTA-MODIAL.git`.
- Branch remota `feature/central-logistica-v2` e HEAD do checkout de diagnóstico:
  `eec997787a0295debdf0db557e91f29d6593a69a`.
- `origin/main`: `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`.
  A comparação `origin/main...HEAD` apresentou zero commits exclusivos da main e
  um exclusivo da branch de desenvolvimento. Não houve divergência de base.
- O diretório recebido estava na `main`, com alterações locais em
  `backend/app/services/tracking.py`, `backend/tests/test_tracking.py` e
  `docs/rastreamento.md`. Esses arquivos foram preservados no diretório original.
- Criado um worktree separado em
  `C:\Users\MODIAL\Desktop\PROJETOS\MVP FROTA-central-logistica-v2`, na branch
  solicitada. As alterações locais da main não foram incorporadas ao diagnóstico
  do commit de referência e precisarão ser comparadas antes de evoluir rastreamento.
- Lidos integralmente o pedido anexado e `docs/evolucao-central-logistica.md` antes
  das alterações. Não foram encontrados arquivos `AGENTS.md` no projeto.
- Sem merge, deploy, push, commit, alteração de produção ou exclusão de dados
  existentes. Arquivos `.env` operacionais não foram copiados para o worktree.

## 2. Arquitetura e recursos existentes

| Área | Situação observada | Reaproveitamento nas próximas etapas |
| --- | --- | --- |
| Frontend | React 18, TypeScript, Vite, React Router, Leaflet; páginas administrativas e fluxo mobile do motorista | Preservar layouts, estilos, mapa e cliente `api.ts` |
| Backend | Monólito modular FastAPI, SQLAlchemy, Pydantic; 65 arquivos Python em `app`, 37 arquivos de testes | Manter serviços existentes e autorização REST |
| Dados | PostgreSQL 16 no Compose; 23 revisions Alembic; JSON para planejamento e snapshots; tabelas relacionais para operação | Projetar leitura sobre os registros existentes |
| Viagens | Viagem ligada a motorista/veículo; notas operacionais, checklist, ocorrências e quilometragem | Viagem continua sendo a referência operacional e financeira |
| Planejamento | Planos avulsos, templates e execuções; revisão otimista e snapshots; retorno distinto em templates | Estender os contratos sem criar outro roteirizador |
| Tarefas | Inserção na rota ativa, preservando o prefixo iniciado/concluído; controle de revisão | Reutilizar o sequenciador e os bloqueios existentes |
| Tempo real | WebSocket, versões transacionais por tópico, reconexão e invalidação no frontend | Acrescentar consumidores/tópicos somente quando necessário |
| Rastreamento | Posições e vínculos Pósitron persistidos; histórico; mapa com placa, motorista, último GPS e status | Separar coleta contínua da consulta da tela |
| Sankhya | Consulta de notas de venda por número; parceiro, endereço e volumes; autenticação no backend | Peso/cubagem não são importados atualmente |
| Custos | Manutenção em ocorrências com `Numeric(12,2)` e `Decimal` | Não equivale a custo de viagem; não somar manutenção automaticamente |

Inventário dos 92 registros de rotas REST/WebSocket e respectivas dependências de
acesso: [endpoints.json](baseline-central-logistica-v2/endpoints.json).
O inventário não inclui as rotas automáticas de documentação do FastAPI.

O cadastro atual de veículos não possui capacidade em kg, m³ ou consumo médio.
Não existe serviço de custos previstos/realizados por viagem. Essas ausências
foram registradas; nenhum campo ou funcionalidade das etapas seguintes foi criado.

## 3. Revisão da refatoração do sequenciador

O commit inicial extraiu `optimal_order` de `route_planning.py` para
`routing_optimizer.py`. `route_planning` reexporta a função: essa importação tem
consumidores reais nos planos, templates, tarefas e testes; não é import inútil.

- Há uma única implementação de ordenação. Até dez paradas utiliza programação
  dinâmica exata; acima disso, vizinho mais próximo. Não há garantia de ótimo
  global para a heurística.
- A matriz deve ser quadrada, finita e não negativa. A entrada não é modificada.
- Com `separate_return=True`, o último nó é retorno fixo e não entra nas visitas.
  Templates já usam esse contrato.
- Tarefas usam a mesma função, mas ainda adaptam a coluna de retorno manualmente.
  O teste complementar confirmou equivalência entre essa adaptação e o novo
  parâmetro para 1, 6, 10, 11 e 12 paradas. Essa preparação pode ser simplificada
  na Etapa 2, preservando o prefixo executado.
- Planos avulsos continuam retornando à origem; `PlanInput` ainda não aceita
  endereço de retorno independente. Não foi acrescentada essa funcionalidade.
- Os testes existentes cobrem ordem manual de planos, revisões, confirmação,
  retorno distinto em templates, 12 paradas, tarefas e preservação operacional.
- Foram adicionados três testes unitários: comparação com busca exaustiva para
  matrizes assimétricas de zero a seis paradas, fronteira 10/11 e equivalência
  com a adaptação anterior de retorno. Mais um teste HTTP verifica ordem manual
  com 12 paradas e retorno distinto, sem solicitar matriz de otimização.

Não foi identificado defeito da extração nesses contratos. O sequenciador ainda
não valida capacidade, janelas ou restrições viárias de caminhões. Os endpoints
de planejamento já declaram `truck_restrictions_supported=False` e aviso de revisão.

## 4. Código morto, duplicações e manutenção

Inspeção AST dos imports e funções públicas de módulo, busca de consumidores,
inspeção manual dos domínios afetados e verificação adicional TypeScript:

| Achado | Evidência | Encaminhamento |
| --- | --- | --- |
| Quatro imports Python sem leitura local | `Trip` em `api/checklists.py`; `TripStatus` em `api/dashboard.py`; `Checklist` em `api/trips.py`; `status` em `services/trips.py` | Limpeza pontual futura; preservados para manter a baseline |
| Dois imports frontend sem uso | `CheckCircle2` e `useMemo` em `DashboardPage.tsx` | Verificação adicional `noUnusedLocals` falha; build padrão passa |
| Nenhuma função pública de módulo candidata sem referência pelo método utilizado | [analise-estatica.json](baseline-central-logistica-v2/analise-estatica.json) | Não comprova ausência de código morto em métodos, callbacks ou imports dinâmicos |
| APIs sem consumidor identificado no frontend | `GET /api/route-plans/providers`, `POST /api/route-plans/{plan_id}/matrix`, `GET /api/route-plans/{plan_id}/versions`, `GET /api/tracking/provider/vehicles` | Versões têm consumidor em testes. Verificar clientes externos antes de remover qualquer endpoint |
| Preparação de matriz de retorno ainda manual em tarefas | `services/task_routing.py` | Reutilizar o parâmetro comum na Etapa 2 |
| Provedor fixado como `osrm` no resultado de tarefa | `services/task_routing.py`, apesar do despacho configurável Geoapify/OSRM | Corrigir metadado ao evoluir o consumidor, com teste de regressão |
| Aviso de caminhões compartilhado a partir da camada API | `route_templates.py` importa `WARNING` de `api/route_plans.py` | Mover para domínio quando houver alteração desse contrato |
| Histórico de planejamento e auditoria não são uniformes | Planos têm `RoutePlanVersion`; mutações de templates não chamam `audit` nesse arquivo | Definir rastreabilidade das revisões manuais na Etapa 2 |

A inspeção não estabeleceu dependência declarada que pudesse ser removida com
segurança. Bibliotecas usadas por configuração, execução e validadores não podem
ser classificadas como inúteis somente pela ausência de import direto.

**Duplicações eliminadas nesta etapa:** nenhuma alteração adicional em produção.
A duplicação do solver já foi eliminada no commit inicial e foi revisada aqui.
**Código obsoleto removido:** nenhum. Não houve refatoração generalizada.

## 5. Rastreamento, concorrência e acessos

- `GET /api/tracking` chama `sync_latest`; a tela consulta a cada 30 segundos.
  Sem consulta não há coletor independente. O lifespan atual inicia somente o hub
  de tempo real, não um sincronizador Pósitron.
- `RLock` e `last_sync` são locais ao processo. Não impedem chamadas simultâneas
  entre workers. A unicidade `(vehicle_id, recorded_at)` protege duplicidade no
  banco, mas consulta seguida de inserção pode disputar o mesmo registro e lançar
  `IntegrityError`. É necessário tratamento idempotente entre processos.
- A persistência percorre posições fazendo consultas e flush por item; avaliar
  lote/upsert e volume real na Etapa 1. Não foi realizado benchmark de carga.
- Falha do provedor mantém posições anteriores; última consulta e horário do GPS
  são conceitos distintos. Não há diagnóstico persistido da última coleta global
  bem-sucedida nem política de retentativas em coletor independente.
- O hub atual grava versões na mesma transação das mutações; cada worker consulta
  versões quando tem clientes conectados. Reutilizá-lo, sem criar outro barramento.
- Há índices únicos parciais de viagem ativa por motorista e veículo, bloqueios
  `FOR UPDATE` na abertura e revisões otimistas em entregas, tarefas e planos.
  Os testes SQLite não demonstram todos os comportamentos concorrentes PostgreSQL.
- `require_admin` permite Gestor e Master; `require_operations` também permite
  Compras. Rastreamento atual usa operações. A futura central deve restringir seus
  novos dados a Gestor/Master, conforme o documento, sem ampliar Compras por herança.
- A autenticação REST verifica usuário e perfil atuais no banco. Gestão de contas
  exige Master. Não se deve enfraquecer essa regra para fazer testes antigos passar.

## 6. Banco e migrations em PostgreSQL isolado

Docker estava instalado, mas não iniciava: `Docker Desktop is unable to start`.
Nenhum serviço PostgreSQL local foi encontrado. Foi usado PostgreSQL portátil
**16.16**, baixado da [página de binários EDB](https://www.enterprisedb.com/download-postgresql-binaries),
com SHA-256 conferido contra o arquivo publicado pelo fornecedor:
`0e826c1a89861d42ebd2cbbb39a98a6ee500e5a4777851b28649351813a9dd96`.

O cluster temporário ficou em `%TEMP%\modial-central-v2-baseline`, escutando
somente `127.0.0.1:55439`, com usuário/senha exclusivos de teste. Foi encerrado ao
fim da validação. Nenhuma instalação de serviço, banco operacional ou credencial
real foi usada nessa validação.

Validações aprovadas:

1. Banco vazio: todas as revisions até `20261112_0023`; 25 tabelas incluindo
   `alembic_version`.
2. Novo `upgrade head` sem mudança indevida.
3. Downgrade controlado para `20261110_0022` no banco de teste, inclusão de uma
   tarefa de teste e upgrade preservando seu conteúdo.
4. Persistência de status `CANCELADA` após upgrade.
5. Downgrade recusado com tarefa cancelada, preservando dados e revision.

**Desvio de schema:** a comparação Alembic/metadata encontrou as tabelas
`distributions`, `distribution_versions`, `distribution_routes` e o índice
`ix_distribution_routes_distribution_id`, criados pela migration antiga `0012`,
sem modelos atuais. Não foi executada nenhuma remoção. Uma futura migration
autogerada deve ser revisada para não apagar dados legados.

**Limite histórico:** a migration inicial usa `Base.metadata.create_all` dos
modelos atuais. Portanto uma instalação nova não comprova a reconstrução fiel
de cada schema histórico. O upgrade da revision anterior foi validado; não foi
testado upgrade a partir de cópia de banco operacional antigo.

Alterações de banco do produto: **nenhuma migration nova, nenhum modelo alterado**.
Evidências e comando reproduzível:
[postgresql.json](baseline-central-logistica-v2/postgresql.json) e
[validar_postgresql.py](baseline-central-logistica-v2/validar_postgresql.py).

## 7. Resultados dos testes e build

| Verificação | Resultado |
| --- | --- |
| Suíte original completa backend, commit inicial | **225 passaram, 4 falharam**, 21 warnings, 505,63 s |
| Complementar: solver e novo contrato HTTP manual | **9 passaram**, 1 warning, 6,21 s; inclui os oito testes atuais do solver |
| Frontend `npm test` | **12 passaram**, zero falhas |
| Frontend `npm run build` | **Passou** (`tsc -b` e Vite) |
| PostgreSQL isolado: instalação e upgrade | **Passou**, com desvio legado documentado acima |
| `pip check` | **Passou**, sem requisitos quebrados |
| TypeScript adicional com `noUnusedLocals`/`noUnusedParameters` | **Falhou** pelos dois imports do dashboard |
| `git diff --check` | **Passou** |

As quatro falhas são anteriores a qualquer mudança deste diagnóstico, pois a
suíte foi iniciada no checkout do commit de referência. Também coincidem com as
falhas já registradas em `docs/tempo-real.md`:

- `test_master_full_panel_access_and_user_management`: `POST /api/users` com
  Gestor retorna 403, enquanto o teste espera 201.
- `test_purchasing_permissions`: mesmo conflito na criação da conta Compras.
- `test_role_changes_apply_to_existing_sessions`: mesmo conflito no preparo da conta.
- `test_purchasing_can_read_map_without_management_access`: mock de `geocode`
  aceita somente `address`; o consumidor chama com `fetch`, produzindo `TypeError`.

Os três primeiros testes contêm outras expectativas antigas de administração por
Gestor, além do ponto em que falham. Ajustar apenas o primeiro status não basta;
é necessário alinhar os cenários completos com as permissões atuais de Master.
Não foram alterados os testes antigos nem a autorização nesta etapa.

Avisos: depreciações de `BlockingPortal`/configuração Alembic; bundle JavaScript
de **521,52 kB** (153,22 kB gzip), acima do aviso de 500 kB do Vite. CSS de
60,58 kB (16,32 kB gzip). O aviso não impediu o build.

Os testes de backend incluem fluxos e integrações simuladas de viagens, checklist,
ocorrências, tarefas, coletas, manutenção, rotas, Sankhya e Pósitron. A suíte
completa usa SQLite porque `conftest.py` força essa URL; configurar uma variável
PostgreSQL externa não mudaria isso. A validação PostgreSQL descrita acima é uma
execução separada das migrations, não uma alegação de suíte completa em PostgreSQL.

## 8. Arquivos e baseline reproduzível

Modificados:

- `backend/tests/test_routing_optimizer.py`: três testes de contratos do solver.
- `backend/tests/test_route_templates.py`: um teste HTTP de rota manual.

Criados:

- Este relatório.
- `docs/baseline-central-logistica-v2/ambiente.json`: versões e identificação da base.
- `docs/baseline-central-logistica-v2/analise-estatica.json`: método e candidatos.
- `docs/baseline-central-logistica-v2/endpoints.json`: rotas e dependências de acesso.
- `docs/baseline-central-logistica-v2/postgresql.json`: resultados do banco isolado.
- `docs/baseline-central-logistica-v2/validar_postgresql.py`: reprodução da validação.
- `docs/baseline-central-logistica-v2/complementar.xml`: resultado JUnit complementar.
- `docs/baseline-central-logistica-v2/resultados.json`: resumo das execuções.

Removidos: nenhum arquivo versionado. Dependências e lockfiles não foram alterados.
Artefatos locais de testes/build não são alterações do produto. O diretório de
temporários da primeira suíte e logs de console foram preservados no diretório
temporário de diagnóstico, fora do versionamento.

Ambiente: Windows, Python 3.12.10, Node 24.19.0, npm 11.17.0. Dependências backend
reutilizadas da `.venv` local, sem instalar ou atualizar pacotes; `pip check` passou.
Dependências frontend instaladas com `npm ci --ignore-scripts --no-audit --no-fund`.
Versões resolvidas e hash do lockfile estão em `ambiente.json`.

Comandos de referência, executados no worktree:

```powershell
# Na pasta backend; $pythonTeste aponta para o Python da .venv existente.
& $pythonTeste -m pytest -q --basetemp=.pytest-tmp-central-v2-original
& $pythonTeste -m pytest tests/test_routing_optimizer.py tests/test_route_templates.py::test_manual_route_preserves_order_and_distinct_return_without_matrix -q --basetemp=.pytest-tmp-central-v2-complementar --junitxml=../docs/baseline-central-logistica-v2/complementar.xml

# Com o cluster temporário de teste em 127.0.0.1:55439, usuário baseline
# e senha exclusiva de teste definida no script:
$env:PYTHONPATH = (Get-Location).Path
& $pythonTeste ../docs/baseline-central-logistica-v2/validar_postgresql.py

# Na pasta frontend:
npm ci --ignore-scripts --no-audit --no-fund
npm test
npm run build
npx --no-install tsc -p tsconfig.app.json --noUnusedLocals --noUnusedParameters --incremental false
```

O comando da suíte original usou inicialmente `--basetemp=.pytest-baseline-v2`;
o exemplo acima usa o prefixo já ignorado pelo projeto. Uma execução futura da
suíte completa incluirá também os quatro testes adicionados, totalizando 233
casos, sem pressupor que as falhas antigas estejam resolvidas.

## 9. Riscos, pendências e próxima etapa

1. Corrigir os cenários antigos de autorização e o mock incompatível, mantendo
   as permissões atuais. Depois executar novamente a suíte completa para obter
   um gate verde. Esta baseline não foi declarada homologada.
2. Comparar as três alterações locais preservadas no worktree original com o
   planejamento de rastreamento; não sobrescrevê-las na Etapa 1.
3. Tratar as tabelas legadas como dados a preservar durante futuras migrations.
4. Na Etapa 1, implementar coleta independente, exclusão mútua entre processos,
   retentativas, idempotência e diagnóstico persistido; confirmar limites reais
   do fornecedor antes de configurar o intervalo. Não houve acesso ao fornecedor.
5. Reutilizar mapa, serviços operacionais e WebSocket; validar consultas agrupadas
   e acesso exclusivo Gestor/Master aos novos dados da central.
6. Planejar testes de concorrência reais em PostgreSQL e validação visual em
   desktop/mobile na implementação/homologação. Não foram realizados teste de
   carga, teste físico em celulares ou chamadas reais a integrações nesta etapa.

**Próxima ação recomendada:** revisar este relatório e resolver as pendências da
baseline. A implementação da Etapa 1 depende de aprovação expressa do usuário,
conforme a autorização inicial; nenhuma funcionalidade dessa etapa foi iniciada.
