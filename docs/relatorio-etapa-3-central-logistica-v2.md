# Etapa 3 — Controle de Custos por Viagem

Data: 29/12/2026. Projeto MODIAL FROTAS. Branch exclusiva: `feature/central-logistica-v2`, referência `4bf65421af3f0feb37212845cd15c59617124cc1`.

## Escopo e resultado

Área **Controle de Custos**, acessível pelo menu administrativo, pelos detalhes da viagem, pelo planejamento e pela Central de Operações. Permite registrar orçamento, revisar valores com justificativa, lançar/editar/excluir despesas realizadas e consultar indicadores e auditoria. Mantidos o roteirizador, as viagens, os cadastros, as permissões e as integrações das etapas anteriores.

Trabalho realizado no worktree `MVP FROTA-central-logistica-v2`. O checkout inicialmente informado está em outra branch e contém alterações preexistentes de rastreamento; ele não foi editado. Nenhum commit, push, merge ou deploy foi realizado. Nenhum banco de produção foi acessado. Nenhuma movimentação financeira foi enviada ao Sankhya. A Etapa 4 não foi iniciada.

## Funcionalidades

- Orçamento durante o planejamento: distância do resultado do roteirizador, consumo do veículo, preço por litro informado administrativamente, pedágios, quantidade/valor de horas extras, quantidade/valor de ajudantes, estacionamentos e outras despesas identificadas pela justificativa.
- Distância e consumo são preenchidos com os dados existentes. Alterações manuais ficam no snapshot, com fonte, revisão do planejamento e justificativa. O snapshot original permanece imutável pela API; a previsão vigente pode ser revisada com auditoria.
- Despesas por viagem nas categorias combustível consumido, pedágio, horas extras, ajudantes, estacionamento, alimentação e outras. Abastecimentos possuem categoria própria, excluída dos custos de consumo.
- Registro de valor, observação/critério de apuração, referência do comprovante, autor e data/hora. A tela mostra a identidade pelo ID do usuário autenticado; a autoria não vem do navegador.
- Criação, edição e exclusão auditadas na mesma transação da despesa. Exclusão lógica preserva o registro e o histórico anterior/posterior. A chave de lançamento continua reservada depois da exclusão.
- Indicadores previstos/realizados, diferença em reais e percentual, custo por km, custo por entrega concluída, categorias e histórico de viagens/despesas. O realizado é explicitamente parcial; ausência de lançamento não representa custo zero.
- Filtros por período de saída da viagem, veículo, motorista, planejamento/rota e categoria; acesso direto por ID da viagem. Filtros não criam novas cópias dos dados operacionais.
- Planejamento sem viagem e com orçamento passa a ser arquivado ao ser excluído, preservando a referência financeira. A proteção abrange também a exclusão de rota/programação semanal, que remove execuções ainda não iniciadas. Planejamentos sem orçamento mantêm o comportamento anterior. Orçamento de planejamento arquivado continua consultável e protegido contra edição.

## Arquitetura e reutilização

`app/services/costs.py` concentra cálculo do orçamento, comparação e agregações financeiras. A API valida entradas, aplica autorização, controla transações/revisões, seleciona dados e serializa resultados. O frontend apresenta os números fornecidos pelo backend; não calcula totais, litros, diferenças, percentuais ou custos unitários. `Number` no frontend é usado somente na formatação visual.

`cost_budgets` possui um registro por planejamento, com snapshots JSON `original` e `current`, autor, timestamps e revisão. Os decimais dos snapshots são strings para não passar por ponto flutuante JSON. `trip_expenses` referencia a viagem e usa `Numeric(14,2)`, categoria, chave única por viagem, revisão, autor, timestamps e exclusão lógica. A migration é `20261229_0026`, descendente de `20261228_0025`.

São reutilizados `RoutePlan.data.result.distance`, `Vehicle.average_km_l`, a associação existente `RoutePlan.data.trip_id`, `Trip.km_percorrido`, `TripInvoice.status`, a classificação `invoice_kind` compartilhada com a Central e o fuso `LOCAL` da programação, os cadastros de veículo/motorista, `AuditLog`/`audit`, `require_admin` (ADMIN/MASTER), `get_db`, o cliente `api`, `Button`, `Alert`, `Modal`, o layout e as classes visuais existentes. Não existe nova integração externa de preços ou pedágios.

