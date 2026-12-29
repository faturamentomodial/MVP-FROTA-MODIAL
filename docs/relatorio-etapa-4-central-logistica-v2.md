# Etapa 4 — Auditoria Final e Homologação do MODIAL FROTAS V2

Data: 29/12/2026. Branch exclusiva de trabalho: `feature/central-logistica-v2`. Referência recebida: `c7f8e93fe614dca4a75f39f47a613db191bce50a`.

## Resumo executivo

Auditoria das Etapas 0–3 e de sua integração com as funcionalidades anteriores. Foram corrigidos problemas demonstráveis de consultas N+1, carregamento excessivo de planejamentos, validação de datas, tratamento de respostas Sankhya e encaminhamento de configuração pelos arquivos Compose. Regras financeiras, autorização, snapshots históricos e contratos dos endpoints foram preservados. Nenhuma dependência nova ou migration adicional foi necessária.

**Regressão backend aprovada: 322/322. Frontend: 19/19 e build aprovado.** A auditoria também corrigiu perda de precisão monetária na formatação da interface. Os procedimentos de publicação e consultas reais abaixo são preparação; não foram executados em produção.

## Versionamento e preservação

O diretório originalmente informado está na branch `etapa-0.1-baseline-tecnica`, com três alterações locais de rastreamento. Foi utilizado o worktree existente `MVP FROTA-central-logistica-v2`, inicialmente limpo, na branch autorizada. Nenhuma mudança foi aplicada ao checkout original.

| Etapa | Checkpoint local existente | Observação |
| --- | --- | --- |
| Referência main | `07b58c2` | Mesmo commit local recebido; sem fetch/push/merge nesta auditoria |
| 0 — arquitetura/baseline | `eec9977` | Refatoração da sequência e definição da evolução logística |
| 0.1 — saneamento | `0472527` | Checkpoint na branch separada de baseline; não integra a ancestralidade desta feature. As correções correspondentes estão incorporadas no trabalho posterior |
| 1 e implementação inicial de 2 | `b8e3ad4` | Commit conjunto já existente da Central e do roteirizador |
| 2 — revalidação | `4bf6542` | Checkpoint final do roteirizador |
| 3 — custos | `c7f8e93` | Checkpoint recebido, sem duplicação de commit |
| 4 — auditoria | Sem commit | Alterações aguardam aprovação explícita do solicitante |

O histórico local contém quatro commits à frente e zero atrás da `main`. A comparação é contra a referência **local**; não atesta o estado remoto atual. [Histórico completo](evidencias-etapa-4/commits.txt), [comparativo com main](evidencias-etapa-4/comparativo-main.txt), [integridade e preservação](evidencias-etapa-4/integridade.json).

O patch original de `tracking.py`, `test_tracking.py` e `rastreamento.md` mantém SHA-256 `76f2eb4ff6d12be7c3d09f42ef23bc04f88d664606a05457067d8ddb2a5d4547`, idêntico ao checkpoint de preservação anterior. Não houve commit, alteração de referências Git, push, merge, deploy ou acesso ao banco de produção nesta etapa.

## Funcionalidades entregues e auditadas

- **Central de Operações:** projeção dos cadastros, viagens e programação; posições GPS persistidas, qualidade/frescor do sinal, sincronização independente da tela, alertas e progresso; previsões identificadas como provenientes do planejamento, sem simular ETA a partir do GPS atual.
- **Roteirizador Inteligente:** importação Sankhya em lote, distinção por NUNOTA/empresa/série, endereços confirmados e cache, ordem manual ou otimizada, retorno distinto, peso/cubagem, capacidades, atendimento, janelas e restrições declaradas; confirmação e programação com revisão concorrente.
- **Controle de Custos:** orçamento original e previsão vigente, despesas e exclusão lógica, auditoria transacional, precisão Decimal, chaves de lançamento, comparação, filtros e indicadores. Combustível consumido permanece distinto de abastecimento; ausência de dados não vira custo zero.
- **Sistema anterior:** autenticação, perfis, usuários, motoristas, veículos/manutenção, viagens, entregas, coletas, tarefas, ocorrências, checklists, PDF, mapas, programação semanal e eventos de atualização continuam cobertos pela regressão existente.

## Problemas identificados e corrigidos

