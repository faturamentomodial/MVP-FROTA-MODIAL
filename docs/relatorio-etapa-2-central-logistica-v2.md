# Etapa 2 — Roteirizador Inteligente

MODIAL FROTAS · 28/12/2026 · `feature/central-logistica-v2`.

**Implementação disponível para revisão, sem autorização de produção.** Parecer e resultados finais ao final deste documento. A Etapa 3 não foi iniciada.

## Revalidação da solicitação atual — 29/12/2026

O checkout inicial está na branch da baseline; a branch solicitada já possui um worktree em `C:\Users\MODIAL\Desktop\PROJETOS\MVP FROTA-central-logistica-v2`, no commit preexistente `b8e3ad49a7b8f02566976576de958bbbd3ae1169`. As implementações integradas das Etapas 1 e 2 já estavam nesse commit ao receber esta solicitação. Foram reaproveitadas e revisadas, sem criar outro roteirizador ou repetir sua implementação. Os registros abaixo desta seção descrevem a entrega anterior e seu histórico; esta seção registra a execução atual.

Foram corrigidas duas situações no editor compartilhado `InvoicePlanner`: números de NF de até 18 dígitos agora são comparados como texto, sem perda de precisão por `Number`; notas com o mesmo endereço reutilizam a resposta de geocodificação dentro da inclusão do lote. Esse cache dura somente a operação atual, inclui falhas para evitar tentativas duplicadas no mesmo lote e permite nova tentativa explícita pelo gestor. O espaçamento entre consultas de endereços distintos foi preservado. Também foram corrigidos três textos de orientação com caracteres incorretos. Regras de capacidade, janelas, otimização, confirmação e concorrência continuam no backend.

| Gate da árvore atual | Resultado |
| --- | --- |
| Funcionais específicos, antes dos ajustes finais | **11/11 aprovados**, 18,13 s; [JUnit](evidencias-etapa-2/revalidacao-focada.xml) |
| Regressão backend completa após os ajustes | **285/285 aprovados**, zero falhas, erros ou ignorados, 586,06 s; [JUnit](evidencias-etapa-2/revalidacao-backend.xml), [log](evidencias-etapa-2/revalidacao-backend.log) |
| Regressão frontend | **16/16 aprovados**, zero falhas/ignorados; [log](evidencias-etapa-2/revalidacao-frontend.log) |
| Build | **Aprovado**; [log](evidencias-etapa-2/revalidacao-build.log) |
| TypeScript sem locais/parâmetros inutilizados | **Aprovado**, `tsc -p tsconfig.app.json --noUnusedLocals --noUnusedParameters`; [log](evidencias-etapa-2/revalidacao-typescript-unused.log) |
| Migrations PostgreSQL 16.16 e concorrência | **Aprovadas**: instalação vazia, upgrade, ida/volta, preservação do veículo e disputa entre dois processos com exatamente um vencedor; cluster exclusivo encerrado; [resultado](evidencias-etapa-2/postgresql.json), [log](evidencias-etapa-2/revalidacao-postgresql.log) |
| Interface desktop/mobile | **7 verificações aprovadas**, zero exceções JavaScript; [resultado](evidencias-etapa-2/interface.json), [log](evidencias-etapa-2/revalidacao-interface.log) |
| Preservação, sintaxe e diff | **Aprovados**, incluindo `git diff --check`; [manifesto](evidencias-etapa-2/revalidacao-integridade.json) |

O ensaio de interface foi ampliado para distinguir `9007199254740992` de `9007199254740993`, identificar uma NF ausente e incluir ambas sem ambiguidade artificial. Duas notas no mesmo endereço produziram **uma única requisição de geocodificação**. As quatro capturas na seção de interface foram regeneradas e revisadas visualmente. Os dados, provedores de planejamento e credenciais desses ensaios são isolados; não foi feita consulta às integrações operacionais nesta execução.

A regressão completa atual foi executada **após os ajustes finais de código**, encerrando a lacuna temporal da validação histórica. Os 11 casos focados pertencem aos mesmos 285 testes e não são somados como novos casos. Permanecem 21 avisos de depreciação das dependências/configuração legadas, sem falhas aceitas como exceção. Resumo estruturado desta rodada: [revalidacao-final.json](evidencias-etapa-2/revalidacao-final.json).

