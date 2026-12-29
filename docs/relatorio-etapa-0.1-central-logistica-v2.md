# Etapa 0.1 — Saneamento e homologação da baseline técnica

Data: 28/12/2026. Projeto: MODIAL FROTAS. Referência inicial: branch `main`, commit `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`.

## Escopo e preservação

Investigação das quatro falhas históricas, correção das causas demonstradas, revisão do roteirizador presente no checkout e validação técnica. Durante a execução inicial, nenhum commit, push, merge ou deploy foi realizado. Nenhuma conexão com banco de produção foi utilizada. A autorização posterior para commit está registrada ao final deste relatório.

No recebimento, havia alterações locais em `backend/app/services/tracking.py`, `backend/tests/test_tracking.py` e `docs/rastreamento.md`. Esses arquivos foram mantidos sem edições desta etapa e seus testes foram incluídos na validação. A revisão de roteirização refere-se à implementação disponível na referência acima: não havia um diff local separado de refatoração do roteirizador. Consultado, o solicitante informou não saber indicar um arquivo ou commit específico; não se atesta uma refatoração externa ao checkout analisado.

Os diffs binários desses três arquivos antes/depois são idênticos: SHA-256 `76f2eb4ff6d12be7c3d09f42ef23bc04f88d664606a05457067d8ddb2a5d4547`. O banco SQLite descartável `backend/test_fleet.db` é recriado pela fixture preexistente durante a suíte.

## Investigação individual das quatro falhas

As ocorrências constavam em `docs/tempo-real.md` e `docs/geoapify-configuration.md`. A reprodução inicial utiliza o checkout recebido, incluindo as alterações locais preexistentes. O histórico fornece evidência independente da regra funcional: `git show b3d892a -- backend/app/api/users.py backend/tests/test_users.py` mostra a restrição da gestão de usuários a MASTER e o acesso de cada perfil ao próprio login. Os três testes antigos não acompanharam essa mudança.

| Falha | Causa raiz e classificação | Correção |
| --- | --- | --- |
| `test_master_full_panel_access_and_user_management` | **Teste — preparação desatualizada.** Tentava criar MASTER com credenciais ADMIN; `create_manager` depende de `require_master`, logo a API responde corretamente 403 antes de testar o acesso do MASTER. A desativação final também usava ADMIN. | Preparação e desativação executadas com a fixture MASTER compartilhada. Mantidas as expectativas de criação 201, acesso ao painel, gerenciamento de outro usuário e rejeição da sessão desativada. |
| `test_purchasing_permissions` | **Teste — preparação e contrato de leitura desatualizados.** Criação/edição de terceiros usava ADMIN. Após superar esse bloqueio, havia outra expectativa antiga: negar `GET /api/users` a COMPRAS, embora o contrato atual retorne somente a própria conta. | Gestão executada por MASTER. Verificação explícita de resposta 200 contendo exclusivamente o ID da conta de Compras. Mantidas as negativas de criação, vinculação de rastreador e acesso aos demais módulos administrativos. |
| `test_role_changes_apply_to_existing_sessions` | **Teste — ator sem autorização.** O fluxo parava ao criar a conta como ADMIN e também tentava alterar perfis/status de terceiros como ADMIN. Isso impedia avaliar a atualização das permissões de um token já emitido. | Gestão feita por MASTER; mantidos os resultados funcionais: promoção libera painel, rebaixamento bloqueia painel, alteração do próprio perfil é rejeitada com 400 e desativação invalida a sessão com 401. |
| `test_purchasing_can_read_map_without_management_access` | **Teste — mock incompatível com a integração interna.** Substituía `route_planning.geocode` por função que só recebia `address`; `dual_geocoding.lookup` chama essa função com `fetch=...`, provocando `TypeError`. | Simulação transferida para `_geocode_exact`, a fronteira com o provedor. O fluxo real de variantes, cache e callback permanece exercitado sem rede. Mantidas as verificações de leitura, escrita proibida e autenticação. |

Nenhuma das quatro exige alterar as regras de autorização da aplicação. A alteração da expectativa de consulta do próprio login decorre da regra comprovada no histórico e já coberta por `test_non_master_can_only_manage_own_login`, e não da tentativa de aceitar um resultado arbitrário. Nenhum teste foi desabilitado, marcado como falha esperada ou removido.

