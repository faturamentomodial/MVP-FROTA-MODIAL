# Etapa 6 — Publicação e homologação em produção do MODIAL FROTAS V2

Data: 29/12/2026. Branch de trabalho: `feature/central-logistica-v2`.

## Situação

Preparação concluída; publicação e homologação pós-deploy pendentes. Este registro
será atualizado com o resultado observado. Não atesta publicação antes do pipeline.

## Repositório e versão

Main remota verificada por fetch e API GitHub em `07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`.
É ancestral direta da feature, sem alterações concorrentes nem conflitos de integração.
Preservados os commits `eec9977`, `b8e3ad4`, `4bf6542`, `c7f8e93` e `3e82769`.
Os documentos e evidências da Etapa 5 estavam sem commit e integram esta publicação.
Nenhum rebase, amend, force push ou descarte do checkout original foi realizado.
A API informa `main` sem proteção e lista vazia de rulesets; será usado PR para
registrar a integração. PR, merge, commit publicado e resultado do deploy: pendentes.

## Isolamento das pendências

- Compose Oracle usa `TRACKING_SYNC_ENABLED=false` por padrão; servidor fixado em
  `false`. O worker não consulta fornecedores nesse estado.
- Consultas sob demanda da tela de Rastreamento continuam disponíveis, com intervalo
  compartilhado de 60 segundos, superior ao intervalo anterior de 30 segundos.
- Recuperação automática de histórico condicionada ao coletor habilitado; não é
  acrescentada às consultas existentes enquanto a homologação contratual está pendente.
- Histórico solicitado pelo usuário permanece disponível. O pipeline não executa
  descoberta nem vinculação automática de rastreadores, preservando os vínculos existentes.
- Quatro parâmetros de campo/unidade Sankhya fixados vazios no servidor. A consulta
  fiscal homologada permanece; peso e cubagem não são inferidos de quantidade de volumes.
- Gestores mantêm preenchimento manual explícito. Ausência de carga/capacidade gera
  indicadores indisponíveis e alertas; a interface usa “Sequência calculada”, sem
  certificar capacidade ou restrições viárias com dados insuficientes.
- Posições exibem `recorded_at` original; dados antigos recebem estado sem comunicação,
  inclusive na Central, sem substituir o instante GPS pelo horário da consulta.

## Backup, migrations e recuperação

Backup real PostgreSQL custom: `backups/etapa6-20261229T144202Z/production.dump`,
no servidor, 12.276.663 bytes. SHA-256:
`be73015d41837d087426c515a0e182924332cf0bbe8d87c413902eeec5316084`.
Índice do arquivo verificado por `pg_restore --list`; cópia local conferida pelo hash
e restaurada integralmente em PostgreSQL isolado, sem publicar dados em evidências.
Os dados locais ficam em `storage/backups/etapa6/`, ignorado pelo Git; cluster encerrado.

Configuração `.env`, `.release.env`, Compose e Caddyfile preservados com permissões
restritas no mesmo diretório de backup. Imagem anterior:
`modial-frota:07b58c2403a86c02dac7d46a6b0c6508ee0e9e13`, ID
`sha256:23263b3f53d12fee5ed8c1ad12b503d4a99225bb271f495801e970cd2d55cc5a`.
Arquivo de imagem anterior `previous-image.tar`, 82.352.640 bytes, preservado no servidor.

A cópia real passou de `20261112_0023` a `20261229_0026`; migrations aditivas 0024,
0025 e 0026 mantiveram as contagens das 24 tabelas anteriores. Foram criadas
`tracking_sync_state`, `cost_budgets` e `trip_expenses`, além de colunas nullable de veículos.
A aplicação anterior consultou veículos e viagens no schema migrado com sucesso.

O CMD padrão da imagem anterior executa Alembic e não conhece as novas revisões.
O rollback preserva o schema e usa override de comando para iniciar `uvicorn`
diretamente. O override e o comando estão preservados no servidor e documentados em
[isolamento e rollback](evidencias-etapa-6/isolamento-rollback.json). Usar somente
em falha crítica, com a imagem anterior e sua configuração, sem downgrade nem
restauração indiscriminada do banco. Não remover tabelas de custos ou movimentos
registrados após o backup. O retorno da imagem não disponibiliza a interface nova
de custos, embora mantenha seus dados para a correção e retomada da V2.

## Validações anteriores e adicionais

Reutilizados os resultados homologados da Etapa 4 (backend 322/322, frontend 19/19,
build, migrations e restauração isolada) e os seis casos focados da Etapa 5.
Não houve alteração de frontend, dependências ou migrations nesta etapa.

Regressão adicional de rastreamento: 28 casos únicos, 26 aprovados inicialmente e
dois casos de histórico ajustados para habilitar explicitamente o coletor que
pretendem exercitar; ambos aprovados na reexecução. Inclui novo caso que comprova
ausência de consultas em background, continuidade da consulta sob demanda,
respeito ao intervalo e ausência de histórico automático com coletor desativado.
Evidências: [rodada inicial](evidencias-etapa-6/tracking.xml) e
[recuperação com coletor habilitado](evidencias-etapa-6/tracking-recuperacao.xml).
As falhas iniciais eram expectativas dos testes para o modo agora desativado,
não falhas ocultadas nem testes removidos.

A primeira tentativa local de validar migrations manteve uma transação de leitura
aberta no runner, bloqueando o ALTER TABLE da mesma cópia. A consulta foi cancelada
somente no cluster local e o runner passou a usar autocommit nas leituras. A
validação final passou; nenhum bloqueio, cancelamento ou schema de produção foi
afetado. Evidência final: [restauração](evidencias-etapa-6/restauracao.json).

## Deploy e homologação

Pipeline existente: `.github/workflows/deploy-oracle.yml`, acionado pelo merge/push
na main. Não será disparado workflow manual adicional. Migrations de produção,
serviços, health check, logs, módulos e perfis: aguardam execução e serão atualizados.
Endereço operacional: https://modialfrotas.com.br/.

## Pendências e riscos residuais

- Pósitron: cotas contratuais, liberação comercial/ambiente, unidade de velocidade
  e tratamento contratual de timestamp sem offset aguardam fornecedor.
- Sankhya: campos/unidades de peso e cubagem e conferência independente do ERP
  aguardam responsável; entradas manuais exigem informação confiável do gestor.
- A Central lê posições persistidas; com coletor desligado, podem envelhecer até
  uma consulta da tela de Rastreamento. O estado antigo permanece explícito.
- Validação pós-deploy será não destrutiva, sem seed, usuários fictícios, viagens,
  entregas, despesas ou movimentações artificiais em produção.

Parecer final de estabilidade: pendente da observação do deploy e homologação.