| Problema comprovado | Correção e benefício | Evidência |
| --- | --- | --- |
| Uma consulta de planejamento por viagem na listagem histórica | Busca de planos em lote por IDs da página; `trip_dict` reutiliza o mapa já carregado. Consultas unitárias continuam disponíveis nos endpoints de detalhe | 11 viagens: **16 → 6 consultas**, incluindo autenticação; mesma associação viagem/plano |
| Reconsulta de veículo para cada planejamento na lista do motorista | Seleção única de IDs/placas, sem materializar todos os objetos Vehicle | 11 planos: **4 consultas** totais na rodada focada; conteúdo/placa e isolamento mantidos |
| Programação semanal buscava plano e viagem por execução | Planos, motoristas, veículos e viagens em lotes; `raiseload` impede carregar notas sem necessidade; mesma projeção de status compartilhada | Novo teste com 11 execuções finalizadas exige **até 7 consultas** e verifica todos os resultados |
| Área de custos carregava todos os RoutePlan completos, mesmo com filtro de uma viagem | Consulta completa limitada às viagens selecionadas; opções de rota usam apenas ID/nome. Orçamentos também limitados aos planos relevantes | 1 viagem e 30 rascunhos com payload volumoso: **31 → 1 objetos RoutePlan completos**; todas as 31 opções permanecem disponíveis |
| `9999-12-31` causava OverflowError/500 em custos, Central e programação | `period_bounds` valida o limite e centraliza a conversão de datas inclusivas locais para intervalo UTC exclusivo | Três reproduções agora exigem 422; testes de meia-noite de São Paulo preservados |
| Sankhya aceitava metadata de colunas duplicadas e podia gerar KeyError/500 com identidade de nota ausente | Validação de coleção de linhas, unicidade de campos e identificação obrigatória; erro controlado 502 sem dados internos | Respostas simuladas inválidas, além da cobertura existente de ambiguidade e volumes |
| Limite de leitura Sankhya não rejeitava explicitamente JSON válido acima de 5 MB; token de tipo incorreto poderia causar TypeError | Rejeição do excesso antes do parse e exigência de token textual | Teste com JSON válido seguido de espaços acima do limite; validação estática do contrato de autenticação |
| Compose não encaminhava novos controles de coleta e campos opcionais de carga | Encaminhamento em ambos os arquivos de TRACKING_*, timeout e campos/unidades Sankhya. Strings vazias opcionais normalizadas para None | Teste verifica as dez variáveis em ambos os manifestos e configuração sem campos homologados |
| Cartões financeiros mantinham grid interno de duas colunas e o texto Indisponível ultrapassava o cartão | Corrigido display flex no seletor financeiro existente e quebra de texto/valor limitada à largura do cartão | Captura anterior evidencia o defeito; runner final verifica a largura da página em todas as capturas desktop/mobile |
| Interface convertia valores monetários para Number antes de formatar, perdendo centavos nos totais altos permitidos pelo orçamento | Formatador único `utils/currency.ts` usa BigInt para a parte inteira e mantém os centavos da string do backend. Não recalcula totais nem altera snapshots | Reprodução: `999999998000000001.01` era exibido como `999.999.998.000.000.000,00`; três testes novos cobrem centavos altos/negativos, zero e indisponibilidade |

As contagens são verificações de consultas/objetos, **não** benchmarks de latência ou medições de heap em produção. [Reprodução antes das correções](evidencias-etapa-4/antes.log), [JUnit inicial](evidencias-etapa-4/antes.xml), [rodada focada](evidencias-etapa-4/focado.log), [adicionais](evidencias-etapa-4/focado-adicional.log), [testes de regressão adicionados](../backend/tests/test_final_audit.py).

Na reprodução inicial houve **7 falhas e 3 aprovações**. O teste de payload excessivo foi aperfeiçoado depois para usar JSON válido acima do limite; a primeira versão já era rejeitada por ser JSON incompleto. Ele não é contabilizado como uma oitava falha originalmente reproduzida. Os testes iniciais de linhas malformadas e atomicidade já aprovados documentam proteções existentes.

## Código obsoleto, duplicações e arquitetura

Removidos os imports sem uso `Checklist` da API de viagens e `status` do serviço de viagens, além de imports de data/hora que deixaram de ser necessários nas APIs após centralizar o intervalo de período. Eliminadas três cópias da conversão de período, agora com validação única. Substituído o formatador monetário que usava Number; o componente de orçamento reexporta a função compartilhada para preservar seus consumidores. Não foram removidos arquivos, endpoints, componentes ou dependências sem substituição comprovada.

`route_planning.optimal_order` é uma reexportação consumida por APIs/testes legados; imports de `models/__init__.py` registram modelos e disponibilizam a interface pública. Não são código morto e foram mantidos. A inspeção das novas áreas confirmou consumidores de `FleetMap`, `InvoicePlanner`, `PlanningSummary`, `CostBudget`, Central e Custos. O mapa é compartilhado pela Central e rastreamento; os formulários de carga/orçamento também são reutilizados.