## Revisão do roteirizador

Foram inspecionados `route_planning`, as APIs de planos/templates, `task_routing`, os contratos de entrada e os testes relacionados.

1. **Duplicação comprovada:** a API de templates reimplementava a heurística de vizinho mais próximo para mais de dez paradas, embora `route_planning.optimal_order` já execute exatamente essa regra, inclusive o desempate por índice. A cópia foi removida e a API passou a chamar a função compartilhada em ambos os tamanhos. O circuito exato até dez paradas, a heurística acima desse limite, a ordem manual e o tratamento do endereço de retorno permanecem os mesmos.
2. **Defeito de código no metadado do provedor:** `task_routing.insert_task` gravava literalmente `provider='osrm'`, mesmo ao calcular por Geoapify. Agora registra `settings.routes_router_provider`, consistente com as APIs de planos e templates. A correção não muda o algoritmo nem o cálculo do percurso.
3. **Cobertura adicional:** testes de API para dez e onze paradas com empates, preservação de todas as paradas e retorno distinto; teste de inserção de tarefas parametrizado para OSRM e Geoapify nos estados PENDENTE, EM_ENTREGA e ENTREGUE; oráculo independente por enumeração de circuitos assimétricos de uma a sete paradas e verificações de desempate em 10, 11 e 100 paradas. O oráculo valida também que a matriz de entrada não é modificada.

Não foram introduzidos um novo motor de otimização, funções intermediárias sem uso ou mudanças nos contratos de negócio. Os testes existentes continuam verificando confirmação, revisão concorrente, falha do provedor, atomicidade e preservação das entregas já atendidas.

A busca de referências confirmou que `insert_task` e `resolve_task_stop` continuam chamados pela API de tarefas, que `write_template`/`execution_output` continuam usados pelos endpoints e que o router de templates permanece registrado no router principal. A verificação de duplicação foi restrita às áreas modificadas e à função compartilhada; não representa uma limpeza indiscriminada do repositório.

## Arquivos alterados nesta etapa

| Arquivo | Finalidade |
| --- | --- |
| `backend/tests/conftest.py` | Disponibilizar a fixture MASTER já existente para os demais módulos, com login validado pelo helper comum. |
| `backend/pytest.ini` | Configurar uma pasta temporária descartável do próprio projeto, já coberta pelo `.gitignore`, sem depender do diretório compartilhado do Windows com acesso negado. |
| `backend/tests/test_users.py` | Remover a definição local da fixture movida para `conftest.py`; verificações funcionais preservadas. |
| `backend/tests/test_master_role.py` | Usar o ator autorizado na criação e desativação. |
| `backend/tests/test_purchasing_role.py` | Corrigir ator de gestão e validar leitura exclusiva do próprio login. |
| `backend/tests/test_purchasing_route_map.py` | Corrigir a fronteira simulada da geocodificação. |
| `backend/app/api/route_templates.py` | Reutilizar a heurística compartilhada. |
| `backend/app/services/task_routing.py` | Registrar o provedor efetivamente configurado. |
| `backend/tests/test_route_templates.py` | Cobrir os limites de dez e onze paradas e retorno distinto. |
| `backend/tests/test_route_plans.py` | Comparar o otimizador com um oráculo independente em 87 cenários. |
| `backend/tests/test_tasks.py` | Validar os dois provedores na inserção operacional de tarefas. |
| `docs/relatorio-etapa-0.1-central-logistica-v2.md` | Registrar diagnóstico, validação e parecer para aprovação. |

## Validação e resultados comparativos

