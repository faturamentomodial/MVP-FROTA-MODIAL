import { useRealtimeEffect } from '../../hooks/useRealtimeEffect'
import { useAuth } from '../../hooks/useAuth'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { MapPin, Maximize, Minimize, RefreshCw } from 'lucide-react'
import { Alert, Button, Empty } from '../../components/UI'
import { api } from '../../services/api'
import { FleetMap } from '../../components/FleetMap'
import { trackingVehicleIcons } from '../../components/trackingVehicleIcons'
import { trackingStatusLabels as labels, validTrackingPosition } from '../../utils/trackingVehicle'
import type { TrackingPosition as Position } from '../../utils/trackingVehicle'
import type { Occurrence, Page } from '../../types'

interface TrackedVehicle { vehicle_id:number; placa:string; modelo:string; tipo?:string; tracker_id:string|null; tracking_active:boolean; status:string; position:Position|null; trip_id:number|null; driver_name:string|null; trip_started_at:string|null }
interface Fleet { items:TrackedVehicle[]; checked_at:string; provider_ready:boolean; message:string }
const filters = [['TODOS','Todos'],['EM_MOVIMENTO','Em movimento'],['PARADO','Parados'],['SEM_COMUNICACAO','Sem comunicação'],['EM_VIAGEM','Em viagem']]
const date = (value:string) => new Date(value).toLocaleString('pt-BR', {timeZone:'America/Sao_Paulo'})

