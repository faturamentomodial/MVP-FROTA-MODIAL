# Etapa 5 — Homologação Controlada das Integrações Reais

> Autorização posterior, em 29/12/2026: o solicitante aprovou a homologação
> parcial e autorizou a Etapa 6, com coletor contínuo desativado e campos/unidades
> de carga não homologados isolados. Essa autorização substitui o bloqueio de
> publicação abaixo exclusivamente sob os controles da Etapa 6; não homologa as
> cotas nem as unidades pendentes. Ver relatório da Etapa 6.

Data: 29/12/2026. Branch: `feature/central-logistica-v2`. Execução no worktree `MVP FROTA-central-logistica-v2`.

**Parecer: homologação parcial, com publicação bloqueada.** As consultas reais confirmaram autenticação, posições Pósitron, correspondência dos três veículos ativos e projeção dessas posições na Central. Uma nota Sankhya confirmou a consulta fiscal básica. Faltam os limites contratuais da Pósitron e a evidência dos campos/unidades de peso bruto e cubagem do tenant Sankhya. Não há aprovação integral da Etapa 5 nem liberação para publicação.

## Versionamento e escopo

- Etapa 4 aprovada pelo solicitante e registrada no commit local `3e82769171c3e460c7eb831e36d1f7f7fad6521c` (`fix: conclui auditoria e homologacao local da etapa 4`). O worktree ficou limpo após o commit, antes da criação dos documentos da Etapa 5.
- Preservados os commits `eec9977`, `b8e3ad4`, `4bf6542` e `c7f8e93`. Sem amend, rebase ou reescrita de histórico.
- A referência local `main` permanece em `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`; não foi feito fetch para atestar o remoto.
- O checkout original, na branch `etapa-0.1-baseline-tecnica`, e seu patch preexistente foram preservados. Foi reutilizado apenas seu interpretador virtual para os testes locais.
- Nenhum push, merge, deploy, reinício de serviço, migration ou alteração de banco de produção foi realizado. Nenhuma escrita, lançamento ou movimentação foi enviada ao Sankhya.
- Não houve alteração de código de produto, dependências, Compose, workflow ou migrations nesta etapa. Os arquivos novos são relatório, runners de verificação e evidências sanitizadas. A Etapa 5 fica disponível para revisão local, sem commit adicional nesta execução.

A [verificação final de integridade](evidencias-etapa-5/integridade-final.json) confirmou a preservação da main, ancestralidade dos commits anteriores, hash do patch original, sintaxe dos runners, links locais e ausência dos segredos configurados nos novos artefatos. O coletor local permaneceu desativado.

## Evidências anteriores e documentação consultadas

Foram reutilizados o [adendo de integração real da Etapa 2](relatorio-etapa-2-central-logistica-v2.md), as [consultas anteriores](evidencias-etapa-2/integracoes-main-validacao-real.json), os [metadados operacionais anteriores](evidencias-etapa-2/integracoes-main-metadados.json), o [contrato registrado de rastreamento](rastreamento.md), os clientes existentes `services/tracking.py` e `services/sankhya.py`, as regras do roteirizador e os planos de publicação/rollback da [Etapa 4](relatorio-etapa-4-central-logistica-v2.md).

Também foram revisados `docs/publicacao-oracle.md`, `docs/publicacao-azure.md`, Dockerfile, ambos os Compose, `.github/workflows/deploy-oracle.yml`, os testes e a configuração local, sem imprimir segredos. O coletor local estava desativado; as credenciais das duas integrações estavam disponíveis; os quatro parâmetros de campo/unidade de carga continuavam ausentes.

