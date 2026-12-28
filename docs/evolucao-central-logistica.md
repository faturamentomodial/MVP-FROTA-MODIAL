# Evolução da central logística — plano técnico

Escopo aprovado em 28/12/2026: central em tempo real, otimização de paradas para
**um veículo escolhido pelo gestor** e custos previstos/realizados por viagem.
A distribuição automática de cargas entre veículos e custos fixos patrimoniais
(depreciação, seguro e salários fixos) não fazem parte desta entrega.

## Regras de arquitetura

- Uma única regra por domínio. Compartilhar o sequenciador de rotas entre
  planos avulsos, estabelecidos e tarefas; preservar os contratos existentes.
- A central operacional é uma projeção de leitura das viagens, notas, ocorrências,
  planejamento e posições existentes. Não criar uma segunda entidade de viagem.
- Extrair componentes já usados no mapa e nas viagens quando houver uso real;
  manter uma única forma de renderizar estados e posições.
- Custos calculados no serviço de domínio do backend, com Decimal e valores
  monetários persistidos em centavos ou NUMERIC. O frontend apresenta valores;
  não replica as regras financeiras.
- Sem código morto, funções não chamadas, APIs paralelas de compatibilidade sem
  consumidor, dependências não utilizadas ou dados simulados na produção.
- Não misturar migrações destrutivas ou refatorações não relacionadas à entrega.
- Todas as mudanças seguem os perfis de acesso, auditoria, revisão transacional
  e eventos em tempo real já existentes.

## Etapa 0 — base e regressão

1. Clonar a branch de trabalho e registrar o SHA, dependências e baseline.
2. Rodar toda a suíte de backend e frontend, build e migrações em PostgreSQL
   descartável; documentar falhas pré-existentes.
3. Consolidar a lógica comum de ordenação das rotas.
4. Verificar invariância dos contratos, inclusive retorno em endereço diferente,
   ordem manual e rotas com mais de dez paradas.

A extração inicial do sequenciador já possui testes unitários independentes
do provedor. A suíte completa ainda exige o checkout e as dependências reais.

## Etapa 1 — central de operações em tempo real

- Tela administrativa com frota, placa, motorista, andamento da viagem,
  entregas/coletas restantes, ocorrências, último GPS e qualidade da posição.
- Consultas de leitura agrupadas, sem requisição por veículo ou por nota.
- Reaproveitar os tópicos/infraestrutura de atualização existentes.
- Coletor Pósitron independente da tela, com intervalo configurável respeitando
  limites confirmados do fornecedor, exclusão mútua entre processos, timeout,
  retentativas com backoff, persistência idempotente e diagnóstico da última
  sincronização. Nunca inventar localização nem confundir consulta com GPS.
- Previsão de chegada/retorno somente com dados suficientes; sinalizar estimativa
  e indisponibilidade.
- Filtros por veículo, motorista, data e status; navegação para viagem e ocorrência.
- Manter as permissões existentes. Gestor e Master acessam a central; acesso dos
  demais perfis só após validação de necessidade e de campos permitidos.

Aceite: com a tela fechada a coleta continua; reconexão atualiza o painel sem
duplicar posições; informação antiga é sinalizada; falha do fornecedor não
apaga posição anterior; usuário sem permissão não lê dados restritos.

## Etapa 2 — roteirizador inteligente

- Gestor escolhe um veículo e vincula motorista; sistema otimiza paradas e propõe
  a sequência para confirmação humana.
- Estender o cadastro de veículos com capacidade em kg/m³, quando conhecida;
  importar peso/cubagem das notas do Sankhya quando disponíveis, sem inventar
  valores ausentes. Campos manuais auditáveis podem complementar informações.
- Respeitar entrega/coleta, origem/retorno, duração de atendimento, janelas de
  horário e capacidade cumulativa. Restrições conhecidas devem impedir uma
  sugestão inviável ou exigir correção explícita.
- Uma camada de restrições e um sequenciador, mantendo rotas avulsas,
  estabelecidas e tarefas como consumidores. Não criar novo roteirizador
  desconectado do atual.
- Distância e duração são estimativas. Não afirmar que o provedor considera
  restrições viárias de caminhões quando o contrato não as suporta.
- Exibir dados faltantes, motivo de inviabilidade e edição manual, sem sobrescrever
  rota confirmada ou em andamento. Não otimizar automaticamente em produção.

Aceite: notas não desaparecem nem se duplicam; capacidade e horários são
respeitados ou explicitamente não verificados; rota manual continua possível;
alterações concorrentes são rejeitadas; todas as rotas utilizam o serviço comum.

## Etapa 3 — custos por viagem

- Vincular orçamento e despesas realizadas à viagem existente (e manter o
  vínculo histórico do orçamento com a revisão do planejamento, quando houver).
- Categorias: combustível, pedágio, horas extras, ajudante e outras despesas.
- Previsão de combustível = km previstos / consumo previsto * preço previsto.
  Dados ausentes permanecem desconhecidos, não são zero nem estimados
  silenciosamente. Registro real usa valores comprovados; não confundir
  abastecimento do tanque com consumo efetivo da viagem.
- Exibir previsto, realizado, diferença, custo por km e por entrega concluída
  (sinalizar denominador indisponível). Não calcular custo total fixo do veículo.
- Lançamentos validados, auditados e vinculados à viagem; expandir permissões
  dos motoristas somente se aprovado. Nenhuma alteração financeira no Sankhya.
- Evitar somar manutenção histórica como despesa da viagem sem vínculo explícito.
- Uma única fonte de cálculo e arredondamento; não duplicar cálculos em React.

Aceite: precisão monetária, edição concorrente sem perda, viagem histórica
preservada, acesso restrito; valores ausentes diferenciados de zero; testes de
regressão para despesas, revisões e totais.

## Gates de entrega

- Testes novos por regra e casos de erro; backend completo, frontend, build,
  migração nova e atualização em PostgreSQL descartável.
- Inspeção de imports, endpoints, componentes e funções sem consumidores;
  revisar duplicidade no domínio modificado com justificativa de cada abstração.
- Validar interface desktop/mobile e acessos Master/Gestor/Motorista/Compras.
- Nenhum merge na main, deploy ou alteração de banco operacional antes de
  homologação e autorização expressa.
