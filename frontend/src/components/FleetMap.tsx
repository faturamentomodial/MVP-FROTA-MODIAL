import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { trackingVehicleIcons } from './trackingVehicleIcons'
import { trackingMarkerSize, trackingStatusColor, trackingStatusLabels, trackingVehicleVariant, validTrackingPosition } from '../utils/trackingVehicle'
import type { TrackingPosition, TrackingVehicleVariant } from '../utils/trackingVehicle'

export interface FleetMapVehicle {
  vehicle_id: number; placa: string; modelo: string; tipo?: string; status: string
  driver_name: string | null; position: TrackingPosition | null
  activeOccurrence?: boolean
}

interface Props {
  vehicles: FleetMapVehicle[]; selected?: number; history?: TrackingPosition[]
  onSelect: (id: number) => void; viewportKey?: string
  plannedGeometry?: {coordinates: number[][]} | null
}
export type GPSPosition = TrackingPosition
export type MapVehicle = FleetMapVehicle
export { trackingStatusLabels as trackingLabels } from '../utils/trackingVehicle'
export { trackingVehicleIcons as vehicleIcons } from './trackingVehicleIcons'
const noHistory: TrackingPosition[] = []
interface MarkerEntry {
  marker: L.Marker; variant: TrackingVehicleVariant; signature: string; frame?: number
}

function vehicleIcon(vehicle: FleetMapVehicle, selected: boolean, size: number): L.DivIcon {
  const variant = trackingVehicleVariant(vehicle.placa, vehicle.tipo, vehicle.modelo)
  const icon = trackingVehicleIcons[variant]
  const root = document.createElement('div')
  root.className = `fleet-marker${selected ? ' is-selected' : ''}`
  root.style.setProperty('--vehicle-size', `${size}px`)
  const visual = document.createElement('div')
  visual.className = 'fleet-marker-visual'
  const image = document.createElement('img')
  image.src = icon.src
  image.alt = ''
  image.draggable = false
  const dot = document.createElement('span')
  dot.className = 'fleet-marker-status'
  dot.style.backgroundColor = trackingStatusColor(vehicle.status, vehicle.activeOccurrence)
  dot.title = `${vehicle.activeOccurrence ? 'Ocorrência ativa · ' : ''}${trackingStatusLabels[vehicle.status] || vehicle.status}`
  visual.append(image, dot)
  const label = document.createElement('span')
  label.className = 'fleet-marker-plate'
  label.textContent = vehicle.placa
  root.append(visual, label)
  return L.divIcon({className: 'tracking-vehicle-marker', html: root,
    iconSize: [size, size], iconAnchor: [size / 2, size / 2], popupAnchor: [0, -size / 2]})
}

function moveMarker(entry: MarkerEntry, target: L.LatLngTuple, animate: boolean, onFrame: () => void) {
  if (entry.frame !== undefined) cancelAnimationFrame(entry.frame)
  const start = entry.marker.getLatLng()
  if (!animate || start.equals(L.latLng(target))) {
    entry.marker.setLatLng(target)
    entry.frame = undefined
    return
  }
  const began = performance.now()
  const tick = (now: number) => {
    const progress = Math.min(1, (now - began) / 700)
    const eased = progress * (2 - progress)
    entry.marker.setLatLng(progress === 1 ? target
      : [start.lat + (target[0] - start.lat) * eased, start.lng + (target[1] - start.lng) * eased])
    onFrame()
    if (progress < 1) entry.frame = requestAnimationFrame(tick)
    else entry.frame = undefined
  }
  entry.frame = requestAnimationFrame(tick)
}