O vínculo viagem/planejamento permanece único no fluxo já existente; nenhum segundo cadastro de viagem, veículo, motorista, quilometragem realizada ou entrega foi criado. O snapshot financeiro é uma preservação histórica intencional, não uma nova fonte operacional.

## Regras de cálculo

Todos os valores monetários são calculados com `Decimal`; arredondamento `ROUND_HALF_UP` para centavos por categoria e por indicador. Quantidades, distância, consumo e preço por litro aceitam até quatro casas decimais; despesas efetivas exigem no máximo duas. Valores negativos, não finitos, excesso de precisão, campos desconhecidos e limites excedidos são rejeitados pelo contrato.

| Resultado | Regra |
| --- | --- |
| Litros previstos | Distância prevista em km ÷ consumo médio em km/l, sem arredondamento intermediário para centavos |
| Combustível previsto | Litros previstos × preço por litro; categoria arredondada para centavos |
| Horas extras previstas | Quantidade de horas × valor por hora |
| Ajudantes previstos | Quantidade × valor por ajudante |
| Total previsto | Soma das categorias monetárias arredondadas |
| Subtotal conhecido | Soma apenas das categorias disponíveis; não é apresentado como total completo |
| Realizado | Soma das despesas não excluídas, exceto abastecimento; `null` se não houver despesas de custo registradas |
| Diferença | Realizado − previsão vigente, somente quando ambos são conhecidos |
| Variação percentual | Diferença ÷ previsão × 100; indisponível se previsão for zero ou desconhecida |
| Custo por km | Realizado ÷ `Trip.km_percorrido`; indisponível se distância ausente ou zero |
| Custo por entrega | Realizado ÷ número de entregas `ENTREGUE`, excluindo coletas e paradas pela classificação operacional compartilhada; indisponível se não houver entrega concluída |

Distância/consumo/preço ausentes deixam o combustível e o total previsto indisponíveis; as demais categorias continuam visíveis no subtotal. Consumo zero nunca causa divisão por zero. Zero explicitamente registrado é distinto de falta de lançamento.

Nos indicadores do período, diferenças e percentuais usam apenas pares de viagens com previsão e realizado conhecidos. O total previsto pode incluir outras viagens orçadas, e o total realizado pode incluir viagens sem orçamento; por isso a tela informa o número de viagens comparáveis. As médias por km/entrega são ponderadas pelos denominadores, não médias simples das razões individuais. O custo médio por km inclui no numerador apenas viagens com distância conhecida, evitando dividir despesas de viagens sem odômetro pelos quilômetros das demais.

O filtro de categoria aplica o mesmo recorte aos valores previstos e realizados. Alimentação não integra a previsão desta etapa; sua comparação isolada fica indisponível. O período usa a saída da viagem, com limites de data no mesmo fuso `LOCAL` da Central (São Paulo), convertidos para UTC antes da consulta, e não a data do lançamento. Não há rateio entre períodos de uma mesma viagem.

**Combustível realizado:** o gestor lança o custo efetivamente consumido e informa o critério de apuração nas observações, por exemplo medição do tanque. O sistema não presume consumo igual ao volume abastecido nem transforma automaticamente comprovantes de abastecimento em consumo. A categoria ABASTECIMENTO registra desembolso separado e aparece em indicador próprio. Não se exige que uma estimativa baseada no consumo médio seja tratada como medição real.

Não são considerados depreciação, seguros, salários fixos ou custos patrimoniais.

## Segurança, concorrência e histórico

Todos os endpoints financeiros, inclusive consultas e auditoria, dependem de ADMIN/MASTER. MOTORISTA e COMPRAS recebem 403, inclusive quando um token já emitido passa a ter outro perfil no banco; chamadas sem autenticação recebem 401. Os atalhos financeiros não são oferecidos ao perfil Compras nos detalhes de viagem.

