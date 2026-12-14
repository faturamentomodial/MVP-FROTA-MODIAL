import assert from 'node:assert/strict'
import { test } from 'node:test'
import { hasBlueTrackingBody, trackingVehicleKind } from '../src/utils/trackingVehicle.ts'

test('the Bongo blue body is selected by plate regardless of formatting', () => {
  for (const plate of ['GAW4J82', 'gaw4j82', ' GAW-4J82 ']) assert.equal(hasBlueTrackingBody(plate), true)
  for (const plate of ['ABC1D23', 'GAW4J83', '']) assert.equal(hasBlueTrackingBody(plate), false)
  assert.equal(hasBlueTrackingBody(), false)
})

test('free-text vehicle types select the corresponding top-view marker', () => {
  for (const tipo of ['VAN', 'Furgão', 'Utilitário']) assert.equal(trackingVehicleKind(tipo), 'van')
  for (const tipo of ['Caminhão médio', 'Toco', 'VUC', '3/4', 'Baú']) assert.equal(trackingVehicleKind(tipo), 'medium')
  for (const tipo of ['Caminhão grande', 'Truck', 'Carreta', 'Pesado', 'Baú trucado']) assert.equal(trackingVehicleKind(tipo), 'large')
})

test('known van models work with generic types and older tracking responses', () => {
  assert.equal(trackingVehicleKind('Baú', 'Iveco Daily 35-160'), 'van')
  assert.equal(trackingVehicleKind(undefined, 'Renault Master'), 'van')
  assert.equal(trackingVehicleKind('Baú', 'Mercedes-Benz Accelo 1016'), 'medium')
  assert.equal(trackingVehicleKind('Baú', 'Volkswagen Delivery 11.180'), 'medium')
  assert.equal(trackingVehicleKind(), 'medium')
})

test('explicit truck sizes take precedence over model-name hints', () => {
  assert.equal(trackingVehicleKind('Caminhão médio', 'Iveco Daily'), 'medium')
  assert.equal(trackingVehicleKind('Caminhão grande', 'Iveco Daily'), 'large')
})
