# Revisão visual v2 — aguardando aprovação

**Atualização:** revisão aprovada pelo usuário e integrada ao frontend. Resultado e homologação em [icones-isometricos-homologacao.md](../../icones-isometricos-homologacao.md). O restante deste documento registra a proposta submetida à aprovação.

Revisão solicitada pelo usuário em 30/12/2026. Todos os modelos adotam a cor padrão: carroceria/cabine branca e baú prateado, quando aplicável. As placas são identificadores externos e não estão desenhadas nos PNGs.

| Prévia | Identificação | Arquivo |
| --- | --- | --- |
| Van semelhante à Peugeot Expert, substituindo a Fiorino | Categoria de van; sem nova placa informada | `van-expert.png` |
| Modelo que tinha o baú azul, agora prateado | **STS6H84** | `sts6h84-bau-prateado.png` |
| Terceiro modelo revisado para Bongo compacta, baú prateado corrugado | **GAW4J82** | `gaw4j82-bongo.png` |
| Caminhão grande com baú prateado alongado e eixo traseiro duplo | Categoria de caminhão grande; sem nova placa informada | `caminhao-grande.png` |

O caminhão grande foi mantido da v1, pois já usa a cor padrão. As três revisões foram produzidas com `image_gen` integrado, a partir das imagens anteriores. Prompts exatos em `prompts.md`.

As associações de placa acima seguem a correção expressa do usuário e substituem o planejamento anterior da Bongo azul. A regra em produção `hasBlueTrackingBody('GAW4J82')` continua intacta nesta etapa de propostas e deverá ser substituída na futura integração aprovada. O nome do arquivo antigo `kia-bongo.png` não deve determinar a placa do novo modelo: o usuário atribuiu aquele visual à STS6H84.

Nenhuma mudança de cadastro, banco, API, regra de negócio ou código do aplicativo foi efetuada. Aprovação visual pendente antes da integração.

Validação: quatro PNGs inspecionados visualmente, todos RGBA com transparência e resolução mínima superior a 1000 pixels; detalhes em `validacao.json`. Sem nova execução de testes ou build, pois a revisão alterou apenas imagens de proposta e documentação.
