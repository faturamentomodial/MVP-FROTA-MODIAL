export type TrackingVehicleKind = 'van' | 'medium' | 'large'

const normalize = (value: string) => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

export type TrackingVehicleVariant = TrackingVehicleKind | 'bongo'

// Approved visual overrides only; never change the registered model/type.
export function trackingVehicleVariant(placa = '', tipo = '', modelo = ''): TrackingVehicleVariant {
  const plate = placa.toUpperCase().replace(/[^A-Z0-9]/g, '')
  if (plate === 'GAW4J82') return 'bongo'
  if (plate === 'STS6H84') return 'medium'
  const kind = trackingVehicleKind(tipo, modelo)
  return kind === 'medium' && /\bbongo\b/.test(normalize(modelo)) ? 'bongo' : kind
}

export const trackingStatusLabels: Record<string, string> = {
  SEM_VINCULO: 'Sem rastreador vinculado', INATIVO: 'Rastreamento inativo',
  AGUARDANDO_POSICAO: 'Aguardando primeira posição', SEM_COMUNICACAO: 'GPS desatualizado',
  ATUALIZADA: 'GPS atualizado',
  EM_MOVIMENTO: 'Em movimento', PARADO: 'Parado', DESCONHECIDO: 'Velocidade indisponível',
}

export function trackingStatusColor(status: string, activeOccurrence = false): string {
  if (activeOccurrence) return '#DC2626'
  if (status === 'EM_MOVIMENTO') return '#16A34A'
  if (status === 'PARADO') return '#2563EB'
  return '#9CA3AF'
}

export interface TrackingPosition {
  latitude: number; longitude: number; recorded_at: string; speed: number | null; address: string | null
}

export function validTrackingPosition(position: TrackingPosition | null | undefined): position is TrackingPosition {
  return !!position && Number.isFinite(position.latitude) && Number.isFinite(position.longitude)
    && Math.abs(position.latitude) <= 90 && Math.abs(position.longitude) <= 180
}

export function trackingMarkerSize(zoom: number, variant: TrackingVehicleVariant): number {
  const base = variant === 'large' ? 88 : variant === 'van' ? 76 : 80
  return Math.round(base * Math.max(.65, Math.min(1.15, .65 + (zoom - 5) * .045)))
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