Mantidos um único sequenciador (`routing_optimizer`), uma fronteira de cálculo monetário (`costs`), classificação operacional compartilhada (`route_stops`), auditoria e transações existentes. As rotas de consulta individual e por lote de NF têm consumidores distintos; não foram eliminadas como suposta redundância. Nenhuma refatoração exclusivamente estética foi realizada.

A análise AST final cobre 142 arquivos Python, sem definições de topo duplicadas no mesmo módulo. TypeScript `noUnusedLocals/noUnusedParameters` passou. Isso não constitui prova de ausência de todo código inalcançável nem análise de vulnerabilidades de bibliotecas. Os manifests/lockfiles de dependências são iguais aos da main; nenhuma atualização ampla de bibliotecas foi misturada à auditoria.

## Desempenho, cache e concorrência

**Pósitron:** coletor no lifespan, lock local e advisory lock PostgreSQL, reserva compartilhada de intervalo entre requisições, token em memória, backoff e Retry-After, preservação de posições válidas quando o provedor falha, inserts em lotes e histórico auxiliar limitado a um veículo por tick. A Central lê posições locais e não chama o provedor. A tela legada de rastreamento e a consulta explícita de histórico ainda podem pedir sincronização; entram no controle compartilhado. TRACKING_SYNC_ENABLED desativa o coletor, não esses endpoints manuais.

**Sankhya:** consulta de até 100 números em lote, deduplicação, timeout e leitura limitada, sem escrita financeira/ERP. Cada lote ainda autentica; não foi criado cache de token sem contrato de expiração confirmado. A importação é uma ação administrativa explícita, sem polling. Evita-se cache de notas sem política de atualização de dados fiscais.

**Geoapify:** cache persistido de geocodificação positiva/negativa, confirmação manual e cooldown compartilhado; inclusão em lote reutiliza endereço repetido. Matriz e geometria são calculadas por ação explícita; confirmação/programação reaproveitam a matriz salva. Os testes validam fragmentação de matriz/rota, unidades e respostas inválidas. O limite de roteirização local ainda é por processo; múltiplos workers exigem dimensionamento de quota e não ganham um limitador global de todos os serviços só por usar cache de geocodificação.

**Banco:** revisados índices únicos de viagem ativa por veículo/motorista, `(vehicle_id, recorded_at)` de GPS, chave única de despesa `(trip_id, request_key)`, índice de despesa por viagem, unicidade de orçamento por plano e índices de programação por recurso/início. As disputas PostgreSQL comprovam unicidade/revisão, não apenas simulação SQLite. Não foi adicionado índice sem evidência de seletividade/carga. Filtros por data e vínculo `trip_id` em JSON continuam candidatos a análise de plano em volume real: não se alega certificação de desempenho em escala de produção.

**Frontend:** examinados cleanup de timers, ResizeObserver, mapa Leaflet e inscrições realtime, além de proteção contra respostas antigas nas listagens. O coletor não depende de aba aberta; o mapa é destruído no unmount. A Central mantém uma leitura periódica local e atualização por eventos. Não foi introduzido novo polling de provedor, nem alegada medição de vazamento por horas de sessão ou perfilamento de renderização em carga real.

## Segurança e integridade

| Controle | Validação |
| --- | --- |
| Autenticação e revogação | Usuário ativo e perfil são relidos do banco em cada requisição; regressão cobre rebaixamento/desativação de sessões já emitidas |
| Financeiro | Todos os endpoints de custos/orçamentos/auditoria dependem de ADMIN/MASTER. MOTORISTA/COMPRAS são negados no backend, inclusive consultas por ID |
| Propriedade de viagem | Novo teste tenta ler viagem/entrega e iniciar/finalizar entrega/viagem de outro motorista; seis ações devem retornar 403 |
| Entrada | Modelos Pydantic, limites, rejeição de campos desconhecidos nas entradas financeiras e valores monetários não finitos/negativos; revisão e chave de lançamento do servidor |
| ERP/SQL | Números limitados a dígitos; nomes de campos opcionais validados; nenhum SQL livre recebido do navegador |
| Auditoria atômica | Erro forçado ao gravar auditoria deve reverter a despesa junto; nenhuma linha parcial persiste |
| Concorrência | Quatro disputas reais PostgreSQL: criação/edição de orçamento, duplicidade de despesa e edição de despesa; uma gravação e um conflito por disputa, quatro logs no total |
| Precisão e histórico | Decimal/Numeric, snapshot original preservado, exclusão lógica e reserva da chave após exclusão; dump/restore verifica centavos, original e auditorias |
| Credenciais | Nenhum `.env` operacional rastreado; chaves continuam no backend, sem prefixo VITE_; testes usam credenciais fictícias e provedores simulados |
| Comprovantes | O módulo de custos armazena referência textual; não há upload/armazenamento novo nem execução/busca do endereço informado |

