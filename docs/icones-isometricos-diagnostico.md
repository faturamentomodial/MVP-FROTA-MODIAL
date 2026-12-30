# Ícones isométricos — etapas 1 e 2

Data: 30/12/2026. Escopo: diagnóstico e quatro propostas visuais individuais para aprovação. A integração depende da aprovação visual solicitada pelo usuário.

**Etapas posteriores:** após a revisão v2, o usuário aprovou a integração. Implementação, estados reais, capturas e resultados finais estão em [icones-isometricos-homologacao.md](icones-isometricos-homologacao.md). Este documento preserva o diagnóstico anterior à implementação.

**Revisão visual posterior:** o usuário solicitou todos os veículos na cor padrão, substituir a Fiorino por van semelhante à Peugeot Expert, atribuir o terceiro modelo à Bongo **GAW4J82** e atribuir o antigo visual de baú azul à **STS6H84**, agora com baú prateado. As propostas atuais e o mapeamento corrigido estão em `docs/previews/tracking-isometric-v2/README.md`. A v1 abaixo permanece como registro da proposta original, sem integração.

## Implementação encontrada

- `frontend/src/pages/admin/TrackingPage.tsx` contém o mapa Leaflet e a composição dos marcadores. `frontend/src/components/FleetMap.tsx` não existe neste checkout.
- `frontend/src/assets/tracking/` contém quatro SVGs vistos de cima: `van.svg`, `medium-truck.svg`, `medium-truck-blue.svg` e `large-truck.svg`. Continuam em uso.
- Os marcadores usam `L.icon`, com tamanhos fixos de 36×54, 40×60 e 44×66 pixels. A seleção é um brilho laranja definido em `frontend/src/styles.css`. A placa aparece no popup e na lista, sem etiqueta permanente no mapa.
- Cada atualização limpa a camada e recria os marcadores; o mapa reenquadra a frota ou o veículo selecionado. Ainda não há interpolação de posições, ajuste dos ícones por zoom nem tratamento de colisões de etiquetas.
- Cliques selecionam o veículo; popups usam nós DOM e `textContent`. O histórico é uma polilinha. Preservar estes comportamentos e a segurança do texto na futura composição por `DivIcon`.
- `useRealtimeEffect` acompanha eventos de rastreamento, veículos, viagens e motoristas; há consulta de segurança a cada 30 segundos. Manter o carregamento e as integrações existentes.
- Não foram encontrados componentes específicos chamados Central Logística V2 no código disponível. `RouteMap.tsx` atende mapas de rotas, entregas e coletas; não usa os ícones dos veículos e não requer alteração para esta etapa.

## Identificação existente

`frontend/src/utils/trackingVehicle.ts` mantém a precedência abaixo, coberta pelos testes existentes:

1. A placa normalizada `GAW4J82` força o baú azul, independentemente do tipo cadastrado.
2. Tipos explícitos de grande porte, como grande, pesado, truck e trucado, selecionam `large`.
3. Tipos médio, toco, VUC e 3/4 selecionam `medium`.
4. Van, furgão e utilitário selecionam `van`; modelos conhecidos, incluindo Fiorino, também servem como fallback.
5. O padrão é `medium`.

A categoria `van` inclui outros modelos além de Fiorino. A futura troca do asset não deve reclassificar cadastros silenciosamente. O seed é demonstrativo; os bancos `test_fleet.db` e `migration_check.db` não comprovam o cadastro atual de produção. Não foi obtida uma listagem autenticada da frota real nesta etapa; a identificação confirmada pelo código é a exceção de placa acima. Nenhum banco foi alterado ou restaurado.

## Dados reais e limitações do contrato

`backend/app/api/tracking.py` expõe placa, modelo, tipo, posição, velocidade, horário, status de rastreamento e viagem atual. O status é calculado pelo backend:

| Status recebido | Tratamento visual previsto após aprovação |
| --- | --- |
| `EM_MOVIMENTO` | Verde `#16A34A` |
| `PARADO` | Azul `#2563EB` |
| `SEM_COMUNICACAO` | Cinza `#9CA3AF`; o backend usa posição com mais de cinco minutos |
| `SEM_VINCULO`, `INATIVO`, `AGUARDANDO_POSICAO`, `DESCONHECIDO` | Preservar significado e descrição próprios; não inferir movimento |

O contrato não expõe `heading` nem ocorrência ativa por veículo. Portanto, as quatro propostas têm uma orientação fixa; oito direções só se justificam com direção real disponível. Não girar a miniatura no plano. O vermelho `#DC2626` não deve ser aplicado sem uma fonte real que comprove ocorrência ativa. Não inferir ocorrência a partir de velocidade, viagem ou ausência de comunicação.

Na integração, o círculo de seleção laranja `#F97316`, os indicadores e as placas devem ser camadas de HTML/CSS, fora da imagem. A placa será fornecida pelo cadastro, escapada com segurança, sem placa fictícia embutida no asset. Colisões devem ser tratadas na apresentação das etiquetas, sem deslocar a coordenada geográfica real do marcador.

## Propostas visuais

Quatro imagens independentes geradas com a ferramenta integrada `image_gen`, seguindo a skill `imagegen`: Fiorino branca compacta, Kia Bongo com cabine branca e baú azul, caminhão médio com baú prateado e eixo traseiro simples, caminhão grande com baú prateado alongado e eixo traseiro duplo. Sem status e placas embutidos. Os prompts exatos acompanham as imagens no diretório de propostas.

Os arquivos de proposta estão separados dos assets em produção em `docs/previews/tracking-isometric-v1/`. Permanecem sem importação no aplicativo até aprovação. A validação em mapa, zoom, desktop, tablet e celular pertence à etapa posterior de integração/homologação.

| Proposta | Arquivo | Resolução |
| --- | --- | --- |
| Fiorino branca compacta | `fiorino.png` | 1254×1254 |
| Kia Bongo com baú azul | `kia-bongo.png` | 1312×1199 |
| Caminhão médio, traseiro simples | `caminhao-medio.png` | 1254×1254 |
| Caminhão grande, traseiro duplo | `caminhao-grande.png` | 1254×1254 |

Todas as imagens foram inspecionadas visualmente e verificadas como PNG RGBA com transparência real (canal alfa com extremos 0 e 255), acima do mínimo de 256 pixels. Metadados em `validacao.json`. São originais de aprovação; otimização e dimensionamento para o mapa ficam para a integração. Prompts exatos em `prompts.md`, no mesmo diretório.

## Verificação e preservação

- Baseline frontend: `npm test`, **12 aprovados, zero falhas** em 30/12/2026; inclui quatro testes das regras de identificação dos veículos.
- Nenhum código de frontend ou backend foi editado nesta etapa. Build e testes visuais do mapa atualizado ficam para depois da integração.
- Alterações locais preexistentes preservadas: `backend/app/services/tracking.py`, `backend/tests/test_tracking.py` e `docs/rastreamento.md`.
- Sem deploy, merge, push ou mudança de banco, Pósitron, Sankhya ou regras de negócio.