O patch dos três arquivos locais do checkout original conserva o SHA-256 `76f2eb4ff6d12be7c3d09f42ef23bc04f88d664606a05457067d8ddb2a5d4547`. A feature permanece no commit recebido, e a main em `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`. **Nenhum novo commit, push, merge, deploy ou acesso ao banco de produção foi realizado.** Não houve reinstalação de dependências ou reconstrução de containers.

Permanecem as limitações documentadas: busca heurística sem garantia global em rotas maiores, medidas desconhecidas explicitadas, restrições legais de caminhões dependentes de revisão humana e aviso preexistente de bundle acima de 500 kB. **A homologação real da Pósitron continua pendente**, inclusive limites contratuais; a conectividade histórica não a encerra. A importação automática de peso/cubagem ainda depende da validação dos campos/unidades do tenant Sankhya. O snapshot conserva os dados para custos futuros; a Etapa 3 não foi iniciada e aguarda autorização explícita.

**Parecer da execução atual:** Etapa 2 concluída e tecnicamente validada no ambiente isolado, disponível para homologação do gestor com as pendências externas acima. Esta solicitação não produziu commit ou publicação; as alterações desta rodada permanecem locais na branch autorizada.

**Autorização posterior para registrar esta rodada:** após a conclusão acima, o solicitante pediu “faça o commit dessa etapa”. O commit local registra os ajustes e as evidências desta revalidação na branch `feature/central-logistica-v2`; a implementação integrada anterior já está no commit `b8e3ad4`. Essa autorização não inclui push, merge, deploy ou início da Etapa 3. As pendências externas permanecem abertas.

## Referências e preservação

Foram consultados os relatórios das [Etapas 0](relatorio-etapa-0-central-logistica-v2.md), [0.1](relatorio-etapa-0.1-central-logistica-v2.md) e [1](relatorio-etapa-1-central-logistica-v2.md), o plano de evolução, os contratos de planos, templates, tarefas, operação, Sankhya e provedores viários. O sequenciador compartilhado foi mantido como base.

O trabalho foi realizado no worktree `C:\Users\MODIAL\Desktop\PROJETOS\MVP FROTA-central-logistica-v2`, associado à branch solicitada. O checkout recebido, em `etapa-0.1-baseline-tecnica`, permaneceu intacto. O patch dos três arquivos locais originais de rastreamento conserva o SHA-256 `76f2eb4ff6d12be7c3d09f42ef23bc04f88d664606a05457067d8ddb2a5d4547`, registrado na baseline.

A feature continua no HEAD `eec997787a0295debdf0db557e91f29d6593a69a`; a main permanece em `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`. **Na implementação original não houve commit, push, merge, deploy ou acesso a banco de produção.** Em 29/12, a pedido do solicitante, foram feitas somente leituras da configuração e de dados agregados do ambiente publicado, descritas no adendo abaixo. Nenhuma gravação de produção foi executada. Dependências e lockfiles não foram alterados.

Foi guardada cópia dos 79 arquivos locais preexistentes em `%TEMP%/modial-etapa-2-preservacao`, com manifesto de hashes. Desses arquivos, 70 permanecem idênticos e nove foram evoluídos no escopo autorizado, incluindo o isolamento de credenciais nos testes acrescentado no adendo de 29/12, sem descarte das alterações anteriores. O inventário distingue esses arquivos em [arquivos.json](evidencias-etapa-2/arquivos.json); as referências e a conferência do checkout original estão em [preservacao.json](evidencias-etapa-2/preservacao.json).

## Funcionalidades implementadas