Orçamentos e despesas usam atualização condicional por revisão. A primeira revisão persistida do orçamento é 1; a revisão 0 representa ausência de orçamento. Isso impede que duas criações concorrentes sejam confundidas com criação seguida de ajuste. O orçamento também reivindica a revisão de origem do planejamento na transação, impedindo snapshot concorrente com edição da rota.

A chave de lançamento, criada uma vez por formulário, possui restrição única `(trip_id, request_key)`. Reenvio da mesma operação, inclusive simultâneo, recebe 409. Uma operação financeira distinta pode ter o mesmo valor e categoria: não se bloqueiam despesas legítimas iguais apenas pelo conteúdo. A chave original permanece imutável na edição.

Conflitos de revisão e duplicidade não produzem auditoria falsa ou gravação parcial. O orçamento original não é atualizado ao alterar consumo cadastral, combustível, rota ou previsão vigente. As exclusões de despesas são lógicas. O usuário deve atualizar os dados depois de receber conflito para revisar o estado mais recente.

## Consultas e duplicações

A consulta administrativa carrega viagens com veículo e motorista via `joinedload`, notas via `selectinload`, e despesas/orçamentos em lotes. As despesas são agrupadas em memória a partir da consulta única do conjunto. As opções de veículo/motorista da tela reaproveitam os registros carregados e as rotas reaproveitam os planejamentos; não há chamadas adicionais por linha.

O teste de contagem compara uma viagem com onze viagens e exige a mesma quantidade de consultas, cobrindo o risco de N+1. Ao salvar orçamento, a resposta reutiliza o registro, o planejamento e os defaults já carregados, eliminando a releitura inicialmente presente. Não há chamada Sankhya/Pósitron ou roteirização adicional no módulo financeiro.

A classificação operacional de notas foi extraída da Central para `route_stops.invoice_kind` e reutilizada no denominador de entregas. Foram mantidos um único componente de orçamento no planejamento e na área de custos, um único serviço de cálculo e o serviço compartilhado de auditoria. Não foram removidos componentes ou funções preexistentes sem substituição comprovada. Nenhum arquivo preexistente foi removido. As novas rotas e funções de produção têm consumidores na interface ou nos fluxos compartilhados.

## Arquivos

Criados:

- `backend/app/models/costs.py`: orçamento e despesas persistidas.
- `backend/app/services/costs.py`: regras financeiras e agregações.
- `backend/app/api/costs.py`: consultas, orçamento, CRUD de despesas e auditorias.
- `backend/migrations/versions/20261229_0026_trip_costs.py`: schema aditivo e downgrade.
- `backend/tests/test_costs.py`: cobertura dos riscos financeiros e integrações.
- `frontend/src/components/CostBudget.tsx`: orçamento reutilizável.
- `frontend/src/pages/admin/CostsPage.tsx` e `costs.css`: administração, filtros, despesas, indicadores e histórico.
- Este relatório e `docs/evidencias-etapa-3/`: scripts reproduzíveis, logs, JUnit, resultados JSON e capturas.

Modificados:

- `backend/app/models/__init__.py` e `backend/app/api/router.py`: registro do modelo e da API.
- `backend/app/api/route_plans.py`: preservação de planejamento excluído que possui orçamento.
- `backend/app/api/route_templates.py`: mesma preservação ao remover execuções da programação semanal, consultando a regra compartilhada `has_budget`.
- `backend/app/services/route_stops.py` e `operations.py`: classificação operacional compartilhada entre a Central e o custo por entrega.
- `frontend/src/App.tsx` e `layouts/AdminLayout.tsx`: rota e navegação.
- `frontend/src/pages/admin/RoutesPage.tsx`, `TripDetailPage.tsx` e `OperationsPage.tsx`: integração nos fluxos existentes.

Removidos: nenhum arquivo. Não houve alteração de dependências nem reconstrução de containers.

Inventário completo, incluindo evidências geradas: [arquivos criados, modificados e removidos](evidencias-etapa-3/arquivos.json).

## Validação

