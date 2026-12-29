import { InvoicePlanner } from '../../components/InvoicePlanner'
import { PlanningSummary } from '../../components/PlanningSummary'
import { RoutePdfButton } from '../../components/RoutePdfButton'
import { useRealtimeEffect } from '../../hooks/useRealtimeEffect'
import { useAuth } from '../../hooks/useAuth'
import { routePoint } from '../../utils/routePoint'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowDown, ArrowUp, CalendarDays, ChevronLeft, ChevronRight, Plus } from 'lucide-react'
import { Alert, Button } from '../../components/UI'
import { RouteMap } from '../../components/RouteMap'
import { api } from '../../services/api'
import { createRequestKey } from '../../utils/requestKey'
import { AddressPicker } from '../../components/AddressPicker'
import { PickupStopPicker } from '../../components/PickupStopPicker'
import type { Driver, Page, Vehicle } from '../../types'
import type { Point, RouteExecution, RouteTemplate } from '../../types/routePlans'
import './established-routes.css'

const weekdays = ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo']
const statuses: Record<string,string> = {PROGRAMADA:'Programada', EM_ANDAMENTO:'Em andamento', FINALIZADA:'Concluída', CANCELADA:'Cancelada'}
const localDate = () => new Intl.DateTimeFormat('en-CA', {timeZone:'America/Sao_Paulo', year:'numeric', month:'2-digit', day:'2-digit'}).format(new Date())
function dayAt(date:string, offset:number) { const d=new Date(`${date}T12:00:00`);d.setDate(d.getDate()+offset);return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}` }
function monday(date:string) {const day=new Date(`${date}T12:00:00`).getDay();return dayAt(date,-((day+6)%7))}
const newRoute = ():RouteTemplate => ({id:0,revision:0,status:'ATIVA',name:'',description:'',notes:'',active:true,origin:null,return_point:null,weekdays:[],addresses:[],invoices:[],stops:[],result:null,profile:'truck',objective:'duration',driver_id:null,vehicle_id:null})
type Booking = {id?:number;revision:number;template_id:number;template_revision:number;date:string;departure_time:string;driver_id:string;vehicle_id:string;notes:string;request_key:string;name:string}

type RouteDraft = {
  route: RouteTemplate | null; booking: Booking | null; dirty: boolean
  mode: 'addresses' | 'invoices'; destination: Point | null
  pickupVolume: string;
  originQuery: string; returnQuery: string; stopQuery: string
}
function readDraft(key: string): Partial<RouteDraft> {
  try {
    const draft = JSON.parse(localStorage.getItem(key) || 'null')
    if (!draft || typeof draft !== 'object') return {}
    if (draft.route && (!Array.isArray(draft.route.addresses) || !Array.isArray(draft.route.invoices) || !Array.isArray(draft.route.weekdays))) return {}
    return draft
  } catch { return {} }
}

export function EstablishedRoutes() {
  const { user } = useAuth()
  const draftKey = `fleet_established_routes_draft_v1_${user?.id ?? 'anonymous'}`
  const [draft] = useState(() => readDraft(draftKey))
  const [draftError,setDraftError] = useState('')
  const [originQuery,setOriginQuery] = useState(draft.originQuery ?? '')
  const [returnQuery,setReturnQuery] = useState(draft.returnQuery ?? '')
  const [stopQuery,setStopQuery] = useState(draft.stopQuery ?? '')
  const [routes,setRoutes]=useState<RouteTemplate[]>([]), [route,setRoute]=useState<RouteTemplate|null>(draft.route ?? null)
  const [drivers,setDrivers]=useState<Driver[]>([]), [vehicles,setVehicles]=useState<Vehicle[]>([])
  const [week,setWeek]=useState(monday(localDate())), [executions,setExecutions]=useState<RouteExecution[]>([])
  const [driverFilter,setDriverFilter]=useState(''), [vehicleFilter,setVehicleFilter]=useState(''), [statusFilter,setStatusFilter]=useState(''), [dateFilter,setDateFilter]=useState('')
  const [booking,setBooking]=useState<Booking|null>(draft.booking ?? null), [view,setView]=useState<RouteTemplate|null>(null)
  const [error,setError]=useState(''), [busy,setBusy]=useState(false), [dirty,setDirty]=useState(draft.dirty ?? false), [refresh,setRefresh]=useState(0)
  const pending=useRef(false)
  const [mode,setMode]=useState<'addresses'|'invoices'>(draft.mode ?? 'addresses'), [destination,setDestination]=useState<Point|null>(draft.destination ?? null)
  const [pickupVolume,setPickupVolume]=useState(draft.pickupVolume ?? '')
  const editor=useRef<HTMLElement>(null), bookingForm=useRef<HTMLElement>(null)

  useEffect(() => {
    try {
      if (route || booking) {
        const snapshot: RouteDraft = {route,booking,dirty,mode,destination,pickupVolume,originQuery,returnQuery,stopQuery}
        localStorage.setItem(draftKey, JSON.stringify(snapshot))
      } else localStorage.removeItem(draftKey)
      setDraftError('')
    } catch { setDraftError('Não foi possível salvar o rascunho neste navegador. Mantenha a tela aberta ou salve a rota antes de sair.') }
  }, [draftKey,route,booking,dirty,mode,destination,pickupVolume,originQuery,returnQuery,stopQuery])

  useRealtimeEffect(['routes', 'pickups'], ()=>{let active=true;async function load(){const items:RouteTemplate[]=[];let batch:RouteTemplate[];do{batch=await api<RouteTemplate[]>(`/route-templates?limit=100&offset=${items.length}`);items.push(...batch)}while(batch.length===100);if(active){setRoutes(items);setView(previous=>previous?items.find(item=>item.id===previous.id)||null:null)}}load().catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[refresh])
  useRealtimeEffect(['drivers', 'vehicles'], ()=>{Promise.all([api<Page<Driver>>('/drivers?page_size=100'),api<Page<Vehicle>>('/vehicles?page_size=100')]).then(([d,v])=>{setDrivers(d.items.filter(i=>i.ativo));setVehicles(v.items.filter(i=>i.ativo))}).catch(e=>setError(e.message))},[])
  useRealtimeEffect(['routes', 'trips', 'drivers', 'vehicles'], ()=>{const controller=new AbortController();const params=new URLSearchParams({date_from:week,date_to:dayAt(week,6)});if(driverFilter)params.set('driver_id',driverFilter);if(vehicleFilter)params.set('vehicle_id',vehicleFilter);if(statusFilter)params.set('status',statusFilter);setExecutions([]);api<RouteExecution[]>(`/route-executions?${params}`,{signal:controller.signal}).then(setExecutions).catch(e=>{if(!controller.signal.aborted)setError(e.message)});return()=>controller.abort()},[week,driverFilter,vehicleFilter,statusFilter,refresh])
  async function run(action:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError('');try{await action()}catch(e){setError((e as Error).message)}finally{pending.current=false;setBusy(false)}}
  function edit(item:RouteTemplate){setOriginQuery(item.origin?.address ?? '');setReturnQuery(item.return_point?.address ?? '');setRoute(structuredClone(item));setMode(item.invoices.length?'invoices':'addresses');setDirty(false);resetStop();setView(null);window.setTimeout(()=>editor.current?.scrollIntoView({behavior:'smooth'}),0)}
  function change(patch:Partial<RouteTemplate>){if(route){setRoute({...route,...patch,result:null,stops:[]});setDirty(true)}}
  function resetStop(){setPickupVolume('');setStopQuery('');setDestination(null)}
  async function save(){if(!route)throw new Error('Selecione uma rota');const {name,description,notes,active,origin,return_point,weekdays,addresses,invoices,profile,objective,revision}=route;const saved=await api<RouteTemplate>(route.id?`/route-templates/${route.id}`:'/route-templates',{method:route.id?'PUT':'POST',body:JSON.stringify({name,description,notes,active,origin:routePoint(origin),return_point:routePoint(return_point),weekdays,addresses:addresses.map(point=>({...routePoint(point),pickup_volume:point.pickup_volume})),invoices:invoices.map(note=>({...note,destination:{...routePoint(note.destination),pickup_volume:note.destination.pickup_volume}})),profile,objective,revision})});setRoute(saved);setDirty(false);setRefresh(v=>v+1);return saved}
  async function calculate(optimize:boolean){const saved=dirty||!route?.id?await save():route;const calculated=await api<RouteTemplate>(`/route-templates/${saved.id}/calculate`,{method:'POST',body:JSON.stringify({revision:saved.revision,optimize})});setRoute(calculated);setRefresh(v=>v+1)}
  async function deleteRoute(item:RouteTemplate){
    if(!window.confirm(`Excluir a rota "${item.name}"? Ela será removida do cadastro. Programações sem viagem iniciada serão apagadas definitivamente. Viagens já iniciadas serão mantidas.`))return
    await run(async()=>{
      await api(`/route-templates/${item.id}?revision=${item.revision}`,{method:'DELETE'})
      setRoutes(items=>items.filter(r=>r.id!==item.id))
      if(route?.id===item.id){setRoute(null);setDirty(false)}
      if(view?.id===item.id)setView(null)
      if(booking?.template_id===item.id)setBooking(null)
      setRefresh(v=>v+1)
    })
  }
  function openBooking(item:RouteTemplate){setBooking({revision:0,template_id:item.id,template_revision:item.revision,name:item.name,date:localDate(),departure_time:'',driver_id:'',vehicle_id:'',notes:'',request_key:createRequestKey()});window.setTimeout(()=>bookingForm.current?.scrollIntoView({behavior:'smooth'}),0)}
  function rebook(item:RouteExecution){setBooking({id:item.id,revision:item.revision,template_id:item.template_id,template_revision:item.template_revision,date:item.date,departure_time:item.departure_time??'',driver_id:String(item.driver_id),vehicle_id:String(item.vehicle_id),notes:item.notes,request_key:item.request_key,name:item.name});window.setTimeout(()=>bookingForm.current?.scrollIntoView({behavior:'smooth'}),0)}
  async function submitBooking(){if(!booking)return;const {name:_,id,...body}=booking;await api(id?`/route-executions/${id}`:'/route-executions',{method:id?'PUT':'POST',body:JSON.stringify({...body,departure_time:body.departure_time||null,driver_id:Number(body.driver_id),vehicle_id:Number(body.vehicle_id)})});setWeek(monday(booking.date));setBooking(null);setRefresh(v=>v+1)}
  function addStop(){if(!route||!destination||!pickupVolume.trim())return;change({addresses:[...route.addresses,{...destination,pickup_volume:pickupVolume.trim()}]});resetStop()}
  function move(index:number,delta:number){if(!route)return;if(mode==='addresses'){const items=[...route.addresses];[items[index],items[index+delta]]=[items[index+delta],items[index]];change({addresses:items})}else{const items=[...route.invoices];[items[index],items[index+delta]]=[items[index+delta],items[index]];change({invoices:items})}}
  const days=Array.from({length:7},(_,i)=>dayAt(week,i))
  const stopCount=(item:RouteTemplate)=>item.addresses.length||item.invoices.length
  return <div className="admin-page established-routes">
    <header className="page-heading"><div><p className="eyebrow">ROTAS</p><h1>Rotas estabelecidas</h1><p>Cadastre o percurso uma vez e organize as próximas saídas.</p></div><Button onClick={()=>edit(newRoute())} disabled={busy}><Plus size={18}/>Nova rota estabelecida</Button></header>
    {error&&<Alert>{error}</Alert>}
    {draftError&&<Alert>{draftError}</Alert>}
    {(route||booking)&&!draftError&&<p role="status">Rascunho salvo automaticamente neste navegador. Você pode sair desta tela e continuar ao voltar.</p>}
    <section className="panel"><h2>Rotas estabelecidas</h2><div className="established-catalog">{!routes.length&&<p>Nenhuma rota estabelecida cadastrada.</p>}{routes.map(item=><article className="established-card" key={item.id}><div className="established-card-heading"><h3>{item.name}</h3><span>{item.active?'Ativa':'Inativa'}</span></div><p className="established-card-origin">{item.origin?.address||'Origem pendente'}</p><p className="established-card-meta"><strong>{stopCount(item)}</strong> paradas · {item.weekdays.length?item.weekdays.map(d=>weekdays[d]).join(', '):'Sem dias habituais'}</p>{!item.result&&<p className="established-card-hint">Calcule o percurso para programar.</p>}{item.description&&<details className="established-card-description"><summary>Descrição</summary><p>{item.description}</p></details>}<div className="established-actions"><RoutePdfButton path={`/route-templates/${item.id}/pdf`} name={item.name}/><Button variant="secondary" disabled={busy} onClick={()=>{setView(item);setRoute(null)}}>Visualizar</Button><Button variant="secondary" disabled={busy} onClick={()=>edit(item)}>Editar</Button><Button variant="secondary" disabled={busy} onClick={()=>run(async()=>{const copy=await api<RouteTemplate>(`/route-templates/${item.id}/duplicate`,{method:'POST'});edit(copy);setRefresh(v=>v+1)})}>Duplicar</Button><Button variant="danger" disabled={busy} onClick={()=>deleteRoute(item)}>Excluir</Button><Button disabled={busy||!item.active||!item.result} onClick={()=>run(async()=>{openBooking(item)})}>Programar rota</Button></div></article>)}</div></section>
    <section className="panel"><div className="established-week-heading"><div><h2>Programação semanal</h2><p>{new Date(`${week}T12:00:00`).toLocaleDateString('pt-BR')} a {new Date(`${dayAt(week,6)}T12:00:00`).toLocaleDateString('pt-BR')}</p></div><div className="established-actions"><Button variant="secondary" aria-label="Semana anterior" onClick={()=>{setWeek(dayAt(week,-7));setDateFilter('')}}><ChevronLeft/></Button><Button variant="secondary" onClick={()=>{setWeek(monday(localDate()));setDateFilter('')}}>Esta semana</Button><Button variant="secondary" aria-label="Próxima semana" onClick={()=>{setWeek(dayAt(week,7));setDateFilter('')}}><ChevronRight/></Button></div></div>
      <div className="form-row"><label>Motorista<select value={driverFilter} onChange={e=>setDriverFilter(e.target.value)}><option value="">Todos</option>{drivers.map(d=><option key={d.id} value={d.id}>{d.nome}</option>)}</select></label><label>Veículo<select value={vehicleFilter} onChange={e=>setVehicleFilter(e.target.value)}><option value="">Todos</option>{vehicles.map(v=><option key={v.id} value={v.id}>{v.placa}</option>)}</select></label><label>Status<select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option value="">Todos</option>{Object.entries(statuses).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label><label>Data<input type="date" value={dateFilter} onChange={e=>{setDateFilter(e.target.value);if(e.target.value)setWeek(monday(e.target.value))}}/></label></div>
      <div className="established-week">{days.filter(d=>!dateFilter||dateFilter===d).map(date=><section className={`established-day ${date===localDate()?'established-day--today':''}`} key={date}><h3>{weekdays[days.indexOf(date)]}<small>{date.slice(8)}/{date.slice(5,7)}</small></h3>{!executions.some(e=>e.date===date)&&<p className="established-empty">Sem programação</p>}{executions.filter(e=>e.date===date).map(item=><article className="established-booking" key={item.id}><strong>{item.name}</strong><p>{item.driver_name}</p><p>{item.vehicle_plate} · {item.departure_time||'Horário a definir'}</p><span>{statuses[item.status]||item.status}</span><RoutePdfButton path={`/route-plans/${item.plan_id}/pdf`} name={item.name}/><Button variant="secondary" onClick={()=>{setView(item.snapshot);setRoute(null)}}>Ver percurso</Button>{item.trip_id&&<Link to={`/admin/rastreamento?vehicle_id=${item.vehicle_id}`}>Consultar rastreamento do veículo</Link>}{item.status==='PROGRAMADA'&&<><Button variant="secondary" disabled={busy} onClick={()=>rebook(item)}>Reagendar</Button><Button variant="secondary" disabled={busy} onClick={()=>{if(!window.confirm('Cancelar e apagar definitivamente esta programação?'))return;run(async()=>{await api(`/route-executions/${item.id}/cancel`,{method:'POST',body:JSON.stringify({revision:item.revision})});setRefresh(v=>v+1)})}}>Cancelar execução</Button></>}</article>)}</section>)}</div>
    </section>
    {booking&&<section className="panel" ref={bookingForm}><h2><CalendarDays size={20}/> {booking.id?'Reagendar execução':'Programar rota'} · {booking.name}</h2><form onSubmit={e=>{e.preventDefault();run(submitBooking)}}>{error&&<Alert>{error}</Alert>}<fieldset disabled={busy} className="modal-form"><div className="form-row"><label>Data de execução<input required type="date" min={localDate()} value={booking.date} onChange={e=>setBooking({...booking,date:e.target.value})}/></label><label>Saída prevista (opcional)<input type="time" value={booking.departure_time} onChange={e=>setBooking({...booking,departure_time:e.target.value})}/></label><label>Motorista<select required value={booking.driver_id} onChange={e=>setBooking({...booking,driver_id:e.target.value})}><option value="">Selecione</option>{drivers.map(d=><option key={d.id} value={d.id}>{d.nome}</option>)}</select></label><label>Veículo/caminhão<select required value={booking.vehicle_id} onChange={e=>setBooking({...booking,vehicle_id:e.target.value})}><option value="">Selecione</option>{vehicles.map(v=><option key={v.id} value={v.id}>{v.placa} · {v.modelo}</option>)}</select></label></div><label>Observações da execução<textarea maxLength={4000} value={booking.notes} onChange={e=>setBooking({...booking,notes:e.target.value})}/></label><p>Sem horário, o dia inteiro fica reservado. Com horário, a reserva inclui o tempo de direção e uma hora para carga e descarga.</p><div className="established-actions"><Button type="submit">Confirmar programação</Button><Button type="button" variant="secondary" onClick={()=>setBooking(null)}>Fechar</Button></div></fieldset></form></section>}
    {route&&<section className="panel" ref={editor}><h2>{route.id?'Editar rota estabelecida':'Nova rota estabelecida'}</h2><p>Revisão {route.revision}{dirty?' · Alterações não salvas':''}</p><fieldset disabled={busy} className="modal-form"><label>Nome da rota<input maxLength={160} value={route.name} onChange={e=>change({name:e.target.value})}/></label><label>Região ou descrição<textarea maxLength={2000} value={route.description} onChange={e=>change({description:e.target.value})}/></label><label>Status<select value={String(route.active)} onChange={e=>change({active:e.target.value==='true'})}><option value="true">Ativa</option><option value="false">Inativa</option></select></label><div className="form-row"><label>Perfil do veículo<select value={route.profile} onChange={e=>change({profile:e.target.value as RouteTemplate['profile']})}><option value="truck">Caminhão</option><option value="car">Veículo leve</option></select></label><label>Objetivo<select value={route.objective} onChange={e=>change({objective:e.target.value as RouteTemplate['objective']})}><option value="duration">Menor tempo</option><option value="distance">Menor distância</option></select></label></div><div className="established-actions" role="group" aria-label="Dias habituais">{weekdays.map((day,i)=><label key={day}><input type="checkbox" checked={route.weekdays.includes(i)} onChange={e=>change({weekdays:e.target.checked?[...route.weekdays,i].sort():route.weekdays.filter(d=>d!==i)})}/>{day}</label>)}</div><AddressPicker label="Endereço de origem" initialAddress={originQuery} onQueryChange={setOriginQuery} onSelect={origin=>change({origin})}/>{route.origin&&<p>Origem selecionada: {route.origin.address}</p>}<AddressPicker label="Endereço de retorno (opcional)" initialAddress={returnQuery} onQueryChange={setReturnQuery} onSelect={return_point=>change({return_point})}/><p>Retorno: {route.return_point?.address||'Mesmo endereço de origem'}</p>{route.return_point&&<Button variant="secondary" onClick={()=>change({return_point:null})}>Retornar à origem</Button>}
      <h3>Paradas e endereços</h3><label>Forma de cadastro<select value={mode} disabled={stopCount(route)>0} onChange={e=>{setMode(e.target.value as typeof mode);resetStop()}}><option value="addresses">Endereços manuais</option><option value="invoices">Notas fiscais (até 100)</option></select></label>{mode==='invoices'&&<InvoicePlanner notes={route.invoices} onChange={invoices=>change({invoices})}/>}
      {mode==='addresses'&&<PickupStopPicker key={route.id} disabled={route.addresses.length>=100} onSelect={point=>{setDestination(point);setStopQuery(point.address)}}/>}
      {mode==='addresses'&&<><AddressPicker key={route.id} label="Endereço da parada" initialAddress={stopQuery} onQueryChange={setStopQuery} onSelect={setDestination}/>{destination&&<p>Parada selecionada: {destination.address}</p>}
      <label>Volumes para Deixar<input type="text" required maxLength={500} placeholder="Ex.: 10 caixas, 200 kg ou 3 paletes" value={pickupVolume} onChange={e=>setPickupVolume(e.target.value)}/></label>
      <Button disabled={!destination||!pickupVolume.trim()||(mode==='addresses'&&route.addresses.length>=100)} onClick={addStop}>Adicionar parada</Button>
      </>}
      {mode==='addresses'&&<ol className="established-stops">{route.addresses.map((point,i)=><li key={i}><strong>{i+1}. {point.address}</strong><p>Volumes para Deixar: {point.pickup_volume||'Não informado'}</p><div className="established-actions"><Button variant="secondary" disabled={i===0} onClick={()=>move(i,-1)}><ArrowUp size={16}/></Button><Button variant="secondary" disabled={i===route.addresses.length-1} onClick={()=>move(i,1)}><ArrowDown size={16}/></Button><Button variant="secondary" onClick={()=>{setPickupVolume(point.pickup_volume??'');setStopQuery(point.address);setDestination(point);change({addresses:route.addresses.filter((_,j)=>i!==j)})}}>Editar parada</Button><Button variant="secondary" onClick={()=>change({addresses:route.addresses.filter((_,j)=>i!==j)})}>Remover</Button></div></li>)}</ol>}<label>Observações operacionais<textarea maxLength={4000} value={route.notes} onChange={e=>change({notes:e.target.value})}/></label>{route.profile==='truck'&&<Alert tone="info">O perfil de direção não considera altura, peso, eixos ou restrições legais de caminhões. Revisão humana obrigatória antes da operação.</Alert>}<div className="established-actions"><Button disabled={!route.name.trim()} onClick={()=>run(async()=>{await save()})}>Salvar rota</Button><Button disabled={!route.name.trim()||!route.origin||!stopCount(route)} onClick={()=>run(()=>calculate(true))}>Otimizar e salvar</Button><Button variant="secondary" disabled={!route.name.trim()||!route.origin||!stopCount(route)} onClick={()=>run(()=>calculate(false))}>Calcular ordem manual</Button><Button variant="secondary" disabled={dirty||!route.result} onClick={()=>setView(route)}>Visualizar percurso</Button><Button variant="secondary" onClick={()=>setRoute(null)}>Fechar edição</Button></div></fieldset></section>}
    {view&&<section className="panel"><h2>{view.name}</h2><p>Origem: {view.origin?.address}</p><p>Retorno: {view.return_point?.address||view.origin?.address}</p>{view.result&&<p>{(view.result.distance/1000).toFixed(1)} km · {Math.round(view.result.duration/60)} min estimados</p>}<PlanningSummary plan={{...view,vehicle_id:null,driver_id:null}}/><RouteMap plan={{...view,vehicle_id:null,driver_id:null}}/><ol>{(view.addresses.length?view.addresses:view.invoices.map(n=>n.destination)).map((p,i)=><li key={i}>{p.address} · Volumes para Deixar: {p.pickup_volume || 'Não informado'}</li>)}</ol>{view.result?.warning&&<Alert tone="info">{view.result.warning}</Alert>}{view.notes&&<p>{view.notes}</p>}<Button variant="secondary" onClick={()=>setView(null)}>Fechar visualização</Button></section>}
  </div>
}
