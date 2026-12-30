# Modernização dos ícones — integração e homologação local

Data: 30/12/2026. Integração iniciada após a aprovação explícita do usuário das propostas v2. Sem deploy, merge, push ou mudanças de banco e integrações.

## Preparação para publicação na main

Após a homologação inicial, o usuário autorizou commit, push na `main` e deploy automático, e pediu expressamente para não acompanhar o deploy. A publicação foi preparada em worktree separado (`MVP FROTA-icones-main`), a partir da `origin/main` atualizada no commit `6388056`, sem transportar os commits exclusivos da branch antiga nem as alterações locais de backend.

A `main` já possuía o mapa compartilhado da Central Logística V2. A integração preserva seus contratos (`MapVehicle`, `GPSPosition`, `trackingLabels`, histórico opcional e `plannedGeometry`), o estado `ATUALIZADA` e o percurso planejado tracejado. A Central usa os novos assets e identifica ocorrências pelos alertas reais de seu próprio snapshot, incluindo alertas de entrega vinculados a ocorrências; não faz consulta adicional de ocorrências nem altera os filtros/regras do backend.

**Validação sobre a main atual:** 22 testes frontend aprovados, TypeScript/build aprovados e 11 cenários de navegador concluídos, incluindo Central desktop/celular, seleção, GPS atualizado e geometria planejada. As capturas de antes foram refeitas usando a baseline `6388056`. Os resultados substituem os da rodada inicial de 15 testes descrita abaixo. O commit será publicado sem `[skip ci]` para permitir o workflow de deploy existente; a execução do deploy não será monitorada nem declarada como validada em produção.

Arquivos adicionais desta adaptação: `frontend/src/pages/admin/OperationsPage.tsx` (associação visual com ocorrências já presentes no snapshot), compatibilidade de `FleetMap.tsx` e cenários do teste de navegador. O workflow, o backend, o banco e as integrações permanecem sem mudanças.

- [Central V2 — desktop](previews/tracking-homologacao/central-desktop.png)
- [Central V2 — celular](previews/tracking-homologacao/central-mobile.png)

## Resultado

O rastreamento usa as quatro miniaturas aprovadas, com transparência, cabine/carroceria branca e baús prateados. As associações visuais de placa são prioritárias: **GAW4J82 → Bongo compacta com baú corrugado**; **STS6H84 → caminhão grande com baú alongado e eixo traseiro duplo**, conforme a imagem enviada pelo usuário na revisão posterior à publicação inicial. Essa revisão reutiliza o asset local `large-truck-isometric.webp` e substitui a associação anterior ao baú liso. A categoria de van usa a miniatura semelhante à Peugeot Expert. Os cadastros, modelos e tipos originais não foram modificados.

As regras de tipo/modelo continuam usadas para os demais veículos, incluindo a precedência dos tamanhos explícitos. Para modelos Bongo reconhecidos como médio, usa-se a miniatura Bongo. O antigo tratamento especial de baú azul foi substituído pelas associações aprovadas.

`FleetMap.tsx` concentra a composição por Leaflet `DivIcon`, com placa em nó de texto, indicador de status e círculo laranja de seleção separados da imagem. Os ícones crescem de forma limitada conforme o zoom; placas continuam na horizontal. Etiquetas coincidentes são ocultadas por prioridade, preservando a selecionada e permitindo consultar as demais por foco/hover, lista e popup. As coordenadas não são deslocadas para resolver colisões.

Os marcadores persistem entre consultas e se deslocam suavemente durante 700 ms entre posições válidas. O último quadro utiliza exatamente a coordenada recebida. A preferência de movimento reduzido desativa a interpolação. Coordenadas inválidas são omitidas, sem excluir o veículo da lista. O mapa deixa de reenquadrar a frota a cada atualização; seleção, filtros e histórico ainda ajustam o enquadramento. Cliques, popups, histórico de 24 horas e tela cheia foram preservados.

## Estados reais e permissões

- Verde `#16A34A`: `EM_MOVIMENTO` recebido do rastreamento.
- Azul `#2563EB`: `PARADO` recebido do rastreamento.
- Cinza `#9CA3AF`: `SEM_COMUNICACAO` ou outros estados indisponíveis, preservando a descrição original no título/popup/lista.
- Vermelho `#DC2626`: ocorrência real em `ABERTA` ou `EM_ANALISE`, obtida da API existente de ocorrências. O estado original de rastreamento permanece visível no popup e nos detalhes.
- Seleção: círculo externo `#F97316`, mantendo o indicador de status visível.

O diagnóstico inicial constatou que `/tracking` não expõe ocorrências ativas nem heading. Na integração foi localizada uma fonte separada já existente: `/occurrences`, com filtros e paginação. ADMIN e MASTER consultam todas as páginas de ABERTA e EM_ANALISE, inicialmente, a cada 30 segundos e por eventos de ocorrências. Nenhuma alteração de endpoint ou permissão foi feita. COMPRAS não consulta a lista geral, pois o backend permite a esse perfil somente ocorrências de uma viagem específica; mantém os indicadores do rastreamento. Se a consulta falhar, o mapa mantém o estado de rastreamento e apresenta aviso, sem afirmar ausência de ocorrências.

Sem heading no contrato atual, as imagens mantêm orientação isométrica fixa. Não há rotação da imagem nem direções inventadas. O carregamento existente de `/tracking`, os eventos em tempo real e a integração Pósitron continuam intactos. Sankhya não foi alterada.