- Cadastro existente de veículos com capacidade em **kg**, cubagem em **m³**, consumo em **km/l** e restrições textuais. Campos opcionais, sem valores inventados para registros antigos. Validação rejeita negativos, zero nas capacidades/consumo, NaN e infinito.
- Roteirizador avulso na tela Rotas existente: gestor seleciona veículo e motorista, origem, retorno independente, saída prevista e notas. Rotas estabelecidas e programação semanal continuam disponíveis na mesma página.
- Consulta de até 100 números de NF em um lote Sankhya, pelo serviço e autenticação existentes. Resultado distingue NUNOTA, empresa, série, cliente, endereço e volumes; peso e cubagem dependem de mapeamento e unidade previamente validados.
- Inclusão em lote com localizações confirmadas ou localização de imóvel única; endereços incompletos/ambíguos e números com múltiplas identidades exigem seleção humana. Falhas não apagam as notas já incluídas. Nenhum centroide de cidade é transformado em destino confirmado.
- Complementação manual de dados faltantes com `field_sources` por campo e origem geral MANUAL/SANKHYA. Histórico do plano conserva usuário e revisão. Peso/cubagem desconhecidos permanecem `null`; volumes desconhecidos podem permanecer no rascunho, mas precisam ser preenchidos antes da confirmação/programação operacional.
- Duplicidade verificada por NUNOTA e identidade alternativa de número/empresa/série. Números numéricos com zeros à esquerda são normalizados na validação. Uma nota pode participar de outro planejamento para reentrega, sem bloqueio global indevido. Notas homônimas aceitas recebem rótulos operacionais distintos, preservando a resolução dos endereços na viagem.
- Carga acumulada: entregas partem carregadas; em cada parada ocorre descarga antes da coleta. São verificados capacidade inicial e carga após as paradas. Peso/cubagem conhecidos continuam funcionando como limites inferiores quando existem itens desconhecidos; uma violação comprovada não é ocultada pela ausência de outro peso.
- Janelas de atendimento com data e fuso horário, tempo de atendimento por nota, espera até a abertura e indicação de chegada após o fechamento. A janela limita o **início do atendimento**. Tempos ausentes impedem previsões posteriores completas, em vez de receberem um tempo fictício.
- Restrições estruturadas de tipos de veículo proibidos por cliente. O cadastro usa comparação textual sem diferenciar maiúsculas; restrições operacionais livres e restrições viárias/rodízio continuam identificadas para revisão humana.
- Ordem sugerida, mapa interativo já existente, distância/direção estimadas, duração com atendimento quando verificável, retorno, totais de mercadorias/volumes, pico de ocupação e carga/horário por parada. Ajustes manuais invalidam os indicadores e o comando de recálculo os atualiza no backend.
- Rotas inviáveis permanecem completas, com motivos explícitos. Confirmação e programação são bloqueadas em violações verificadas. Não existe descarte automático de paradas.
- Confirmação revalida as capacidades atuais com bloqueio do veículo e a matriz salva. Programação/reagendamento revalidam veículo e horário na transação existente, sem nova consulta viária. Reservas usam atendimento calculado quando disponível; mantêm a reserva legada quando esse dado não existe.
- Rotas confirmadas e iniciadas não são editadas pela otimização comum. Revisões comparadas atomicamente rejeitam gravações concorrentes. Tarefas conservam o prefixo já tratado/em atendimento e usam o mesmo motor de restrições sobre a parte restante, incluindo carga conhecida que permanece a bordo.

## Arquitetura e fonte de dados

```mermaid
flowchart LR
    UI[Rotas e editor compartilhado de notas] --> API[APIs existentes de planos e templates]
    T[Tarefas existentes] --> O[routing_optimizer: ordem e restrições]
    API --> P[route_planning: orquestração existente]
    P --> O
    P --> M[Geoapify / adaptador OSRM existentes]
    UI --> B[Consulta de notas em lote]
    B --> S[Serviço Sankhya existente]
    API --> DB[(Planos, revisões e snapshots existentes)]
    DB --> C[Central de Operações existente]
```

`routing_optimizer.py` concentra ordenação e avaliação de capacidade, atendimento e horários. `route_planning.py` concentra a preparação de paradas e a orquestração dos provedores, compartilhadas por planos e templates. Tarefas reutilizam a avaliação e a ordenação sobre o trecho restante, preservando seus bloqueios de viagem e plano.

**As notas do planejamento são a fonte da carga.** Paradas persistem referências por identidade, não cópias completas de peso/cubagem. A matriz guarda os pontos e referências necessários para revalidar a sequência. As previsões derivadas são persistidas em `result.planning`; o frontend apenas apresenta esses resultados e converte unidades de exibição.

Não foram criadas novas entidades de rota, viagem, nota operacional ou previsão. A única API nova é `POST /api/route-plans/invoice-lookup-batch`, consumida pelo editor compartilhado. A consulta unitária anterior continua disponível e chama o mesmo serviço de lote.