O escopo não é um pentest externo nem auditoria de todo o histórico Git em busca de segredos antigos. O segredo de produção, restrições de acesso ao banco e proteção dos backups devem ser conferidos pelo operador na publicação; seus valores não foram acessados ou registrados.

## Validação integrada e resultados

| Gate | Resultado |
| --- | --- |
| Baseline recebida | Backend 308/308; frontend 16/16, conforme Etapa 3 |
| Regressão final backend | **322/322**, zero falhas/erros/ignorados, **590,69 s**; [log](evidencias-etapa-4/backend-completo.log), [JUnit](evidencias-etapa-4/backend-completo.xml) |
| Rodada focada | 74/74, 102,23 s; [JUnit](evidencias-etapa-4/focado.xml) |
| Adicionais após configuração e fluxo integrado | 13/13, 11,08 s; [JUnit](evidencias-etapa-4/focado-adicional.xml) |
| Frontend | **19/19**, baseline 16 mais 3 novos; [log](evidencias-etapa-4/frontend.log) |
| Build frontend de produção | Aprovado, código 0; [log](evidencias-etapa-4/build.log), [saídas](evidencias-etapa-4/frontend-exit.json) |
| TypeScript imports/parâmetros sem uso | Aprovado, código 0; [log](evidencias-etapa-4/typescript-unused.log) |
| PostgreSQL 16.16 isolado | Todos os cenários concluídos; [resultado](evidencias-etapa-4/postgresql.json), [runner](evidencias-etapa-4/validar_postgresql.py), [log](evidencias-etapa-4/postgresql-run.log) |
| Chromium / interface | **15 verificações aprovadas** nos runners finais: 7 do roteirizador/Central e 8 de custos; zero exceções JavaScript, desktop 1440×1000 e mobile 390×844; [roteirizador](evidencias-etapa-4/ui-roteirizador/interface.json), [custos](evidencias-etapa-4/ui-custos-final/interface.json) |
| Preservação, sintaxe e comparação | Aprovados; [integridade](evidencias-etapa-4/integridade.json) |

Os 14 casos novos de `test_final_audit.py` se somam aos 308 existentes: não se somam rodadas focadas, cenários internos PostgreSQL e verificações de navegador para inflar o total pytest. Nenhum teste anterior foi removido/desabilitado.

O fluxo integrado novo percorre importação ERP simulada pela fronteira de query, cálculo e confirmação real, orçamento, atribuição ao motorista, checklist, saída, entrega, encerramento, despesa e comparação. Central e Custos precisam referenciar a mesma viagem/planejamento, com entrega concluída, previsão de R$ 120,00, realizado R$ 100,25 e diferença de −R$ 19,75. Não há segunda fonte operacional criada para atender ao teste.

O runner de regressão bloqueia DNS/conexões externas, permitindo apenas loopback: **zero tentativas externas**, [resultado](evidencias-etapa-4/rede.json). Houve uma falha de importação na preparação inicial do runner, antes da coleta de testes: corrigido seu sys.path; [registro](evidencias-etapa-4/runner-import-inicial.log). Ela não é um teste funcional reprovado nem integra o total final. Os runners de UI são adaptações dos das Etapas 2/3 para novos diretórios de evidência e bloqueio de toda requisição fora do servidor local. O fundo cartográfico fica sem tiles externos, mas marcadores/geometria e formulários reais permanecem exercitados.

O PostgreSQL usa cluster novo em `127.0.0.1:55445`, usuário fictício, bancos aleatórios e `finally` para encerramento. O schema anterior é criado com `git archive main backend` e Alembic do código antigo; não se finge atualização removendo tabelas criadas pelo metadata novo. Histórico de veículo, viagem, nota e plano é semeado antes da atualização. Foram verificados upgrade, compatibilidade de leitura pelo código antigo, schema atual, instalação limpa, ciclo de migrations até a revisão anterior e disputas concorrentes. `pg_dump --format=custom` e `pg_restore --exit-on-error` restauraram **89.868 bytes** em outro banco isolado; valores financeiros, snapshot e auditoria foram conferidos. O downgrade só foi testado após o backup, no ambiente descartável.

O build validado é `tsc -b && vite build`. Não foi construída/publicada uma imagem Docker nesta etapa. Persistem o aviso Vite de bundle acima de 500 kB e avisos de depreciação das bibliotecas; não houve erro de build. As duas remoções finais de imports sem uso foram verificadas por análise sintática, sem reiniciar a suíte completa já em execução por uma alteração sem efeito funcional.