## Assets

Os PNGs originais aprovados permanecem em `docs/previews/tracking-isometric-v2/`. A conversão de formato e redimensionamento produziram WebPs locais com transparência, lado maior de 512 pixels e lado menor de pelo menos 341 pixels:

| Asset de produção | Tamanho |
| --- | --- |
| `frontend/src/assets/tracking/van-expert.webp` | 28.842 bytes |
| `frontend/src/assets/tracking/bongo.webp` | 47.000 bytes |
| `frontend/src/assets/tracking/light-truck.webp` | 37.506 bytes |
| `frontend/src/assets/tracking/large-truck-isometric.webp` | 50.550 bytes |

Total: 163.898 bytes, aproximadamente 160 KiB. Sem dependências externas para as miniaturas. Os tiles OpenStreetMap mantêm o acesso externo que já existia.

## Verificação

| Verificação | Resultado |
| --- | --- |
| `npm test` | 15 testes aprovados, zero falhas/ignorados |
| `npm run build` | TypeScript e Vite aprovados; aviso de bundle JS maior que 500 kB, sem falha |
| Desktop, 1440×1050 | Modelos, placas, dimensões reais das imagens e quatro cores aprovados |
| Tablet, 820×1180 | Quatro marcadores, sem transbordamento horizontal e sem erros JavaScript |
| Celular, 390×844 | Quatro marcadores, sem transbordamento horizontal e sem erros JavaScript |
| Seleção, popup e zoom | Círculo e status preservados; escala muda com zoom |
| Atualização de posição | Elemento Leaflet reutilizado, deslocamento concluído, zoom manual preservado |
| Etiquetas coincidentes | Selecionada tem prioridade; posições não deslocadas |
| Histórico e tela cheia | Aprovados |
| Ocorrências | Paginação, perfil COMPRAS e fallback em falha aprovados |
| Dados inválidos e frota vazia | Marcador inválido omitido; aviso de ausência de posições aprovado |

A homologação de navegador utiliza **fixtures isoladas de teste**, sem conectar ao backend ou à frota real. As capturas trazem essa identificação. Não atesta posições, status atuais ou cadastro completo de produção. No aplicativo, os dados continuam vindo exclusivamente das APIs reais; não foram adicionados mocks, seeds ou simulações ao produto.

A inspeção visual detectou e corrigiu uma regra de tamanho do Leaflet que prevalecia sobre as imagens internas do `DivIcon`. O teste de navegador agora também verifica as dimensões renderizadas, para evitar regressão. As capturas finais e o resultado automatizado estão em `docs/previews/tracking-homologacao/`.

## Comparativo e capturas

O antes usa o frontend do `HEAD` anterior à integração, extraído em diretório temporário separado. As capturas usam o mesmo cenário de quatro veículos válidos; os testes adicionais exercitam um quinto veículo com coordenada inválida.

| Antes | Depois |
| --- | --- |
| ![Mapa anterior em teste local](previews/tracking-homologacao/antes-desktop.png) | ![Mapa com os ícones aprovados em teste local](previews/tracking-homologacao/depois-desktop.png) |

- [Veículo selecionado](previews/tracking-homologacao/depois-selecionado.png)
- [Zoom afastado](previews/tracking-homologacao/depois-zoom-afastado.png)
- [Etiquetas próximas](previews/tracking-homologacao/depois-etiquetas-proximas.png)
- [Tablet](previews/tracking-homologacao/depois-tablet.png)
- [Celular](previews/tracking-homologacao/depois-mobile.png)
- [Resultados dos cenários de navegador](previews/tracking-homologacao/resultados.json)

## Arquivos de implementação

| Arquivo | Alteração |
| --- | --- |
| `frontend/src/components/FleetMap.tsx` | Novo mapa reutilizável, marcadores persistentes, interpolação, escala e colisões de etiquetas |
| `frontend/src/components/trackingVehicleIcons.ts` | Catálogo dos quatro assets aprovados |
| `frontend/src/utils/trackingVehicle.ts` | Associação por placa, estado visual, coordenadas válidas e escala |
| `frontend/src/pages/admin/TrackingPage.tsx` | Integração do mapa e consulta autorizada de ocorrências reais |
| `frontend/src/styles.css` | Imagens, placas, indicadores, círculo de seleção e legendas |
| `frontend/src/assets/tracking/*.webp` | Quatro assets locais otimizados |
| `frontend/tests/trackingVehicle.test.mjs` | Cobertura das regras aprovadas, status, coordenadas e zoom |
| `frontend/tests/browser/fleet-map.mjs` | Homologação isolada e capturas automatizadas |

O script de navegador é opcional e usa uma instalação externa de Playwright, informada por `PLAYWRIGHT_MODULE`; `QA_CHROMIUM_PATH` permite indicar um Chromium local. Não foram adicionadas dependências ao `package.json` ou lockfile. Para reproduzir o comparativo, servir o frontend atual em `127.0.0.1:5180` e a baseline do `HEAD` em `127.0.0.1:5179`, com caches Vite separados, e executar o script a partir de `frontend/`.

Alterações locais preexistentes em `backend/app/services/tracking.py`, `backend/tests/test_tracking.py` e `docs/rastreamento.md` foram preservadas. Nenhum arquivo desses foi editado nesta etapa. A validação com a frota real depende de acesso autenticado ao ambiente operacional; não houve deploy para executá-la.