A Central lê o percurso e os horários do planejamento, mantém progresso e próximas paradas, apresenta horário **planejado**, sem alegar previsão atualizada pelo GPS. Uma ordem operacional divergente ou um resultado limitado ao trecho restante não recebe a previsão integral antiga. Com odômetro final e distância planejada integral, a projeção permite comparar quilometragem planejada/realizada; não reconstrói quilômetros ausentes a partir de posições esparsas.

O snapshot de veículo conserva consumo médio junto das estimativas, permitindo uso posterior pela Etapa 3. Nenhum preço de combustível, despesa, orçamento ou módulo financeiro foi antecipado.

## Algoritmos e limites

| Situação | Estratégia e garantia |
| --- | --- |
| Até dez paradas | Held–Karp compartilhado minimiza a matriz de deslocamento, com retorno fixo independente. Se a ordem respeitar as restrições verificadas, também é ótima nesse domínio restrito conhecido. |
| Mais de dez paradas | Vizinho mais próximo como proposta inicial; sem prova de ótimo global. |
| Ordem inicial inviável, até oito paradas | Enumeração completa das sequências para buscar uma solução viável de menor custo de deslocamento. No máximo 8! ordens. |
| Ordem inicial inviável, nove a trinta paradas | Busca limitada a 16 prefixos e 16 alternativas por expansão. |
| Ordem inicial inviável, acima de trinta paradas | Busca limitada a oito prefixos e oito alternativas por expansão. |
| Ordem manual | Validação e recálculo da ordem fornecida. Visitas não consecutivas ao mesmo endereço são preservadas. |

O objetivo é distância ou tempo **de deslocamento**, conforme escolhido, não uma otimização financeira nem uma prova da melhor duração total com esperas. Notas com janelas diferentes podem exigir visitas separadas ao mesmo local. Coletas e entregas agrupadas descarregam antes de carregar.

A busca limitada pode não encontrar uma ordem viável que exista. Nesse caso informa **solução não encontrada**, preserva todas as paradas e não afirma inviabilidade matemática global. Prova de ótimo/inviabilidade refere-se exclusivamente à matriz e às restrições verificáveis; dados desconhecidos e restrições legais não são certificadas.

Matriz em metros/segundos, carga em kg/m³. Os adaptadores existentes de Geoapify continuam dividindo matrizes e percursos em lotes; não há novo cliente ou fallback por linha reta. Falha de provedor mantém o planejamento anterior, sem estimativa simulada. O custo/limite de chamadas continua dependente do contrato e da quantidade de pontos.

Templates manuais antigos apenas por endereço conservam o contrato sem consulta obrigatória de matriz. Neles, horários/carga não verificados são sinalizados. Matrizes legadas sem retorno independente precisam de recálculo para receber verificação nova; não são reinterpretadas silenciosamente.

## Sankhya: disponibilidade, unidades e confiabilidade

A consulta existente de `TGFCAB`/parceiro/contato de entrega/endereço foi reutilizada, agora com filtro `IN` validado. A chamada em lote executa uma consulta de dados, não uma consulta por nota. QTDVOL só é aceito como quantidade inteira positiva válida.