A primeira rodada frontend aprovou os 16 testes anteriores e o build. A inspeção posterior identificou perda de precisão no formatador; [reprodução reprovada](evidencias-etapa-4/currency-antes.log). Após a correção, foram executados os 19 testes, build e TypeScript sem imports/parâmetros ociosos novamente. A repetição se justifica pela mudança funcional na apresentação financeira; a rodada anterior permanece em arquivos `*-primeira-rodada`. A UI de custos também foi repetida com o bundle novo e um orçamento alto real da API; o runner do roteirizador anterior permanece como evidência dos fluxos que não mudaram.

A inspeção da captura de precisão revelou overflow dos cartões no estado Indisponível: flex-direction estava aplicado em um elemento ainda display:grid. Após a correção CSS restrita aos cartões financeiros, foram repetidos somente o build e o runner de custos, agora com asserção de largura em cada captura. Os 19 testes unitários e a análise TypeScript foram reaproveitados, pois a última alteração foi exclusivamente de layout; suas saídas aprovadas estão preservadas. A captura anterior que revelou o defeito permanece em `evidencias-etapa-4/ui-custos/custos-precisao-desktop.png`; a captura final fica em `ui-custos-final`.

A verificação real de formulário lançou 999.999.999 horas × R$ 999.999.999,00, mais R$ 0,01 em outras despesas, limites aceitos pelo contrato atual. O backend preservou `999999998000000001.01` e a tela mostrou **R$ 999.999.998.000.000.001,01**, sem conversão para ponto flutuante do valor monetário. São dados artificiais para testar precisão, não parâmetros operacionais recomendados. [Captura](evidencias-etapa-4/ui-custos-final/custos-precisao-desktop.png).

[Resumo estruturado final](evidencias-etapa-4/resumo-validacao.json). Para reprodução, executar a partir dos diretórios indicados, usando a venv de testes já existente:

```powershell
# backend — execução sequencial em SQLite descartável, com bloqueio de rede externa
& $pythonTeste -u ../docs/evidencias-etapa-4/regressao_offline.py

# frontend
npm test
npm run build
& .\node_modules\.bin\tsc.cmd --noEmit --project tsconfig.app.json --noUnusedLocals --noUnusedParameters

# raiz do worktree — somente ambientes locais descartáveis
& $pythonTeste docs/evidencias-etapa-4/validar_postgresql.py
& $pythonTeste docs/evidencias-etapa-4/validar_interface_roteirizador.py
& $pythonTeste docs/evidencias-etapa-4/validar_interface_custos.py
& $pythonTeste docs/evidencias-etapa-4/verificar_integridade.py
```

Não há motivo para repetir gates aprovados sem alteração relevante. Os runners PostgreSQL/UI requerem os binários locais PostgreSQL/Chromium utilizados e pacotes de desenvolvimento já presentes; isso não adiciona dependências ao produto. `consolidar_resultados.py` verifica os artefatos/saídas gravados durante esta execução; não substitui a execução dos gates nem serve sozinho para reproduzi-los.

## Evidências visuais

Capturas novas, com identificação de ambiente de teste; foram inspecionados o formulário do roteirizador em desktop e custos em mobile. Tabelas mantêm rolagem horizontal interna; a página não transborda horizontalmente. Emulação Chromium não certifica todos os aparelhos/navegadores.

![Roteirizador — desktop](evidencias-etapa-4/ui-roteirizador/roteirizador-desktop.png)

![Central integrada ao planejamento](evidencias-etapa-4/ui-roteirizador/central-planejamento.png)

![Custos — mobile](evidencias-etapa-4/ui-custos-final/custos-mobile.png)

Outras capturas: [roteirizador mobile](evidencias-etapa-4/ui-roteirizador/roteirizador-mobile.png), [cadastro de capacidade](evidencias-etapa-4/ui-roteirizador/cadastro-capacidade.png), [orçamento desktop](evidencias-etapa-4/ui-custos-final/orcamento-desktop.png), [custos desktop](evidencias-etapa-4/ui-custos-final/custos-desktop.png).

A [Central mobile aprovada na Etapa 1](evidencias-etapa-1/central-mobile.png) permanece como evidência anterior de responsividade desse módulo; sua interface não foi modificada nesta auditoria. A verificação atual da Central foi em desktop, integrada ao roteirizador e ao acesso a custos.

## Homologação controlada das integrações reais — somente após autorização