export function TrackingPage() {
  const { user } = useAuth()
  const [params] = useSearchParams()
  const linkedVehicle = Number(params.get('vehicle_id')) || undefined
  const [fleet,setFleet]=useState<Fleet>(); const [error,setError]=useState(''); const [loading,setLoading]=useState(false)
  const [activeOccurrences,setActiveOccurrences]=useState<Set<number>>()
  const [occurrenceError,setOccurrenceError]=useState('')
  const [filter,setFilter]=useState('TODOS'); const [search,setSearch]=useState(''); const [selected,setSelected]=useState<number | undefined>(linkedVehicle)
  const [history,setHistory]=useState<Position[]>([]); const [historyMessage,setHistoryMessage]=useState(''); const [historyLoading,setHistoryLoading]=useState(false)
  const historyRequest=useRef(0); const refreshRequest=useRef(false)
  const mapWrap=useRef<HTMLDivElement>(null)
  const [isFullscreen,setIsFullscreen]=useState(false)
  useEffect(()=>{
    const syncFullscreen=()=>setIsFullscreen(document.fullscreenElement===mapWrap.current)
    document.addEventListener('fullscreenchange',syncFullscreen)
    return()=>document.removeEventListener('fullscreenchange',syncFullscreen)
  },[])
  async function toggleFullscreen(){
    try{
      if(document.fullscreenElement===mapWrap.current)await document.exitFullscreen()
      else if(mapWrap.current?.requestFullscreen)await mapWrap.current.requestFullscreen()
      else setError('Este navegador não oferece suporte à tela cheia. Abra o sistema em um navegador atualizado.')
    }catch{
      setError('Não foi possível alterar a tela cheia. Tente novamente pelo botão do mapa.')
    }
  }
  const load=useCallback(async()=>{if(refreshRequest.current)return;refreshRequest.current=true;setLoading(true);try{setFleet(await api<Fleet>('/tracking'));setError('')}catch(e){setError((e as Error).message)}finally{refreshRequest.current=false;setLoading(false)}},[])
  useRealtimeEffect(['tracking', 'vehicles', 'trips', 'drivers'], ()=>{load();const timer=setInterval(load,30000);return()=>clearInterval(timer)},[load])
  // Occurrences have separate permissions; do not query the unrestricted list as COMPRAS.
  useRealtimeEffect(['occurrences'], ()=>{
    setActiveOccurrences(undefined)
    setOccurrenceError('')
    if(user?.role!=='ADMIN'&&user?.role!=='MASTER')return
    const controller=new AbortController()
    let busy=false
    async function refreshOccurrences(){
      if(busy)return
      busy=true
      try{
        const groups=await Promise.all(['ABERTA','EM_ANALISE'].map(async status=>{
          const ids:number[]=[]
          let page=1,received=0,total=Infinity
          while(received<total){
            const result=await api<Page<Occurrence>>(`/occurrences?status=${status}&page_size=100&page=${page}`,{signal:controller.signal})
            ids.push(...result.items.filter(item=>item.status===status).map(item=>item.vehicle_id))
            total=result.total;received+=result.items.length;page++
            if(!result.items.length)break
          }
          return ids
        }))
        if(!controller.signal.aborted){setActiveOccurrences(new Set(groups.flat()));setOccurrenceError('')}
      }catch{
        if(!controller.signal.aborted){setActiveOccurrences(undefined);setOccurrenceError('Não foi possível verificar ocorrências ativas. Os indicadores mostram somente o estado do rastreamento.')}
      }finally{busy=false}
    }
    void refreshOccurrences()
    const timer=setInterval(refreshOccurrences,30000)
    return()=>{controller.abort();clearInterval(timer)}
  },[user?.role])
  useEffect(()=>{if(linkedVehicle)setSelected(linkedVehicle)},[linkedVehicle])
  const vehicles=(fleet?.items||[]).filter(v=>(filter==='TODOS'||(filter==='EM_VIAGEM'?v.trip_id!==null:v.status===filter))&&`${v.placa} ${v.driver_name||''}`.toLowerCase().includes(search.toLowerCase())).map(v=>({...v,activeOccurrence:activeOccurrences?.has(v.vehicle_id)}))
  const current=fleet?.items.find(v=>v.vehicle_id===selected)
  function choose(id:number){historyRequest.current++;setSelected(id);setHistory([]);setHistoryMessage('');setHistoryLoading(false)}
  async function showHistory(){if(!selected)return;const request=++historyRequest.current;setHistoryLoading(true);try{const positions=await api<Position[]>(`/tracking/${selected}/history`);if(request!==historyRequest.current)return;setHistory(positions);setHistoryMessage(positions.length?`${positions.length} posições nas últimas 24 horas.`:'Nenhuma posição registrada nas últimas 24 horas.')}catch(e){if(request===historyRequest.current)setHistoryMessage((e as Error).message)}finally{if(request===historyRequest.current)setHistoryLoading(false)}}
  return <div className="admin-page"><header className="page-heading"><div><p className="eyebrow">MONITORAMENTO DA FROTA</p><h1>Rastreamento</h1><p>Localização, comunicação e viagens dos veículos.</p></div><Button variant="secondary" loading={loading} onClick={load}><RefreshCw size={18}/> Atualizar</Button></header>
    {error&&<Alert>{error}</Alert>}{fleet&&!fleet.provider_ready&&<Alert tone="info">{fleet.message} Os veículos aparecerão no mapa quando houver posições reais disponíveis.</Alert>}
    <div className="tracking-toolbar"><div className="tracking-filters" role="group" aria-label="Filtrar veículos">{filters.map(([value,label])=><button key={value} aria-pressed={filter===value} className={filter===value?'active':''} onClick={()=>{setFilter(value);choose(0)}}>{label}</button>)}</div><small aria-live="polite">{fleet?`Consulta ao sistema: ${date(fleet.checked_at)}`:'Carregando veículos…'}</small></div>
    <section className="tracking-layout panel"><aside className="tracking-vehicles"><label>Buscar placa ou motorista<input value={search} onChange={e=>{setSearch(e.target.value);choose(0)}} placeholder="Buscar veículo"/></label><p>{vehicles.length} veículos</p>
      {vehicles.map(v=><button className={`tracking-vehicle ${selected===v.vehicle_id?'selected':''}`} key={v.vehicle_id} onClick={()=>choose(v.vehicle_id)}><strong>{v.placa}</strong><span>{v.modelo}</span><span>{v.driver_name||'Sem viagem atual'}</span><small>{labels[v.status]}{v.position?.speed!=null?` · ${v.position.speed} km/h`:''}</small></button>)}
      {!vehicles.length&&<Empty title="Nenhum veículo" description="Verifique os filtros ou cadastre veículos."/>}</aside>
      <div ref={mapWrap} className="tracking-map-wrap"><FleetMap vehicles={vehicles} selected={selected} history={history} onSelect={choose} viewportKey={`${filter}:${search}`}/><Button type="button" variant="secondary" className="tracking-fullscreen-button" onClick={toggleFullscreen} aria-pressed={isFullscreen} title={isFullscreen?'Sair da tela cheia (Esc)':'Exibir mapa em tela cheia'}>{isFullscreen?<Minimize size={18} aria-hidden="true"/>:<Maximize size={18} aria-hidden="true"/>}{isFullscreen?'Sair da tela cheia':'Tela cheia'}</Button>{!vehicles.some(v=>validTrackingPosition(v.position))&&<div className="tracking-map-notice"><MapPin/><strong>Sem posições disponíveis</strong><span>O mapa exibirá somente localizações recebidas dos rastreadores.</span></div>}</div>
    </section>
    <div className="tracking-icon-legend" aria-label="Tipos de veículo no mapa">{Object.entries(trackingVehicleIcons).map(([kind,icon])=><span key={kind}><img src={icon.src} alt="" aria-hidden="true"/>{icon.label}</span>)}</div>
    <div className="tracking-status-legend" aria-label="Indicadores do mapa"><span><i style={{background:'#16A34A'}}/>Em movimento</span><span><i style={{background:'#2563EB'}}/>Parado</span><span><i style={{background:'#9CA3AF'}}/>GPS desatualizado ou estado indisponível</span>{activeOccurrences&&<span><i style={{background:'#DC2626'}}/>Ocorrência ativa</span>}<span><i className="selection-ring"/>Selecionado</span></div>
    {occurrenceError&&<Alert tone="info">{occurrenceError}</Alert>}
    {current&&<section className="panel tracking-details"><header><h2>{current.placa}</h2>{(user?.role === 'ADMIN' || user?.role === 'MASTER') && <Link to={`/admin/veiculos/${current.vehicle_id}`}>Ver veículo</Link>}</header><dl><div><dt>Motorista</dt><dd>{current.driver_name||'Sem viagem atual'}</dd></div><div><dt>Status</dt><dd>{labels[current.status]}</dd></div><div><dt>Rastreador Pósitron</dt><dd>{current.tracker_id||'Não vinculado'}</dd></div><div><dt>Velocidade</dt><dd>{current.position?.speed!=null?`${current.position.speed} km/h`:'Indisponível'}</dd></div><div><dt>Última posição</dt><dd>{current.position?date(current.position.recorded_at):'Não recebida'}</dd></div><div><dt>Latitude / longitude</dt><dd>{current.position?`${current.position.latitude}, ${current.position.longitude}`:'Indisponível'}</dd></div><div><dt>Endereço aproximado</dt><dd>{current.position?.address||'Indisponível'}</dd></div><div><dt>Viagem atual</dt><dd>{current.trip_id?<Link to={`/admin/viagens/${current.trip_id}`}>Viagem #{current.trip_id}</Link>:'Sem viagem atual'}</dd></div><div><dt>Início da viagem</dt><dd>{current.trip_started_at?date(current.trip_started_at):'—'}</dd></div></dl><Button variant="secondary" onClick={showHistory} loading={historyLoading}>Ver rota percorrida · 24 horas</Button>{historyMessage&&<p role="status">{historyMessage}</p>}</section>}
  </div>
}