| Verificação | Antes | Depois |
| --- | --- | --- |
| Backend completo | 219 aprovados, 4 falhas, 3 erros de preparação; 226 casos; 993,03 s | **232/232 aprovados**, zero falhas, erros ou ignorados; 523,33 s; código de saída 0 |
| Quatro falhas históricas | Três respostas 403 em criação e um `TypeError` de mock | **4/4 aprovados** tanto na rodada focada quanto na execução completa final |
| Rodada complementar focada | Não executada antes das correções | 31/31 aprovados em 72,08 s, sem falhas, erros ou ignorados |
| Frontend completo | 12/12 aprovados | 12/12 aprovados; zero ignorados |
| Build de produção (`tsc -b && vite build`) | Aprovado | Aprovado, código de saída 0 |
| Migrations PostgreSQL 16.16 isolado | Sem execução registrada nesta etapa antes das correções | Três cenários aprovados, revisão `20261112_0023` |
| Oráculo independente de roteirização | Não havia essa cobertura | 87 cenários aprovados; incorporados à suíte |
| Código obsoleto/duplicado nas áreas alteradas | Heurística duplicada na API e fixture MASTER restrita a um módulo | Verificação sintática de dez arquivos aprovada; zero novas funções de produção; uma única implementação da heurística nas três áreas de roteirização; fixture compartilhada sem cópia local; `git diff --check` aprovado |

O aumento de 226 para 232 casos corresponde a seis casos coletados adicionais: dois limites de templates, um teste de oráculo de circuitos e três combinações adicionais do provedor Geoapify na inserção de tarefas. Os 87 cenários do oráculo pertencem a um único teste e não são somados artificialmente ao total de casos. Os relatórios JUnit confirmam `failures=0`, `errors=0` e `skipped=0` nas rodadas final e complementar. **Aprovação dos testes aplicáveis: 100%.**

Os três erros adicionais da reprodução inicial foram `PermissionError: [WinError 5]` ao acessar `%TEMP%/pytest-of-MODIAL`, afetando `test_spa_routes_keep_api_and_missing_assets_as_errors`, `test_previous_application_accepts_distribution_revision` e `test_maintenance_migration_preserves_original_rows`. Até a leitura de ACL dessa pasta retornou `UnauthorizedAccessException`. **Classificação: ambiente/configuração do diretório temporário**, separada das quatro falhas históricas. Primeiro foi verificado o isolamento com `--basetemp`; depois essa configuração foi incorporada ao novo `backend/pytest.ini`, com `addopts = --basetemp=.pytest-tmp-local`. A execução final usa a configuração padrão do projeto, sem precisar dessa opção na linha de comando. A pasta não existia antes desta etapa e está abrangida pelo padrão `.pytest-tmp-*/` do `.gitignore`. Os testes continuam habilitados e os ACLs do Windows não foram alterados.

Uma execução intermediária obteve **230 aprovações e duas falhas nos testes novos** em 425,01 s. Ambas eram comparações entre o pedido bruto e o objeto persistido, ao qual o contrato existente `Point` acrescenta `pickup_volume: null`. Os novos testes foram corrigidos para comparar o estado integral persistido antes/depois da otimização, mantendo as verificações de ordem e geometria contra os pontos solicitados. A aplicação não foi modificada para eliminar essa diferença de serialização. Essa execução está preservada em `backend-intermediate.log/xml` e não é usada como resultado final.

Comandos de validação (PowerShell, a partir dos diretórios indicados):

```powershell
# backend — reprodução inicial, antes das edições
.venv/Scripts/python.exe -m pytest -q --junitxml="$env:TEMP/modial-etapa-0.1/backend-before.xml"

# backend — validação final, usando o pytest.ini do projeto
.venv/Scripts/python.exe -u -m pytest -v --junitxml="$env:TEMP/modial-etapa-0.1/backend-after.xml"

# frontend — executados antes e depois
npm test
npm run build

# raiz — revisão de integridade do diff
git diff --check
```

A rodada complementar executou os módulos `test_users`, `test_master_role`, `test_purchasing_role`, `test_purchasing_route_map` e os casos específicos de fronteira do otimizador, recálculo de tarefas nos dois provedores, oráculo de circuitos, recuperação de posições por histórico, preservação de posições quando o histórico falha, SPA, rollback de migrations, migration de manutenção, revogação de perfil/sessão e invalidação em outro processo/abas. Usou um diretório temporário separado para não compartilhar arquivos descartáveis com a rodada completa.