**Pendências preservadas:** homologação real da Pósitron; confirmação documental dos limites contratuais de consultas; campos/unidades de peso e cubagem do tenant Sankhya. Nenhuma dessas pendências foi tratada como aprovada por testes simulados.

1. Solicitar autorização específica para provedor, ambiente, conta, registros/amostras e teto HTTP. Confirmar contrato antes de habilitar polling. Registrar responsável e horário da janela. Obter credenciais por canal seguro, nunca pelo relatório/Git.
2. Manter coletor desativado, navegador operacional fechado e nenhum outro worker consultando o provedor. Desativar só o coletor não impede endpoints manuais de rastreamento. Usar execução isolada com contador antes de **cada** envio HTTP, incluindo autenticação e retentativas; interromper ao atingir o teto e em 401/429/5xx. Não manter UI que atualiza automaticamente aberta.
3. **Pósitron, primeira janela:** teto de **3 chamadas HTTP no total**: autenticação; `GET /api/v1/vehicle/list`; `GET /api/v1/position/latest?withAddress=true`. Conferir um veículo previamente escolhido: idVehicle/placa, coordenadas, fuso/timestamp, velocidade/unidade, indicador GPS/estimativa e idade do sinal. Se não houver posição, registrar inconclusivo. Não fazer histórico automaticamente. Um `POST /api/v1/position/history` de um único idVehicle/período limitado só entra em uma janela adicional autorizada, com teto próprio incluindo eventual autenticação.
4. A integração existente pode autenticar/repetir após 401; o contador da homologação deve impedir exceder o teto. Um erro não autoriza aumentar consultas. Não registrar tokens, payloads brutos com dados pessoais ou URLs contendo segredo; guardar evidência sanitizada dos campos/unidades e contagem.
5. **Sankhya:** confirmar administrativamente os nomes de campo de cabeçalho e unidades, distinguindo peso físico de peso cubado. Autorizar uma NF conhecida (ou no máximo duas no mesmo lote para avaliar ambiguidade). Primeira janela: **2 chamadas HTTP no total**, uma autenticação e uma query de leitura do lote via endpoint existente. A query deve restringir `CAB.NUMNOTA IN (<números autorizados>) AND CAB.TIPMOV = 'V'` e selecionar identidade/endereço/QTDVOL; campos de peso/cubagem só depois de confirmados. Sem varredura de tabelas, descoberta ampla de metadata ou escrita no ERP.
6. Conferir NUNOTA, empresa/série, destino de entrega, volumes inteiros e referência física da nota. Validar as unidades de peso/cubagem com documentação do tenant e um exemplo conhecido; não inferir unidade pela magnitude. Configurar SANKHYA_*_FIELD/UNIT somente com confirmação. Valores desconhecidos continuam null; a interface permite complemento manual identificado.
7. **Geoapify:** não há chamada real autorizada nesta etapa. Se necessário homologar credenciais/percurso, janela própria com um endereço confirmado, uma matriz de rota mínima e uma geometria — teto inicial 3 chamadas, sem lote grande, reenvio automático ou cache invalidado indiscriminadamente. Consumo contratual por célula/crédito deve ser aprovado, além da contagem HTTP.
8. Após a janela, desabilitar credenciais temporárias/coletor de homologação e registrar aprovação ou inconclusão. Só planejar polling contínuo depois de confirmar quota por segundo/dia/mês, endpoints e escopo da conta.

Dimensionamento: intervalo padrão de 60 s representa até 1.440 ticks/dia. Com um histórico auxiliar a cada tick, podem ser até 2.880 consultas de dados/dia, além de autenticações, retentativas e ações manuais. Isso é uma estimativa de teto do fluxo normal, **não** um limite contratual conhecido ou garantia de teto diário. Geoapify com 100 paradas distintas pode fragmentar uma matriz de 102 nós em 16 chamadas e geometria em 6; a cobrança por células/créditos é independente. A configuração default não deve ser liberada sem essa conferência.

## Plano de publicação — preparado, não executado

1. Após aprovação da auditoria e homologações externas necessárias, registrar o commit final local e pedir autorização distinta para push/merge/publicação. Rever o diff exato aprovado e fixar SHA/digest da imagem e da imagem anterior. Não publicar branch flutuante nem usar apenas uma tag mutável como referência de rollback.
2. Em ambiente de homologação autorizado, construir a imagem do Dockerfile, validar o manifesto com variáveis efetivas sem expor segredos e iniciar com integrações desativadas. O Dockerfile executa Alembic antes do Uvicorn; definir um único executor de migrations e evitar corrida entre réplicas durante a janela.
3. Conferir usuários/perfis, acesso financeiro, configuração de banco/HTTPS/origens, espaço livre, versão PostgreSQL, volume persistente, rotação de logs e capacidade de restauração. Os exemplos do repositório não são credenciais de produção.
4. Abrir janela de manutenção; suspender tráfego e gravações, desligar coletores de todas as réplicas e drenar operações em curso. Tirar backup consistente antes de migrations. Registrar versão Alembic, contagens relevantes e instante do corte. Só prosseguir com cópia recuperável.
5. Aplicar a sequência abaixo e levantar uma instância candidata com integrações ainda desligadas. Executar o checklist pós-deploy. Habilitar tráfego/coletores gradualmente somente após aceite e quota configurada. Registrar comparação dos indicadores e novos erros antes/depois.