| Gate | Resultado e evidência |
| --- | --- |
| Backend completo | **308/308 aprovados**, zero falhas, erros ou ignorados, 526,65 s; [JUnit](evidencias-etapa-3/backend-completo.xml), [log](evidencias-etapa-3/backend-completo.log) |
| Focado final: custos, Central e programação | **58/58 aprovados**, 56,90 s; [JUnit](evidencias-etapa-3/focado.xml), [log](evidencias-etapa-3/focado.log) |
| Frontend completo | **16/16 aprovados**, zero falhas/ignorados; [log](evidencias-etapa-3/frontend.log) |
| Build de produção | **Aprovado**, `tsc -b && vite build`; [log](evidencias-etapa-3/build.log) |
| PostgreSQL 16.16 isolado | **Aprovado**: instalação limpa, upgrade com dados, ida/volta, quatro disputas concorrentes, precisão e auditoria; cluster encerrado; [resultado](evidencias-etapa-3/postgresql.json), [script](evidencias-etapa-3/validar_postgresql.py) |
| Interface Chromium | **Sete verificações aprovadas**, desktop/mobile, sem overflow horizontal ou exceções JavaScript; [resultado](evidencias-etapa-3/interface.json), [script](evidencias-etapa-3/validar_interface.py) |
| Preservação | Feature e main nos commits originais; patch do checkout original com hash idêntico; [evidência](evidencias-etapa-3/preservacao.json) |
| Integridade do diff | `git diff --check` aprovado |

A rodada focada reúne os 23 casos novos de custos e os casos preexistentes da Central e da programação. A regressão completa confirmou 308 casos únicos: baseline de 285 mais 23 novos, executados sobre a árvore final do backend. As sete verificações de navegador e os cenários PostgreSQL são evidências complementares, não somados aos casos pytest ou aos 16 testes frontend. [Resumo estruturado dos resultados](evidencias-etapa-3/resumo-validacao.json).

Os 23 casos novos cobrem orçamento e defaults, precisão e arredondamento, despesas e comprovante referenciado, alteração/exclusão/auditoria, duplicidade, revisão obsoleta, permissões de todos os endpoints, acesso MASTER, combustível versus abastecimento, comparação, filtros, datas inválidas, ausência de dados, divisões por zero, zero explícito, histórico original, quantidade de consultas, preservação após exclusão do planejamento ou programação semanal, exclusão de coletas do denominador de entregas e período na meia-noite de São Paulo. Nenhum teste da baseline foi removido ou desabilitado.

O script PostgreSQL cria cluster exclusivo em `127.0.0.1:55444`, dois bancos aleatórios e encerra o servidor no `finally`. Valida upgrade de schema anterior com dados, colunas versus metadata, instalação limpa, ida/volta preservando dados anteriores, precisão e auditoria atômica e quatro disputas simultâneas usando sessões independentes e os handlers reais. Em cada disputa deve haver exatamente um sucesso e um 409. O downgrade da nova migration remove as tabelas financeiras e só foi executado no cluster descartável; não é mecanismo para preservar custos em rollback operacional.

O navegador usa SQLite novo, credenciais fictícias, coletor desativado e integrações sem credenciais, com servidor em `127.0.0.1:18084`. Foram exercitados formulários e API reais, desktop 1440×1000 e mobile 390×844. As capturas são explicitamente identificadas como dados de teste. Não se usou banco operacional para montar as telas.

Durante o desenvolvimento, a primeira versão do build detectou incompatibilidade de tipo na chave UUID do formulário; corrigida com tipo string e montagem explícita dos campos editáveis. A validação de instalação identificou que a migration histórica inicial cria o metadata atual: a nova migration passou a reconhecer tabelas já criadas em instalação vazia, seguindo o padrão existente. O cenário de atualização remove as tabelas antecipadas somente no cluster de teste para reproduzir o schema real anterior.

O primeiro runner PostgreSQL tentou reverter todas as migrations históricas após popular motorista sem CPF/telefone e encontrou a proteção legada dessa reversão. A instalação limpa passou a usar um segundo banco vazio; o produto não teve essa proteção alterada. O runner de interface recebeu dados de geometria completos, nomes acessíveis explícitos nos seletores e timeout de asserção adequado à execução simultânea da regressão. Capturas passaram a voltar ao início da página antes do registro, para evitar artefato de cabeçalho fixo em screenshot de página inteira.