As evidências locais estão em `%TEMP%/modial-etapa-0.1`: `backend-before.log/xml`, `backend-intermediate.log/xml`, `backend-after.log/xml`, `backend-focused.log/xml`, `backend-focused-exit.txt`, `backend-exit.txt`, `frontend-before.log`, `frontend-after.log`, `build-before.log`, `build-after.log`, `frontend-exit.txt`, `postgres-migrations.log`, `verify_postgres.py`, `routing-oracle.log`, `check_routing.py`, `static-checks.log`, `check_modified_code.py` e os patches de preservação local. Os scripts auxiliares estão fora do código da aplicação; não se tornaram novas dependências ou funções de negócio.

## PostgreSQL isolado

O Docker instalado respondeu `Docker Desktop is unable to start`. A validação foi executada com binários locais PostgreSQL 16.16, em um cluster novo sob `%TEMP%/modial-etapa-0.1/pgdata`, com escuta exclusiva em `127.0.0.1:55439`, usuário `etapa01` e banco `baseline_etapa01`. Não foi utilizado o diretório de dados de outra aplicação.

Foram aprovados: instalação vazia até `20261112_0023`, presença das 21 tabelas dos modelos e respectivas colunas, nova execução de `upgrade head` preservando o veículo de controle e ciclo `downgrade 20260922_0002` / `upgrade head` preservando ID, placa, modelo e quilometragem desse veículo. A validação não equivale a executar toda a suíte funcional sobre PostgreSQL nem a validar um backup real de produção.

O cluster exclusivo foi encerrado após a verificação, com `pg_ctl -D <diretório exclusivo> -m fast -w stop`; o log confirmou o encerramento. Não houve criação de serviço do Windows ou instalação global de PostgreSQL.

## Riscos, pendências e parecer

Limites e avisos reais da validação:

- O build aprovado é `npm run build` do frontend. Continua o aviso preexistente do Vite sobre chunks maiores que 500 kB; não houve erro de TypeScript ou falha de build. Não foi introduzida uma refatoração de bundles nesta etapa.
- Permanecem avisos de depreciação de Starlette/AnyIO e da configuração legada `prepend_sys_path` do Alembic. A atualização dessas dependências/configurações não foi misturada ao saneamento das falhas funcionais.
- A suíte funcional utiliza SQLite e provedores simulados. As migrations foram executadas em PostgreSQL real isolado; isso não atesta toda a suíte funcional em PostgreSQL nem conectividade/credenciais de serviços externos reais. Nenhum erro externo de provedor foi simplesmente ignorado para obter aprovação.
- A revisão do roteirizador mantém o circuito exato até dez paradas e a heurística acima desse limite; não promete ótimo global para roteiros maiores. As restrições de caminhões e a revisão humana continuam tratadas pelo contrato e aviso existentes.
- O diretório temporário padrão do Windows continua com acesso negado; o projeto passou a possuir configuração própria de isolamento para os arquivos descartáveis do pytest, sem alteração dos ACLs do diretório compartilhado. A execução final comprovou o funcionamento dessa configuração sem opção manual de `basetemp`.

**Parecer técnico: favorável à homologação da baseline no escopo desta etapa, pendente da aprovação explícita do solicitante.** Todas as validações solicitadas foram concluídas e não há falha de teste aplicável aceita como exceção ou pendência impeditiva aberta. Os avisos e limites acima não foram ocultados nem transformados em testes ignorados.

A branch `main` continua apontando para `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`. No fechamento da validação inicial, as alterações permaneciam somente na árvore de trabalho, sem commit, push, merge, deploy ou alteração no banco de produção. As três alterações locais preexistentes permanecem idênticas às recebidas. **A homologação aguarda aprovação do solicitante; a Etapa 1 não foi iniciada e não será iniciada automaticamente.**

## Registro da autorização posterior para commit

Após a apresentação dos resultados, o solicitante autorizou: “faça o commit”. As alterações exclusivas desta etapa são registradas na branch `etapa-0.1-baseline-tecnica`, preservando a referência da `main`. As alterações preexistentes em `backend/app/services/tracking.py`, `backend/tests/test_tracking.py` e `docs/rastreamento.md` permanecem locais, fora do commit.

Os resultados de 232 testes completos e 31 complementares referem-se à árvore validada, que inclui essas alterações locais de rastreamento. O commit não incorpora esses três arquivos. Não há autorização para push, merge, deploy ou início da Etapa 1 nesta solicitação.
