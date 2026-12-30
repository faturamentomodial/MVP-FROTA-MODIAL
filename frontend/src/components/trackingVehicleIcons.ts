import van from '../assets/tracking/van-expert.webp'
import bongo from '../assets/tracking/bongo.webp'
import medium from '../assets/tracking/light-truck.webp'
import large from '../assets/tracking/large-truck-isometric.webp'
import type { TrackingVehicleVariant } from '../utils/trackingVehicle'

export const trackingVehicleIcons: Record<TrackingVehicleVariant, {src: string; label: string}> = {
  van: {src: van, label: 'Van'},
  bongo: {src: bongo, label: 'Bongo'},
  medium: {src: medium, label: 'Caminhão de baú'},
  large: {src: large, label: 'Caminhão grande'},
}