As execuções completas iniciadas antes das revisões finais foram interrompidas para não homologar árvore anterior à centralização das agregações, à proteção dos dois fluxos de exclusão de planejamento e à classificação/fuso compartilhados com a Central. Não se somam execuções interrompidas, repetições focadas, tentativas intermediárias ou cenários internos de PostgreSQL ao número de testes únicos da regressão final.

Reprodução, usando a venv existente do checkout original:

```powershell
# backend: sequencial, pois a fixture histórica compartilha test_fleet.db
& $pythonTeste -u -m pytest tests/test_costs.py tests/test_operations.py tests/test_route_templates.py -q --junitxml=../docs/evidencias-etapa-3/focado.xml
& $pythonTeste -u -m pytest -v --junitxml=../docs/evidencias-etapa-3/backend-completo.xml

# frontend
npm test
npm run build

# raiz do worktree
& $pythonTeste docs/evidencias-etapa-3/validar_postgresql.py
& $pythonTeste docs/evidencias-etapa-3/validar_interface.py
git diff --check
```

## Capturas

![Orçamento previsto no desktop](evidencias-etapa-3/orcamento-desktop.png)

![Controle de custos no desktop](evidencias-etapa-3/custos-desktop.png)

![Controle de custos no celular](evidencias-etapa-3/custos-mobile.png)

## Riscos e limitações

- Os realizados são parciais enquanto houver despesas ainda não lançadas; não há fechamento contábil ou conciliação bancária nesta etapa. O custo de combustível depende da apuração declarada pelo gestor.
- Comprovantes são registrados por referência ou endereço textual. Não foi introduzido armazenamento/upload, leitura automática ou validação externa do documento. O texto não é buscado nem executado pelo sistema.
- Não há reconstrução automática de orçamento para viagens antigas sem snapshot. Elas aparecem com previsto indisponível até registro administrativo explícito com justificativa.
- A comparação usa a previsão vigente; o orçamento original e as alterações permanecem consultáveis no detalhe e na auditoria. Não há comparação contra uma edição histórica arbitrária selecionada pelo usuário.
- O painel carrega o conjunto do período para agregações exatas. O número de consultas é limitado por lote; volume operacional muito grande pode exigir paginação separada de histórico e agregações SQL. Não se alega teste de carga em escala de produção.
- A janela de período corresponde às datas de saída no fuso de São Paulo, consistente com a Central. As datas exibidas seguem a formatação local já existente. Não há contabilização por competência ou rateio diário.
- As opções de veículo/motorista são derivadas dos resultados atuais; limpar filtros restaura os demais registros disponíveis.
- A validação Chromium emulada não certifica todos os aparelhos e navegadores. Permanecem avisos preexistentes de depreciação das bibliotecas e de bundle JavaScript acima de 500 kB.
- Preservadas as pendências anteriores: comprovação de limites contratuais da Pósitron e homologação de campos/unidades de peso e cubagem Sankhya. A etapa financeira não altera nem certifica essas integrações.
- Nenhuma migração de backup de produção foi realizada; a validação PostgreSQL usa ambientes descartáveis exclusivamente locais.

## Parecer

**Parecer técnico favorável à homologação da Etapa 3 no escopo implementado e validado, sujeito à aprovação do solicitante.** Todos os gates executados passaram. As limitações descritas, especialmente realizados parciais, comprovantes por referência e apuração administrativa do combustível consumido, permanecem explícitas. Não se atesta conciliação contábil, serviços externos novos ou publicação em produção.

Ao concluir a validação, apresentar os resultados e aguardar aprovação do solicitante. Permanecem proibidos commit, push, merge, deploy e início automático da Etapa 4.

## Autorização posterior para commit

Em 29/12/2026, após a apresentação dos resultados, o solicitante autorizou **“faça commit”**. A autorização abrange o commit local da Etapa 3 na branch `feature/central-logistica-v2`, incluindo código, testes, relatório e evidências. Substitui somente a restrição anterior de commit; não autoriza push, merge, deploy, acesso ao banco de produção ou início da Etapa 4. As validações já concluídas permanecem registradas, sem nova execução de testes para o registro no Git.
