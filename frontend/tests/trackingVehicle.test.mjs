import assert from 'node:assert/strict'
import { test } from 'node:test'
import { trackingVehicleVariant, trackingVehicleKind, trackingStatusColor, trackingMarkerSize, validTrackingPosition } from '../src/utils/trackingVehicle.ts'

test('approved plates override generic types without changing the registration', () => {
  for (const plate of ['GAW4J82', 'gaw4j82', ' GAW-4J82 ']) assert.equal(trackingVehicleVariant(plate, 'Grande'), 'bongo')
  for (const plate of ['STS6H84', 'sts6h84', ' STS-6H84 ']) assert.equal(trackingVehicleVariant(plate, 'Van'), 'medium')
  assert.equal(trackingVehicleVariant('GAW4J83', 'Grande'), 'large')
  assert.equal(trackingVehicleVariant('', 'Baú', 'Kia Bongo'), 'bongo')
  assert.equal(trackingVehicleVariant(), 'medium')
})

test('free-text vehicle types preserve size classification', () => {
  for (const tipo of ['VAN', 'Furgão', 'Utilitário']) assert.equal(trackingVehicleKind(tipo), 'van')
  for (const tipo of ['Caminhão médio', 'Toco', 'VUC', '3/4', 'Baú']) assert.equal(trackingVehicleKind(tipo), 'medium')
  for (const tipo of ['Caminhão grande', 'Truck', 'Carreta', 'Pesado', 'Baú trucado']) assert.equal(trackingVehicleKind(tipo), 'large')
})

test('unknown or unavailable speed is never presented as movement or stopped', () => {
  assert.equal(trackingStatusColor('EM_MOVIMENTO'), '#16A34A')
  assert.equal(trackingStatusColor('PARADO'), '#2563EB')
  assert.equal(trackingStatusColor('EM_MOVIMENTO', true), '#DC2626')
  assert.equal(trackingStatusColor('SEM_COMUNICACAO', true), '#DC2626')
  for (const status of ['SEM_COMUNICACAO', 'DESCONHECIDO', 'INATIVO', 'SEM_VINCULO', 'AGUARDANDO_POSICAO', 'NOVO_ESTADO']) {
    assert.equal(trackingStatusColor(status), '#9CA3AF')
  }
})

test('invalid coordinates are rejected while valid zero coordinates are retained', () => {
  const position = {latitude: 0, longitude: 0, speed: null, recorded_at: '', address: null}
  assert.equal(validTrackingPosition(position), true)
  assert.equal(validTrackingPosition({...position, latitude: NaN}), false)
  assert.equal(validTrackingPosition({...position, longitude: Infinity}), false)
  assert.equal(validTrackingPosition({...position, latitude: 91}), false)
  assert.equal(validTrackingPosition({...position, longitude: -181}), false)
  assert.equal(validTrackingPosition(null), false)
})

test('zoom scaling remains bounded and preserves relative vehicle sizes', () => {
  for (const kind of ['van', 'bongo', 'medium', 'large']) {
    assert.ok(trackingMarkerSize(19, kind) > trackingMarkerSize(4, kind))
    assert.equal(trackingMarkerSize(30, kind), trackingMarkerSize(19, kind))
    assert.equal(trackingMarkerSize(-10, kind), trackingMarkerSize(4, kind))
  }
  assert.ok(trackingMarkerSize(14, 'large') > trackingMarkerSize(14, 'van'))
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