### Backup

Backup lógico PostgreSQL em formato custom (`pg_dump --format=custom`), com acesso mínimo via credencial protegida/pgpass; nunca incluir senha na linha de comando/log. Preservar referência do servidor/banco, revisão de schema, versão do cliente e digest da imagem. Capturar separadamente roles/grants necessários, configuração, volumes/arquivos realmente utilizados e referências de comprovantes. O módulo de custos atual não possui binários novos de comprovantes para copiar.

Armazenar o artefato cifrado, com acesso restrito e retenção definida pelo responsável, fora do volume que pode ser perdido; registrar checksum. Restaurar primeiro em banco novo, usando `pg_restore --exit-on-error`, e conferir usuários, motoristas, veículos, viagens, notas, planos, despesas, original dos orçamentos e auditorias. O teste local desta etapa comprova o procedimento lógico, não o backup real, tempo de restauração, permissões e RPO/RTO do ambiente de produção. Esses parâmetros devem ser definidos e ensaiados antes da publicação.

### Sequência de migrations

| Ordem | Revisão | Efeito |
| --- | --- | --- |
| Estado anterior da main | `20261112_0023` | Schema anterior à evolução V2 |
| 1 | `20261228_0024` | tracking_sync_state e estado compartilhado de coleta |
| 2 | `20261228_0025` | Capacidade, cubagem, consumo e restrições opcionais de veículo; sem inventar dados antigos |
| 3 | `20261229_0026` | cost_budgets, trip_expenses, constraints e índice por viagem |

Executar `alembic current`, conferir estado esperado e `alembic upgrade head` no executor único; confirmar a revisão `20261229_0026`. Instalação limpa aplica toda a cadeia. Nenhuma migration desta auditoria foi adicionada e nenhum downgrade foi executado em ambiente operacional.

### Variáveis de ambiente

| Grupo | Variáveis e orientação |
| --- | --- |
| Execução | ENVIRONMENT=production, DATABASE_URL, SECRET_KEY forte exclusivo, CORS_ORIGINS restrito, FRONTEND_DIST configurado pela imagem |
| Oracle/Compose | APP_IMAGE fixada, POSTGRES_PASSWORD protegido, HTTPS_DOMAIN correto; revalidar configuração do proxy/encaminhamento de IP na topologia real |
| Pósitron | POSITRON_LOGIN/PASSWORD; TRACKING_SYNC_ENABLED=false até aceite; TRACKING_POLL_SECONDS, TRACKING_REQUEST_INTERVAL_SECONDS, TRACKING_STALE_SECONDS, TRACKING_RETRY_MAX_SECONDS conforme contrato |
| Sankhya | SANKHYA_BASE_URL, CLIENT_ID, CLIENT_SECRET, TOKEN, TIMEOUT_SECONDS; WEIGHT_FIELD/UNIT e VOLUME_FIELD/UNIT opcionais e vazios até homologação |
| Roteamento | GEOAPIFY_API_KEY somente backend; ROUTES_GEOCODER_PROVIDER/ROUTER_PROVIDER e URLs legadas quando aplicáveis; TIMEOUT_SECONDS e MIN_INTERVAL_SECONDS |
| Geocodificação | GEOCODING_PRIMARY_ENABLED, REQUIRE_NEIGHBORHOOD_MATCH, CONFLICT_METERS, CACHE_SECONDS, FAILURE_CACHE_SECONDS: conferir defaults e encaminhar explicitamente em override se houver ajuste operacional |

Ambos os Compose passam a encaminhar os dez parâmetros operacionais descritos na correção. Campos opcionais vazios são aceitos como não configurados; valores não vazios inválidos continuam rejeitados. Ajustes de geocoding além dos defaults ainda dependem de override de ambiente do serviço; o `.env` de interpolação Compose não é, por si só, um env_file injetado no container.

### Checklist pós-deploy