As páginas oficiais de [Swagger Pósitron](https://webservices.positronrt.com.br/srb-external-ws/swagger-ui/index.html) e [autenticação Sankhya](https://developer.sankhya.com.br/reference/post_authenticate) foram tentadas pelo navegador de pesquisa, que não conseguiu acessá-las. Não se afirma atualização do contrato público nesta execução. Os registros locais identificam OpenAPI Pósitron 1.0.10 e o fluxo Sankhya OAuth/DbExplorer; nenhum documento consultado comprova a quota contratada desta conta, as unidades físicas do tenant ou a liberação do ambiente Pósitron para produção. Disponibilidade da API não comprova essas condições.

## Janela controlada e consultas realizadas

Autorização: mensagem do solicitante que iniciou a Etapa 5, limitada a leituras necessárias. Execução técnica: agente desta sessão; aceite externo permanece com o solicitante e os responsáveis pelos fornecedores/ERP.

Janela: **29/12/2026, 12:10:31–12:10:46 UTC**, equivalente a **09:10:31–09:10:46 em São Paulo**. [Resultado completo sanitizado](evidencias-etapa-5/integracoes-reais.json); [runner executado](evidencias-etapa-5/validar_integracoes.py).

Antes dos provedores, foi feita uma única sessão SSH no serviço já existente para obter uma referência operacional mínima. A transação PostgreSQL usou `SET TRANSACTION READ ONLY`, timeout de instrução de 5 segundos, uma seleção limitada a 20 veículos ativos com seus vínculos (retornou três) e uma seleção limitada a uma primeira nota de planejamento existente com `external_id`. Não houve exportação integral de tabelas, leitura de credenciais do servidor ou gravação nessa sessão. A nota já operacional evitou escolher um número fiscal arbitrário.

| Provedor | Consulta HTTP | Resultado | Justificativa |
| --- | --- | --- | --- |
| Pósitron | `POST /api/v1/auth/token` | 201 | Autenticar a janela existente, sem registrar o token |
| Pósitron | `GET /api/v1/vehicle/list` | 200; quatro veículos autorizados | Fechar a lacuna de correspondência placa/idVehicle com os vínculos operacionais |
| Pósitron | `GET /api/v1/position/latest?withAddress=true` | 200; quatro posições válidas | Verificar posições correspondentes e sua passagem pela Central |
| Sankhya | `POST /authenticate` | 200 | Autenticar a consulta de uma amostra já utilizada |
| Sankhya | `POST /gateway/v1/mge/service.sbr?serviceName=DbExplorerSP.executeQuery&outputType=json` | 200; uma nota | Uma query SELECT existente com `CAB.NUMNOTA IN (<um número>) AND CAB.TIPMOV = 'V'` |

**Total: cinco chamadas aos provedores, sendo três Pósitron e duas Sankhya.** Não houve retry, histórico GPS, endpoint realtime consumidor de eventos, carga, consulta massiva ou chamada Geoapify. Os dois acessos a páginas de documentação descritos acima não são consultas autenticadas de dados.

O runner utiliza os clientes existentes e um contador antes de cada envio; interrompe a janela em falha HTTP e impede a renovação automática após 401 de exceder o orçamento. O espaçamento Pósitron e a persistência de teste usaram SQLite em memória, com schema completo. Nenhuma API da aplicação ou lifespan foi iniciado; nenhum coletor local foi habilitado. A configuração e a operação já existentes no servidor publicado não foram interrompidas: o teto medido pertence a esta janela, não a todo o consumo da conta por outros clientes.

A repetição das verificações básicas de autenticação foi necessária apenas para a nova leitura de vínculos e comparação da nota pela implementação auditada. A regressão extensa da Etapa 4 não foi repetida. Os payloads brutos, placas, IDs de rastreador, número/NUNOTA, cliente, endereço, coordenadas e credenciais permanecem fora das evidências persistidas; foram comparados em memória. **Não reexecutar o runner para apenas reler o resultado**, pois ele abre uma nova janela externa.

## Pósitron — resultados e limitações

| Item | Resultado |
| --- | --- |
| Autenticação real | Aprovada nesta janela; token utilizado com sucesso |
| Veículos autorizados | Quatro registros retornados pela conta existente |
| Placa × rastreador | Três vínculos ativos existentes conferidos pelo `idVehicle` e pela placa normalizada, usando a regra de caixa/hífen/espaços existente; zero divergências |
| Cobertura da frota consultada | Os três veículos ativos retornados na referência possuíam vínculo correspondente; o quarto veículo remoto não foi vinculado automaticamente |
| Posições reais | Quatro posições aceitas pelo modelo existente; as três correspondentes à frota cadastrada foram persistidas somente em memória |
| Coordenadas | Aceitas pelas validações de latitude/longitude finitas e dentro dos limites; não armazenadas no relatório |
| Velocidade | Presente e válida como número não negativo nas quatro posições; unidade contratual ainda não confirmada |
| Horário GPS | Mais antigo `2026-12-29T12:09:37+00:00`; mais recente `2026-12-29T12:10:06+00:00` |
| Frescor | Zero posições antigas pelo limite local de 300 segundos; zero posições futuras além da tolerância local de cinco minutos |
| Central de Operações | Três posições projetadas pelo `operations.snapshot` real na base isolada; coordenadas, velocidade e instante iguais aos valores normalizados do provedor |
| Preservação operacional | Zero vínculos ou posições gravados em produção; não se executou `configure_tracking` |

O cliente ignora posições explicitamente sem GPS ou estimadas e valida as demais pelo modelo. O sucesso nesta amostra não ensaia todos os formatos anômalos do provedor. Os instantes normalizados têm fuso; o cliente conserva a interpretação anterior de `moduleDatetime` sem offset como UTC. Isso **não substitui confirmação escrita do fornecedor**, nem prova que todos os timestamps recebidos originalmente tinham offset.

**Limites e intervalo:** quota por segundo/dia/mês, limites por endpoint, política de autenticação, compartilhamento entre aplicações, retenção/janela máxima de histórico e eventual liberação de IP permanecem sem comprovação contratual no acervo consultado. O registro anterior identificava ambiente `DEVELOPMENT`; esta janela não certificou sua liberação comercial para produção. Unidade de velocidade e UTC de data sem offset também aguardam confirmação.

`TRACKING_POLL_SECONDS=60`, espaçamento mínimo de 1 segundo e frescor de 300 segundos são parâmetros técnicos locais, **não cotas aprovadas**. A estimativa já registrada de 1.440 ticks/dia, podendo chegar a 2.880 consultas de dados com um histórico auxiliar por tick, ainda exclui autenticações, retries e consultas manuais. O intervalo adequado de sincronização contínua **não pode ser aprovado nesta etapa**. Deve ser dimensionado após confirmação das cotas, descontando o consumo das aplicações existentes e reservando margem para recuperação/manual. Manter `TRACKING_SYNC_ENABLED=false` no ambiente candidato até então. Não houve teste de carga para descobrir limites.

Pendência ao fornecedor, a ser encaminhada pelo responsável autorizado: confirmar conta/ambiente, frota/idVehicle, unidade da velocidade, fuso sem offset, quotas e regras dos endpoints, expiração do token, histórico, concorrência e compartilhamento do consumo. Não foi enviada mensagem ao fornecedor nesta execução.

## Sankhya — amostra, campos e unidades

Amostra: uma nota de venda já referenciada em planejamento operacional, retornada de forma única pela consulta fiscal existente. É uma amostra do fluxo básico de entrega; não representa todas as empresas/séries, coletas, devoluções ou notas com carga física preenchida. Não foi feita descoberta de schema nem tentativa de adivinhar colunas de peso/cubagem.

| Campo | Fonte existente | Evidência nesta janela |
| --- | --- | --- |
| NUNOTA | `TGFCAB.NUNOTA` → `external_id` | Presente, correspondência exata com o registro operacional e com a identidade bruta retornada pelo ERP |
| Número da NF | `TGFCAB.NUMNOTA` → `number` | Presente; igualdade com o planejamento e com a resposta ERP |
| Empresa | `TGFCAB.CODEMP` → `company` | Presente; identidade bruta ERP coincide com a normalização. Registro operacional amostrado não disponibilizou esse campo para conferência independente |
| Série | `TGFCAB.SERIENOTA` → `series` | Presente; sem referência independente na amostra operacional |
| Cliente | `TGFPAR.NOMEPARC` → `partner` | Presente; sem referência independente na amostra operacional |
| Endereço de entrega | Contato de entrega com fallback para parceiro e joins de logradouro/bairro/cidade/UF/CEP existentes | Texto preenchido e igual ao destino do planejamento amostrado; não foi chamada geocodificação nem confirmada localização física de novo |
| Quantidade de volumes | `TGFCAB.QTDVOL` → `volumes` | Valor aceito como inteiro positivo pela integração e igual ao planejamento; quantidade não foi confundida com cubagem |
| Peso bruto | Campo de cabeçalho não homologado/configurado | Não selecionado; `weight_kg=null`; sem confirmação de campo, valor, unidade ou total físico |
| Cubagem | Campo de cabeçalho não homologado/configurado | Não selecionado; `volume_m3=null`; sem confirmação de campo, valor, unidade ou total físico |

Não foram demonstradas divergências nos quatro itens comparáveis do planejamento (NUNOTA, número, volumes e texto do endereço). Essa igualdade não constitui conferência independente de todos os campos fiscais: o planejamento pode ter sido originado pela mesma integração. A resposta SELECT é o registro retornado pelo ERP, mas **não foi disponibilizada DANFE/tela ERP ou validação administrativa independente** para conferir empresa, série, cliente, endereço físico e medidas da nota. Não se declara essa parte integralmente homologada.

Nenhum nome de coluna, unidade ou valor foi inferido pela magnitude dos dados. Permanecem vazios `SANKHYA_WEIGHT_FIELD`, `SANKHYA_WEIGHT_UNIT`, `SANKHYA_VOLUME_FIELD` e `SANKHYA_VOLUME_UNIT`. O resultado `cargo_unknown=true` comprova que a ausência não virou zero ou carga conhecida. `QTDVOL` é tratado como contagem de volumes pelo contrato atual; tipo de embalagem/conversão comercial não foi homologado.

O software suporta configuração de peso em `kg`, `g` ou `t` para saída em kg, e cubagem em `m3`, `cm3` ou `l` para saída em m³. **Essas são opções do código; nenhuma delas foi confirmada como unidade do tenant.** Para fechar a pendência, o responsável ERP deve fornecer os campos de cabeçalho e sua definição, unidades, distinção de peso bruto físico versus peso cubado, origem do total por nota e uma amostra documental com valores conhecidos. Se o total exigir soma de itens em vez de campo de cabeçalho, isso exige avaliação específica; não será configurado um campo supostamente equivalente.

O limite de até 100 números por lote, timeout de 20 segundos e leitura máxima de 5 MB são proteções locais. Não há confirmação de quota contratual Sankhya nesta revisão. Nesta janela houve somente uma nota/um SELECT, sem polling ou escrita.

## Roteirizador, Central e testes proporcionais

O teste real da Central usou as posições recebidas, vínculos conferidos e serviços existentes numa base em memória. Nenhum mapa externo ou nova matriz foi solicitado. A compatibilidade fiscal básica foi exercitada pela função `lookup_invoice` existente com a resposta ERP real.

A interpretação de peso/cubagem/capacidade foi verificada por inspeção das regras existentes e **seis testes focados, todos aprovados, em 5,87 segundos**, usando o ambiente virtual já empregado na Etapa 4. [Log](evidencias-etapa-5/focado.log), [JUnit](evidencias-etapa-5/focado.xml), [isolamento de rede](evidencias-etapa-5/rede-testes.json), [runner](evidencias-etapa-5/validar_focado_offline.py).

| Teste | Evidência |
| --- | --- |
| Lote/unidades/desconhecidos/indisponibilidade | Exemplo simulado de 2.000 g → 2 kg e 500 l → 0,5 m³; unidade ausente continua desconhecida; lote deduplicado e falha controlada |
| Excesso de capacidade e dados ausentes | Excesso conhecido gera violação; carga parcial não produz total/ocupação falsamente conhecidos; nenhuma parada removida |
| Edição de veículo e confirmação | Redução de capacidade após cálculo exige revalidação e impede confirmação indevida |
| Programação de rota estabelecida | Cubagem/capacidade revalidadas no momento da programação |
| Frescor na Central | Horário da consulta não substitui a data original do GPS |
| Compose/campos opcionais | Controles do coletor e campos opcionais encaminhados; configuração vazia segue válida |

Zero tentativas externas na rodada offline. Há um aviso de depreciação existente do Starlette/AnyIO, sem falha funcional. A primeira tentativa de preparação usou Python global sem `reportlab` e parou na importação do conftest, antes da coleta de testes; foi corrigida usando o virtualenv existente, sem instalar dependências. [Registro inicial](evidencias-etapa-5/preparacao-python-global.log), [rede inicial](evidencias-etapa-5/preparacao-python-global.json). Não houve repetição das chamadas reais.

Como não houve mudança de código de produto, a regressão final ampla foi reutilizada: **322/322 backend, 19/19 frontend, build e 15 verificações de UI aprovados na Etapa 4**, além do ensaio PostgreSQL de migrations, concorrência e dump/restore. [Resumo anterior](evidencias-etapa-4/resumo-validacao.json). Não são resultados novos da Etapa 5 nem prova de homologação física do tenant. Os testes focados atuais são a verificação proporcional desta etapa; não se executou novamente toda a auditoria.

## Revisão dos planos de publicação e recuperação — sem execução

Os procedimentos detalhados de [publicação, backup, migrations e rollback da Etapa 4](relatorio-etapa-4-central-logistica-v2.md) permanecem a base. Esta revisão acrescenta as condições obrigatórias abaixo antes de qualquer publicação futura.

| Área | Revisão e ação pendente |
| --- | --- |
| Variáveis básicas | Validar `ENVIRONMENT=production`, `DATABASE_URL`, `SECRET_KEY`, `CORS_ORIGINS`, `APP_IMAGE` fixa e domínio HTTPS no ambiente candidato. Não usar valores de teste e não imprimir configuração com segredos |
| Pósitron | Credenciais somente backend; `TRACKING_SYNC_ENABLED=false` explícito. Os defaults de Settings e Compose ainda habilitam a coleta; sua existência não autoriza utilizá-los. Definir poll/espaçamento/stale/retry após contrato |
| Sankhya | Preservar base URL, CLIENT_ID/SECRET/TOKEN e timeout. Manter campos/unidades de carga vazios até evidência; não promover preenchimento manual ou opções de teste a configuração real |
| Mapas | Preservar provedores/chave backend e limites existentes. Nenhuma homologação Geoapify nova foi executada |
| Workflow Oracle | Dispara em push na main ou execução manual. O passo pós-health executa `python -m app.configure_tracking`, que consulta o provedor, pode criar vínculos e persistir GPS. Isso independe do coletor desligado e precisa ser explicitamente condicionado/suprimido no plano candidato até homologação e autorização de escrita. Não disparar o workflow para homologar |
| Endpoints manuais | Desligar o coletor não bloqueia consultas manuais de rastreamento/histórico/listagem. Evitar tela com atualização automática e controlar os consumidores durante a janela futura |
| Migrations | Cadeia aditiva `20261112_0023` → `20261228_0024` → `20261228_0025` → `20261229_0026`; nenhuma revisão nova nesta etapa. Dockerfile roda upgrade antes do servidor: usar executor único e evitar réplicas concorrentes |
| Backup | Workflow atual não faz backup automático. Antes da publicação futura, backup consistente custom, checksum, roles/grants e volumes necessários; cópia protegida fora do volume original; restauração em banco novo e validação histórica obrigatórias |
| Recuperação | Preferir voltar à imagem anterior mantendo schema aditivo, após smoke test candidato. Restaurar backup somente em banco novo com conciliação de escritas posteriores. Não usar downgrade destrutivo como atalho |
| RPO/RTO e infraestrutura | Responsáveis devem definir e ensaiar tempos, espaço e retenção. Ensaio PostgreSQL local da Etapa 4 não comprova backup/restore nem imagem Docker na topologia de produção |
| Monitoramento | Última tentativa/sucesso, falhas, próxima tentativa e frescor GPS, HTTP 401/429/503, consumo agregado por conta, duração de consultas Sankhya, campos ausentes, crescimento de GPS/auditoria, locks/conexões e latência/5xx; definir responsável e canais antes da publicação |

Checklist pós-publicação preparado: saúde da aplicação e conexão de banco separadamente; revisão Alembic correta; login/perfis e isolamento de acesso; amostra histórica preservada; leitura de Central/rotas/custos; carga desconhecida visível; nenhum teste financeiro fictício em produção; backup/rollback recuperáveis; provedor habilitado somente após quota e aceite, com monitoramento de último sucesso e erros. `/health` continua sendo liveness e não certifica o PostgreSQL. Nenhum item deste checklist foi executado como publicação nesta etapa.

O plano precisa assegurar esses gates antes de acionar o workflow existente. O relatório não afirma que backup, bloqueios automáticos de publicação ou telemetria nova foram implementados. Não foram alterados os arquivos de implantação nem a configuração operacional publicada.

## Pendências, riscos e critérios de encerramento

| Critério da Etapa 5 | Situação | Evidência/condição para conclusão |
| --- | --- | --- |
| Integração real Pósitron | Validada na janela pontual | Autenticação, quatro posições, três vínculos e projeção real isolada |
| Limites de uso e sincronização contínua | **Bloqueado** | Confirmação escrita do fornecedor e dimensionamento agregado por conta, unidade de velocidade/fuso/ambiente |
| Campos/unidades Sankhya | **Parcial / bloqueado para carga** | Identidade/endereço/volumes recebidos; exigir campos/unidades e amostra documental ERP independente |
| Compatibilidade com novos módulos | Parcial | GPS real na Central aprovado; conversões/capacidade em testes aprovadas; carga real completa ainda não disponível |
| Ausência de regressões | Sem falhas detectadas no escopo | Produto inalterado; seis testes focados aprovados; regressão ampla anterior reutilizada |
| Prontidão de publicação | **Não liberada** | Fechar integrações e gates de backup, configuração, workflow, imagem e recuperação; obter aprovação específica |

Não foi identificada nesta janela uma falha funcional que justifique correção de produto. Correções/preparações necessárias antes da publicação são a validação administrativa dos mapeamentos, parametrização contratual da coleta e adequação do procedimento de deploy para não consultar/vincular/persistir automaticamente antes do aceite. Uma nota sem carga homologada não comprova completude da integração física nem a capacidade real cadastrada de toda a frota.

**Conclusão:** a Etapa 5 produziu evidência real suficiente para o fluxo básico de leitura e sua compatibilidade parcial, mas permanece **sem homologação integral e sem prontidão para publicação**. A execução encerra aqui, aguardando as confirmações externas e a aprovação do solicitante antes de push, merge, deploy ou qualquer alteração em banco de produção.
