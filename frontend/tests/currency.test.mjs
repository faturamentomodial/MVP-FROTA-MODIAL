import assert from 'node:assert/strict'
import { test } from 'node:test'
import { currency } from '../src/utils/currency.ts'

const display=value=>currency(value).replace(/\u00a0/g,' ')

test('financial display keeps cents above the safe Number range',()=>{
  assert.equal(display('999999998000000001.01'),'R$ 999.999.998.000.000.001,01')
  assert.equal(display('-999999998000000001.01'),'-R$ 999.999.998.000.000.001,01')
})

test('financial display preserves negative sub-unit amounts and explicit zero',()=>{
  assert.equal(display('-0.01'),'-R$ 0,01')
  assert.equal(display('0.00'),'R$ 0,00')
  assert.equal(display('100.25'),'R$ 100,25')
})

test('financial display distinguishes unavailable values',()=>{
  assert.equal(display(null),'Indisponível')
  assert.equal(display(undefined),'Indisponível')
})
