import { useEffect, useRef } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { hasBlueTrackingBody, trackingVehicleKind } from '../utils/trackingVehicle'
import vanIcon from '../assets/tracking/van.svg'
import mediumTruckIcon from '../assets/tracking/medium-truck.svg'
import mediumTruckBlueIcon from '../assets/tracking/medium-truck-blue.svg'
import largeTruckIcon from '../assets/tracking/large-truck.svg'

export interface GPSPosition { latitude:number; longitude:number; recorded_at:string; speed:number|null; address:string|null }
export interface MapVehicle { vehicle_id:number; placa:string; modelo:string; tipo?:string; status:string; position:GPSPosition|null; driver_name:string|null }
export const trackingLabels:Record<string,string> = {SEM_VINCULO:'Sem rastreador vinculado',INATIVO:'Rastreamento inativo',AGUARDANDO_POSICAO:'Aguardando primeira posição',SEM_COMUNICACAO:'GPS desatualizado',ATUALIZADA:'GPS atualizado',EM_MOVIMENTO:'Em movimento',PARADO:'Parado',DESCONHECIDO:'Velocidade indisponível'}
export const vehicleIcons = {
  van: { src:vanIcon, label:'Van', size:[36,54] as L.PointTuple },
  medium: { src:mediumTruckIcon, label:'Caminhão médio', size:[40,60] as L.PointTuple },
  large: { src:largeTruckIcon, label:'Caminhão grande', size:[44,66] as L.PointTuple },
}
const noHistory:GPSPosition[]=[]

export function FleetMap({vehicles,selected,onSelect,history=noHistory,plannedGeometry}:{vehicles:MapVehicle[];selected?:number;onSelect:(id:number)=>void;history?:GPSPosition[];plannedGeometry?:{coordinates:number[][]}|null}) {
  const container=useRef<HTMLDivElement>(null), map=useRef<L.Map>(), layer=useRef<L.LayerGroup>()
  const choose=useRef(onSelect);choose.current=onSelect
  useEffect(()=>{
    if(!container.current)return
    const instance=L.map(container.current).setView([-14.2,-51.9],4);map.current=instance
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(instance)
    layer.current=L.layerGroup().addTo(instance)
    const observer=new ResizeObserver(()=>instance.invalidateSize());observer.observe(container.current)
    return()=>{observer.disconnect();instance.remove();map.current=undefined}
  },[])
  useEffect(()=>{
    if(!map.current||!layer.current)return
    layer.current.clearLayers();const bounds:L.LatLngTuple[]=[]
    for(const v of vehicles){
      if(!v.position)continue
      const point:L.LatLngTuple=[v.position.latitude,v.position.longitude];bounds.push(point)
      const icon=hasBlueTrackingBody(v.placa)?{...vehicleIcons.medium,src:mediumTruckBlueIcon,label:'Bongo (baú azul)'}:vehicleIcons[trackingVehicleKind(v.tipo,v.modelo)]
      const popup=document.createElement('div');popup.textContent=`${v.placa} · ${icon.label} · ${v.driver_name||'Sem viagem atual'} · ${trackingLabels[v.status]||v.status}`
      L.marker(point,{title:`${v.placa} · ${icon.label}`,alt:`${icon.label} ${v.placa}`,icon:L.icon({className:`tracking-vehicle-marker${selected===v.vehicle_id?' is-selected':''}${v.status==='SEM_COMUNICACAO'?' is-stale':''}`,iconUrl:icon.src,iconSize:icon.size,iconAnchor:[icon.size[0]/2,icon.size[1]/2],popupAnchor:[0,-icon.size[1]/2]}),zIndexOffset:selected===v.vehicle_id?1000:0}).bindPopup(popup).on('click',()=>choose.current(v.vehicle_id)).addTo(layer.current)
    }
    if(plannedGeometry?.coordinates.length){const line=plannedGeometry.coordinates.map(p=>[p[1],p[0]] as L.LatLngTuple);L.polyline(line,{color:'#ef7c20',weight:4,dashArray:'8 6'}).bindTooltip('Percurso planejado').addTo(layer.current);bounds.push(...line)}
    const current=vehicles.find(v=>v.vehicle_id===selected)
    if(history.length){const points=history.map(p=>[p.latitude,p.longitude] as L.LatLngTuple);L.polyline(points,{color:'#ef7c20',weight:4}).addTo(layer.current);map.current.fitBounds(points,{padding:[40,40],maxZoom:15})}
    else if(plannedGeometry?.coordinates.length&&bounds.length)map.current.fitBounds(bounds,{padding:[40,40],maxZoom:14})
    else if(current?.position)map.current.setView([current.position.latitude,current.position.longitude],14)
    else if(bounds.length)map.current.fitBounds(bounds,{padding:[40,40],maxZoom:14})
  },[vehicles,selected,history,plannedGeometry])
  return <div ref={container} className="tracking-map" aria-label="Mapa da frota"/>
}