- `/health`, carregamento SPA/deep link, login e rejeição de usuário desativado; observar também conexão com banco, pois `/health` é liveness e não testa o PostgreSQL.
- Revisão Alembic correta e preservação de amostra histórica antes/depois; cadastros, PDFs, checklists, coletas/tarefas e viagens existentes acessíveis nos perfis corretos.
- ADMIN/MASTER acessam custos; MOTORISTA/COMPRAS não acessam endpoints financeiros; motorista não acessa viagem de outro motorista. Usar contas de homologação autorizadas.
- Planejamento com carga conhecida, vínculo correto na Central e orçamento disponível; desconhecidos permanecem explicitamente desconhecidos. Não recalcular rota real só para testar a página.
- Verificar revisão/409, auditoria de alteração autorizada, consistência do orçamento original e indicadores. Não gerar despesas fictícias no histórico real; usar base de homologação para operações de teste.
- Após autorização de integrações, registrar último sucesso/frescor GPS, respeito a backoff e quota, uma instância efetiva de coleta por integração e ausência de erros repetitivos.
- Liberar janela somente se backup/rollback estiverem disponíveis e os critérios de aceite acordados forem cumpridos.

### Rollback

1. Interromper novas gravações/tráfego e coletores; preservar logs e um novo backup do estado posterior para recuperação/conciliação. Definir o instante e a razão da reversão.
2. Preferir rollback **da aplicação** para o digest anterior, conservando schema aditivo e dados novos. A leitura do histórico pela aplicação anterior foi ensaiada no cluster isolado; ainda é necessário smoke test da imagem anterior na topologia real. Não executar downgrade automático ao trocar a imagem.
3. Se for indispensável restaurar o banco, restaurar backup pré-publicação em **banco novo**, validar integralmente e então redirecionar o serviço. Manter o banco posterior preservado e reconciliar gravações posteriores ao corte; restaurar backup antigo pode perder essas gravações.
4. Não executar `alembic downgrade 20261112_0023` em operação como atalho: remove tabelas financeiras, estado da coleta e colunas novas. O roundtrip testado é uma prova em banco descartável e não uma estratégia de preservação do histórico financeiro.
5. Conferir o checklist de acesso/histórico, registrar incidente e manter integrações desligadas até nova autorização. Reabrir operação só depois do aceite do responsável.

### Monitoramento

Usar métricas/logs operacionais existentes sem segredos: 5xx/latência e volume por endpoint, pool/conexões/locks, 409 esperados versus recorrência anormal, consumo de memória, volume de períodos consultados e crescimento de GPS/auditoria. Acompanhar `last_attempt_at`, `last_success_at`, `next_attempt_at`, failures e qualidade GPS; alertar após três ciclos sem sucesso conforme intervalo configurado e contexto da frota.

Controlar 401/429/503 de provedores e quota por conta, cache hit/miss e volume de células Geoapify. Conferir alterações de perfis, orçamento e despesas por audit log, preservando acesso financeiro. O relatório prepara os indicadores; não afirma instalação de um novo sistema de alertas/telemetria nem política de retenção/arquivamento de GPS em produção.

## Riscos, pendências e parecer técnico

Permanecem impeditivas para atestar as integrações reais a homologação Pósitron, confirmação contratual de quota e validação Sankhya de campos/unidades. Também não foram ensaiados imagem Docker, backup real, tráfego/carga representativa, RPO/RTO e todos os navegadores. A suíte funcional principal utiliza SQLite, complementada por migrations, concorrência e restauração em PostgreSQL real isolado; não representa 322 testes funcionais todos executados em PostgreSQL.

Custos continuam parciais e dependem de lançamentos e apuração do consumo pelo gestor; referências de comprovante não garantem existência do arquivo. A janela financeira sem período pode carregar todas as viagens/despesas, e a lista de opções de rota continua com todos os nomes: grandes volumes exigem medição antes de prometer escala ilimitada. O otimizador só comprova ótimo no domínio exato descrito; em rotas grandes, usa heurística limitada e mantém avisos de restrições viárias/rodízio não verificadas pelo provedor.

**Parecer técnico final: favorável à homologação técnica local da Etapa 4 no escopo testado; prontidão para produção condicionada às homologações reais e verificações operacionais acima.** Backend 322/322, frontend 19/19, build, migrações, atualização do schema real da main, concorrência financeira, backup/restauração e interface aprovados. Não há aprovação irrestrita de produção ou dos provedores reais. Nenhuma falha aplicável foi aceita como exceção nem teste desabilitado para obter aprovação.

**Aguardar aprovação explícita do solicitante antes do commit final da auditoria.** Push, merge, deploy e consultas reais permanecem sem autorização. O trabalho está disponível no worktree da branch autorizada para revisão, sem publicação.