Não havia, no código recebido, campo validado de peso bruto ou cubagem total da nota para este tenant. Na implementação original de 28/12 não foi feita chamada com credenciais operacionais; a conectividade real foi verificada no adendo de 29/12. A documentação oficial confirma medidas de produto e alerta para divergências de cubagem por dimensões incorretas, mas **não atesta o preenchimento, o total por nota nem as unidades deste ambiente**: [medidas do produto](https://ajuda.sankhya.com.br/hc/pt-br/articles/360052727234-Para-produtos-controlados-pelo-WMS-o-Peso-Bruto-e-M3-devem-ser-informados), [conversões de cubagem](https://sankhya.com.br/gestao-de-negocios/cubagem/).

Por isso, a configuração padrão não presume `PESOBRUTO`, `M3` ou agregação de itens. A configuração opcional aceita somente nomes simples de campos do cabeçalho, com unidade explícita:

- `SANKHYA_WEIGHT_FIELD` + `SANKHYA_WEIGHT_UNIT`: kg, g ou t, convertidos para kg.
- `SANKHYA_VOLUME_FIELD` + `SANKHYA_VOLUME_UNIT`: m3, cm3 ou l, convertidos para m³.

Campo ou unidade ausente mantém o resultado desconhecido. Valores inválidos/negativos/não finitos não são convertidos em zero. Peso cubado tarifário não deve ser mapeado como peso bruto físico. Se o tenant só possuir medidas nos itens, uma agregação precisa ser homologada antes de ser acrescentada; não foi inventada uma multiplicação de quantidade por medida sem conhecer a unidade comercial.

**Pendência externa:** validar campos, unidades, preenchimento, totais e permissões com amostras reais autorizadas do Sankhya antes de ativar importação automática de carga. Até lá, o preenchimento manual identificado é o fluxo disponível.

## Banco, concorrência e compatibilidade

Migration aditiva `20261228_0025_vehicle_planning.py`, após `20261228_0024`: quatro colunas nullable em `vehicles` (`max_weight_kg`, `max_volume_m3`, `average_km_l`, `operational_restrictions`). Sem backfill, sem alteração de tabelas operacionais, sem remoção de legado. Os novos detalhes de planejamento usam os JSON/snapshots existentes.

Upgrade compatível com a migration inicial histórica que cria o metadata atual em banco vazio. O downgrade remove somente os quatro campos novos; portanto não serve como preservação dos dados novos se for aplicado em operação. O ensaio de ida/volta foi feito exclusivamente no banco descartável e conservou os campos originais do veículo.

Bloqueios de recursos e compare-and-swap de revisão foram reutilizados. A validação PostgreSQL usou dois processos para disputar a mesma revisão; exatamente um gravou. A suíte HTTP existente cobre revisão obsoleta, confirmação, falha atômica do provedor e proteção de entregas/execuções. O ensaio PostgreSQL não é uma alegação de toda a suíte funcional executada nesse SGBD.

## Duplicações eliminadas e serviços reutilizados

- Removida a implementação separada de cálculo/ordenação das APIs de planos e templates, substituída por `calculate_planning`.
- Eliminada a adaptação manual da coluna de retorno em tarefas; o contrato `separate_return` compartilhado permanece como base.
- Removidos formulários e consultas unitárias duplicadas de notas nas duas telas; ambas consomem `InvoicePlanner`.
- Carga das notas não é replicada em entidades ou cópias completas de paradas persistidas. Revalidação monta a carga temporariamente a partir das referências.
- `PlanningSummary` apresenta os mesmos indicadores recebidos, sem implementar capacidade ou ETA no React.
- Reutilizados `RouteMap`, `FleetMap`, `AddressPicker`, `api`, autorização existente, tópicos de tempo real, auditoria/histórico de planos, `claim_revision`, agendamento e integrações Sankhya/Geoapify/OSRM.
- Nenhum arquivo de produto removido. A limpeza ocorreu nas funções/formulários substituídos; contratos públicos anteriores foram preservados.

## Arquivos desta etapa

| Grupo | Arquivos |
| --- | --- |
| Criados — backend | `backend/migrations/versions/20261228_0025_vehicle_planning.py`; `backend/tests/test_intelligent_planning.py` |
| Criados — frontend | `frontend/src/components/InvoicePlanner.tsx`; `PlanningSummary.tsx`; `planning.css` |
| Modificado no adendo de configuração | `backend/tests/conftest.py`: zerar explicitamente credenciais Sankhya na suíte offline, preservando as configurações privadas reais |
| Modificados — APIs | `backend/app/api/route_plans.py`; `route_templates.py` |
| Modificados — configuração/modelos/schemas | `.env.example`; `backend/app/core/config.py`; `backend/app/models/entities.py`; `backend/app/schemas/domain.py`; `route_plans.py`; `route_templates.py` |
| Modificados — serviços | `backend/app/services/operations.py`; `route_planning.py`; `route_scheduling.py`; `route_stops.py`; `routing_optimizer.py`; `sankhya.py`; `task_routing.py`; `trips.py` |
| Modificados — telas/mapa/tipos | `frontend/src/pages/admin/RoutesPage.tsx`; `EstablishedRoutes.tsx`; `VehiclesPage.tsx`; `OperationsPage.tsx`; `frontend/src/components/FleetMap.tsx`; `frontend/src/types/index.ts`; `routePlans.ts` |
| Criados — documentação/evidências | Este relatório; `docs/evidencias-etapa-2/`, incluindo scripts reproduzíveis, JUnit, logs, JSON e quatro capturas |
| Removidos | Nenhum arquivo de produto |

Inventário individual e distinção da Etapa 1: [arquivos.json](evidencias-etapa-2/arquivos.json). As alterações locais da Etapa 1 continuam presentes e não são contabilizadas como novas funcionalidades desta etapa.

## Validação

| Verificação | Resultado e evidência |
| --- | --- |
| Regressão backend completa | **285/285 aprovados**, zero falhas, erros ou ignorados; 475,73 s; [JUnit](evidencias-etapa-2/backend-completo.xml), [log](evidencias-etapa-2/backend-completo.log) |
| Fechamento focado após remoção das cópias de carga | **11/11 aprovados**, zero falhas, erros ou ignorados; 12,99 s; [JUnit](evidencias-etapa-2/fechamento.xml), [log](evidencias-etapa-2/fechamento.log) |
| Frontend | **16/16 aprovados**, zero falhas ou ignorados; [log](evidencias-etapa-2/frontend.log) |
| Build de produção | **Aprovado**, `tsc -b && vite build`; [log](evidencias-etapa-2/build.log) |
| PostgreSQL 16.16 isolado | Instalação, upgrade, campos antigos preservados, campos novos desconhecidos, ida/volta e disputa de revisão aprovados; [resultado](evidencias-etapa-2/postgresql.json), [script](evidencias-etapa-2/validar_postgresql.py) |
| Interface Chromium | **Seis verificações aprovadas**, desktop 1440×1000 e mobile 390×844, sem overflow horizontal ou exceções JavaScript; [resultado](evidencias-etapa-2/interface.json), [script](evidencias-etapa-2/validar_interface.py) |
| Integridade e preservação | Sintaxe dos módulos Python modificados aprovada; `git diff --check` aprovado; main, HEAD da feature, arquivos locais e patch do checkout original conferidos; [preservação](evidencias-etapa-2/preservacao.json) |

São **285 casos únicos backend**: os 274 presentes na árvore da Etapa 1 e 11 novos. A repetição focada desses 11 casos não aumenta esse total. A regressão completa foi executada antes da última remoção das cópias de carga nas paradas; a rodada focada e a validação de navegador posteriores verificam a serialização/revalidação final. Não se apresenta essa sequência como uma segunda execução completa sobre a árvore final.

Os 11 testes novos cobrem uma parada, retorno distinto, várias paradas, ordem manual, capacidade suficiente/excedida/parcialmente desconhecida, coletas/entregas, janelas incompatíveis, restrições de veículo, lote/unidades/indisponibilidade Sankhya, duplicidade/reentrega, alteração concorrente por revisão, revalidação de capacidade, programação e integração da Central. O caso de cem paradas exercita a busca limitada e a preservação de todas as visitas. Testes preexistentes de tarefas, execução, rotas estabelecidas e falhas do provedor continuam habilitados.

Foi respeitada a orientação posterior de evitar testes desnecessários: não foram acrescentados testes cosméticos, desabilitados cenários ou repetidas suites gerais apenas para acumular execuções. O fechamento focado verifica a revisão final da serialização/revalidação, alterada após a coleta da regressão completa. Os casos repetidos não são somados como novos testes únicos.

A rodada focada intermediária teve 65 aprovações e uma falha de expectativa no novo teste de uma parada: a matriz tinha dois trechos de 100 m/10 s, enquanto a expectativa inicial somava quatro. O cálculo correto é 200 m e 620 s incluindo dez minutos de atendimento. Corrigiu-se o teste, mantendo a aplicação. O JUnit/log intermediário permanece em `focado.xml/log`; não é usado como gate final. O teste inicial anterior aos novos casos aprovou 65 cenários existentes em 97,05 s.

A preparação de evidências também exigiu corrigir o runner PostgreSQL no Windows para redirecionar a saída para arquivo e o runner de interface para usar `/health`, a URL de login efetiva e origem WebSocket explícita. Isso não alterou a segurança do produto. O primeiro cluster exclusivo foi encerrado; o resultado PostgreSQL final registra o encerramento do segundo cluster.

Reprodução (Python da venv existente, nenhuma dependência de produção instalada):

```powershell
# backend, sequencial: a fixture histórica compartilha test_fleet.db
& $pythonTeste -m pytest -q --junitxml=../docs/evidencias-etapa-2/backend-completo.xml
& $pythonTeste -m pytest tests/test_intelligent_planning.py -q --junitxml=../docs/evidencias-etapa-2/fechamento.xml

# frontend
npm test
npm run build

# raiz do worktree: criam ambientes descartáveis e encerram seus serviços
& $pythonTeste docs/evidencias-etapa-2/validar_postgresql.py
& $pythonTeste docs/evidencias-etapa-2/validar_interface.py
```

O script PostgreSQL exige os binários portáteis previamente validados indicados nele, cria cluster novo e banco aleatório apenas em `127.0.0.1:55443`. O navegador usa SQLite novo e servidor de teste `127.0.0.1:18083`. Provedores viários são substituídos somente no processo isolado de teste, nunca no produto. Mapas/cargas dessas capturas são dados identificados de teste.

## Capturas da interface

![Roteirizador em desktop, dados de teste](evidencias-etapa-2/roteirizador-desktop.png)

![Roteirizador em celular, dados de teste](evidencias-etapa-2/roteirizador-mobile.png)

![Central consumindo o planejamento, dados de teste](evidencias-etapa-2/central-planejamento.png)

![Cadastro de capacidade e consumo, dados de teste](evidencias-etapa-2/cadastro-capacidade.png)

## Adendo de 29/12/2026 — reutilização das integrações da main publicada

Após a orientação do solicitante para verificar e replicar os dados já usados em produção, foi inspecionado o container ativo da main por SSH com validação da chave do host, sem executar deploy ou reiniciar serviços. O container usa a imagem `modial-frota:07b58c2403a86c02dac7d46a6b0c6508ee0e9e13` e apresenta estado saudável. O [deploy da main](https://github.com/faturamentomodial/MVP-FROTA-MODIAL/actions/runs/49302123568) registra sucesso na configuração das integrações e na publicação.

**Correção do diagnóstico anterior:** as credenciais operacionais de Sankhya e Pósitron já estavam configuradas no ambiente publicado. O worktree isolado da Etapa 2 não possuía seus arquivos privados; a ausência local não significava ausência de integração na main. A conectividade real dessas duas integrações foi agora comprovada também com o código da feature.

Foram copiadas somente 13 variáveis permitidas das integrações e mapas para `backend/.env` do worktree da feature: credenciais Sankhya/Pósitron/Geoapify, URL Sankhya e parâmetros de provedor/tempo de mapas. Os valores carregados foram comparados em memória com a origem e são iguais. Esse arquivo está ignorado pelo Git e possui ACL restrita ao usuário local. Nenhum segredo foi incluído em relatório, evidências, código, frontend ou comandos exibidos. A conexão do banco e o segredo de autenticação da aplicação publicada **não foram copiados**.

O coletor periódico local permanece explicitamente desativado, para que a simples inicialização do ambiente de desenvolvimento não crie consultas recorrentes adicionais. Isso não altera o coletor nem a configuração do servidor publicado. As consultas manuais pontuais abaixo usaram os clientes existentes e, no caso do orçamento técnico de chamadas da Pósitron, um SQLite isolado em memória.

| Verificação real | Resultado |
| --- | --- |
| Container/variáveis efetivas da main | Saudável; Sankhya e Pósitron configurados; configuração replicada e comparada sem revelar valores |
| Sankhya — amostra de nota já utilizada no planejamento | **Aprovada:** uma nota retornada, com identificador único, cliente, endereço e volumes |
| Pósitron — últimas posições | **Aprovada:** quatro posições válidas recebidas; GPS mais recente da amostra em `2026-12-29T10:17:08+00:00` |
| Leitura operacional | Consulta executada com transação `READ ONLY`; 24.456 posições persistidas identificadas na leitura. Nenhum vínculo, plano, usuário, posição ou configuração foi gravado em produção |
| Proteção da suíte offline | **5/5 testes focados aprovados**, 6,28 s; credenciais reais não são herdadas pelo pytest |

A primeira tentativa local da Pósitron esbarrou na preparação incompleta do banco temporário, antes de chegar ao provedor. Após criar o schema de teste completo em memória, a consulta real passou; não se atribui essa ocorrência às credenciais ou ao serviço publicado.

**O que ainda não existe na main para replicar:** não foram encontrados campo/unidade de peso bruto nem campo/unidade de cubagem total configurados. `SANKHYA_WEIGHT_FIELD/UNIT` e `SANKHYA_VOLUME_FIELD/UNIT` continuam ausentes na configuração efetiva do container. Portanto, a conexão e a consulta de notas estão comprovadas, mas o mapeamento dos novos dados físicos continua dependendo da sua validação específica. Também não foi localizado, nessa configuração ou no registro de deploy, um comprovante dos limites contratuais da Pósitron; não foram inventados limites a partir do funcionamento da API.

Evidências sanitizadas: [metadados da main](evidencias-etapa-2/integracoes-main-metadados.json), [deploy](evidencias-etapa-2/integracoes-main-deploy.json), [replicação](evidencias-etapa-2/integracoes-main-replicacao.json), [consultas reais](evidencias-etapa-2/integracoes-main-validacao-real.json) e [testes focados](evidencias-etapa-2/replicacao-config-testes.xml). A regressão de 285 testes e as validações de interface/build anteriores permanecem registradas; não foram repetidas desnecessariamente para uma alteração de configuração e isolamento dos testes.

## Riscos, pendências e parecer

- **Pósitron:** conectividade real comprovada com a configuração da main no adendo de 29/12. Permanece a pendência de comprovação dos limites contratuais antes da publicação da nova coleta contínua. A replicação não altera produção nem certifica cotas.
- **Sankhya:** mapeamento e unidade de carga do tenant ainda dependem de homologação real autorizada. Campos não configurados ficam desconhecidos e podem ser complementados manualmente com origem identificada.
- Restrições viárias de caminhões, altura/eixos, rodízio, restrições textuais, empilhamento e distribuição física da carga não recebem certificado automático de viabilidade.
- Previsões são do planejamento; não incluem tráfego atual nem são uma nova ETA a partir do GPS. Sem dados suficientes permanecem indisponíveis. Divergência na sequência executada invalida sua aplicação às próximas paradas.
- A busca limitada não garante encontrar toda solução viável. Dados desconhecidos significam validação parcial, não aprovação integral da capacidade.
- A suíte funcional usa SQLite e fronteiras externas simuladas; migrations e disputa de revisão foram exercitadas em PostgreSQL real isolado. Isso não substitui homologação de dados/serviços reais ou migração de backup operacional.
- Permanecem avisos preexistentes de depreciação Starlette/AnyIO/Alembic e de bundle JavaScript acima de 500 kB; não foi incluída uma refatoração geral de dependências/bundles.
- Compatibilidade visual verificada em Chromium emulado; não equivale à certificação de todos os aparelhos/navegadores.

**Parecer técnico: favorável à homologação da Etapa 2 no escopo implementado e validado, sujeito à aprovação do solicitante.** Os gates executados passaram sem falha aceita como exceção. A solução está disponível para revisão local e testes de aceitação; isso não autoriza publicação em produção nem atesta os serviços externos reais.

O aceite de importação automática de peso/cubagem depende da validação do tenant Sankhya. A conectividade real da Pósitron foi comprovada; seus limites contratuais continuam como pendência anterior à publicação da nova coleta contínua. Essas pendências não foram ocultadas por dados fictícios.

**Aguardar aprovação do solicitante. Não iniciar a Etapa 3, não realizar commit/push/merge/deploy e não publicar em produção automaticamente.**


## Autorização posterior para commit

Em 29/12/2026, o solicitante substituiu o pedido de publicação por **“faça só o commit”**. A autorização vigente abrange somente o commit local na branch `feature/central-logistica-v2`, incluindo as implementações integradas das Etapas 1 e 2, as correções da baseline e suas evidências já presentes neste worktree.

As credenciais replicadas em `backend/.env` permanecem privadas e fora do Git. A conferência anterior ao commit não identificou valores dos segredos operacionais nos arquivos a registrar. O checkout original e a main permanecem preservados. Não há autorização vigente para push, merge na main ou deploy; a Etapa 3 continua não iniciada.
