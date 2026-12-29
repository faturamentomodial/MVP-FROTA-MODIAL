import assert from 'node:assert/strict'
import { test } from 'node:test'
import { canAccess } from '../src/utils/access.ts'

test('Master and Gestor can access the operations center',()=>{
  for(const role of ['MASTER','ADMIN']) assert.equal(canAccess(role,'/admin/central-operacoes'),true)
})
test('Purchasing cannot access the operations center even by a direct URL',()=>{
  assert.equal(canAccess('COMPRAS','/admin/central-operacoes'),false)
})
test('Drivers cannot access the operations center',()=>{
  assert.equal(canAccess('MOTORISTA','/admin/central-operacoes'),false)
})
test('Existing purchasing tracking and trip permissions remain available',()=>{
  for(const path of ['/admin/rastreamento','/admin/viagens/1','/admin/tarefas']) assert.equal(canAccess('COMPRAS',path),true)
})
