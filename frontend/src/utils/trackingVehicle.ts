export type TrackingVehicleKind = 'van' | 'medium' | 'large'

const normalize = (value: string) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

// This vehicle's blue cargo body is independent of its registered type.
export function hasBlueTrackingBody(placa = ''): boolean {
  return placa.toUpperCase().replace(/[^A-Z0-9]/g, '') === 'GAW4J82'
}

// The vehicle type is free text. Prefer an explicit size, then known van models.
export function trackingVehicleKind(tipo = '', modelo = ''): TrackingVehicleKind {
  const type = normalize(tipo)
  if (/\b(grande|pesado|truck|carreta|cavalo|bitrem|rodotrem|trucado|tracado)\b/.test(type)) return 'large'
  if (/\b(medio|toco|vuc|3\/4)\b/.test(type)) return 'medium'
  if (/\b(van|furgao|utilitario)\b/.test(type)) return 'van'
  if (/\b(sprinter|ducato|daily|master|fiorino|transit|boxer|jumper|kombi|expert|scudo)\b/.test(normalize(modelo))) return 'van'
  return 'medium'
}