export function FleetMap({vehicles, selected, history = noHistory, onSelect, viewportKey = '', plannedGeometry}: Props) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map>()
  const markers = useRef(new Map<number, MarkerEntry>())
  const historyLayer = useRef<L.Polyline>()
  const plannedLayer = useRef<L.Polyline>()
  const plannedKey = JSON.stringify(plannedGeometry?.coordinates || [])
  const select = useRef(onSelect)
  select.current = onSelect
  const props = useRef({vehicles, selected})
  props.current = {vehicles, selected}
  const lastViewport = useRef('')
  const layoutFrame = useRef<number>()
  const layout = useRef<() => void>(() => {})

  // Keep real coordinates unchanged; only hide colliding labels, selected first.
  layout.current = () => {
    const instance = map.current
    if (!instance) return
    const occupied: DOMRect[] = []
    const ordered = [...markers.current.entries()].sort(([a], [b]) =>
      Number(b === props.current.selected) - Number(a === props.current.selected) || a - b)
    for (const [, entry] of ordered) {
      const root = entry.marker.getElement()
      const plate = root?.querySelector<HTMLElement>('.fleet-marker-plate')
      if (!root || !plate) continue
      plate.style.visibility = 'visible'
      const rect = plate.getBoundingClientRect()
      const overlaps = occupied.some(other => rect.left < other.right + 4 && rect.right + 4 > other.left
        && rect.top < other.bottom + 4 && rect.bottom + 4 > other.top)
      plate.style.visibility = overlaps ? 'hidden' : 'visible'
      if (!overlaps) occupied.push(rect)
    }
  }
  const scheduleLayout = () => {
    if (layoutFrame.current !== undefined) return
    layoutFrame.current = requestAnimationFrame(() => {layoutFrame.current = undefined; layout.current()})
  }

  useEffect(() => {
    if (!container.current) return
    const instance = L.map(container.current).setView([-14.2, -51.9], 4)
    map.current = instance
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
    }).addTo(instance)
    const resize = new ResizeObserver(() => {instance.invalidateSize(); scheduleLayout()})
    resize.observe(container.current)
    const updateZoom = () => {
      for (const vehicle of props.current.vehicles) {
        const entry = markers.current.get(vehicle.vehicle_id)
        if (!entry) continue
        entry.marker.setIcon(vehicleIcon(vehicle, props.current.selected === vehicle.vehicle_id,
          trackingMarkerSize(instance.getZoom(), entry.variant)))
      }
      scheduleLayout()
    }
    instance.on('zoomend', updateZoom)
    instance.on('moveend resize', scheduleLayout)
    return () => {
      resize.disconnect()
      if (layoutFrame.current !== undefined) cancelAnimationFrame(layoutFrame.current)
      layoutFrame.current = undefined
      for (const entry of markers.current.values()) if (entry.frame !== undefined) cancelAnimationFrame(entry.frame)
      markers.current.clear()
      historyLayer.current = undefined
      plannedLayer.current = undefined
      lastViewport.current = ''
      instance.remove()
      map.current = undefined
    }
  }, [])

  useEffect(() => {
    const instance = map.current
    if (!instance) return
    const visible = vehicles.filter(v => validTrackingPosition(v.position))
    const ids = new Set(visible.map(v => v.vehicle_id))
    for (const [id, entry] of markers.current) {
      if (ids.has(id)) continue
      if (entry.frame !== undefined) cancelAnimationFrame(entry.frame)
      entry.marker.remove()
      markers.current.delete(id)
    }
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    for (const v of visible) {
      const position = v.position!
      const point: L.LatLngTuple = [position.latitude, position.longitude]
      const variant = trackingVehicleVariant(v.placa, v.tipo, v.modelo)
      const descriptor = trackingVehicleIcons[variant]
      const signature = JSON.stringify([v.placa, variant, v.status, v.activeOccurrence, selected === v.vehicle_id, instance.getZoom()])
      const title = `${v.placa} · ${descriptor.label} · ${v.activeOccurrence ? 'Ocorrência ativa · ' : ''}${trackingStatusLabels[v.status] || v.status}`
      let entry = markers.current.get(v.vehicle_id)
      if (!entry) {
        const marker = L.marker(point, {title, alt: title,
          icon: vehicleIcon(v, selected === v.vehicle_id, trackingMarkerSize(instance.getZoom(), variant))})
          .on('click', () => select.current(v.vehicle_id)).addTo(instance)
        entry = {marker, signature, variant}
        markers.current.set(v.vehicle_id, entry)
      } else {
        moveMarker(entry, point, !reducedMotion, scheduleLayout)
        if (entry.signature !== signature) entry.marker.setIcon(vehicleIcon(v, selected === v.vehicle_id, trackingMarkerSize(instance.getZoom(), variant)))
        entry.signature = signature
        entry.variant = variant
      }
      entry.marker.setZIndexOffset(selected === v.vehicle_id ? 1000 : 0)
      entry.marker.options.title = title
      entry.marker.options.alt = title
      const element = entry.marker.getElement()
      element?.setAttribute('title', title)
      element?.setAttribute('aria-label', title)
      const popup = document.createElement('div')
      popup.textContent = `${title} · ${v.driver_name || 'Sem viagem atual'}`
      if (entry.marker.getPopup()) entry.marker.setPopupContent(popup)
      else entry.marker.bindPopup(popup)
    }
    // Refreshes preserve user pan/zoom; framing changes only on selection/filter/history.
    const key = `${viewportKey}:${selected || 0}`
    if (visible.length && lastViewport.current !== key && !history.length && !plannedGeometry?.coordinates.length) {
      const current = visible.find(v => v.vehicle_id === selected)
      if (current?.position) instance.setView([current.position.latitude, current.position.longitude], 14)
      else instance.fitBounds(L.latLngBounds(visible.map(v => [v.position!.latitude, v.position!.longitude] as L.LatLngTuple)), {padding: [60, 60], maxZoom: 14})
      lastViewport.current = key
    }
    scheduleLayout()
  }, [vehicles, selected, viewportKey, history, plannedKey])

  // Central Logística V2 keeps its existing dashed planned-route overlay.
  useEffect(() => {
    const instance = map.current
    if (!instance) return
    plannedLayer.current?.remove()
    plannedLayer.current = undefined
    const coordinates = JSON.parse(plannedKey) as number[][]
    const points = coordinates.filter(p => p.length >= 2 && Number.isFinite(p[0]) && Number.isFinite(p[1])
      && Math.abs(p[0]) <= 180 && Math.abs(p[1]) <= 90).map(p => [p[1], p[0]] as L.LatLngTuple)
    if (points.length) {
      plannedLayer.current = L.polyline(points, {color: '#F97316', weight: 4, dashArray: '8 6'})
        .bindTooltip('Percurso planejado').addTo(instance)
      if (!history.length) {
        const positions = props.current.vehicles.filter(v => validTrackingPosition(v.position))
          .map(v => [v.position!.latitude, v.position!.longitude] as L.LatLngTuple)
        instance.fitBounds(L.latLngBounds([...points, ...positions]), {padding: [60, 60], maxZoom: 14})
      }
    }
  }, [plannedKey, selected, viewportKey, history])

  useEffect(() => {
    const instance = map.current
    if (!instance) return
    historyLayer.current?.remove()
    historyLayer.current = undefined
    const points = history.filter(validTrackingPosition).map(p => [p.latitude, p.longitude] as L.LatLngTuple)
    if (points.length) {
      historyLayer.current = L.polyline(points, {color: '#F97316', weight: 4}).addTo(instance)
      instance.fitBounds(L.latLngBounds(points), {padding: [60, 60], maxZoom: 15})
    }
  }, [history])

  return <div ref={container} className="tracking-map" aria-label="Mapa da frota"/>
}
