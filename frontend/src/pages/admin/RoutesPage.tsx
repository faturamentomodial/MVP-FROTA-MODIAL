import { CostBudget } from '../../components/CostBudget'
import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Trash2 } from 'lucide-react'
import { AddressPicker } from '../../components/AddressPicker'
import { InvoicePlanner } from '../../components/InvoicePlanner'
import { PlanningSummary } from '../../components/PlanningSummary'
import { RouteMap } from '../../components/RouteMap'
import { RoutePdfButton } from '../../components/RoutePdfButton'
import { Alert, Button } from '../../components/UI'
import { VehicleRestriction } from '../../components/VehicleRestriction'
import { useRealtimeEffect } from '../../hooks/useRealtimeEffect'
import { api } from '../../services/api'
import type { Driver, Page, Vehicle } from '../../types'
import type { Plan } from '../../types/routePlans'
import { routePoint } from '../../utils/routePoint'
import { EstablishedRoutes } from './EstablishedRoutes'
import './route-history.css'

const blank=():Plan=>({id:0,revision:0,status:'RASCUNHO',name:'',vehicle_id:null,driver_id:null,profile:'truck',origin:null,return_point:null,departure_at:null,invoices:[],objective:'duration',stops:[],result:null})
const localInput=(date?:string|null)=>date?new Date(new Date(date).getTime()-new Date(date).getTimezoneOffset()*60000).toISOString().slice(0,16):''
export function LegacyRoutes(){
  const [plans,setPlans]=useState<Plan[]>([]),[plan,setPlan]=useState<Plan>(blank),[vehicles,setVehicles]=useState<Vehicle[]>([]),[drivers,setDrivers]=useState<Driver[]>([])
  const [busy,setBusy]=useState(false),[error,setError]=useState(''),[dirty,setDirty]=useState(false),[search,setSearch]=useState('')
  const pending=useRef(false),locked=plan.status==='CONFIRMADO'||!!plan.trip_id
  const vehicle=vehicles.find(v=>v.id===plan.vehicle_id)
  async function list(){setPlans(await api<Plan[]>('/route-plans'))}
  useRealtimeEffect(['routes','drivers','vehicles'],()=>{Promise.all([list(),api<Page<Vehicle>>('/vehicles?page_size=100').then(r=>setVehicles(r.items.filter(v=>v.ativo))),api<Page<Driver>>('/drivers?page_size=100').then(r=>setDrivers(r.items.filter(d=>d.ativo)))]).catch(e=>setError(e.message))},[])
  function change(patch:Partial<Plan>){setPlan(p=>({...p,...patch,result:null,stops:[]}));setDirty(true)}
  async function run(action:()=>Promise<void>){if(pending.current)return;pending.current=true;setBusy(true);setError('');try{await action()}catch(e){setError((e as Error).message)}finally{pending.current=false;setBusy(false)}}
  async function save(){
    const {name,vehicle_id,driver_id,profile,origin,return_point,departure_at,invoices,objective,revision}=plan
    const body={name,vehicle_id,driver_id,profile,origin:routePoint(origin),return_point:routePoint(return_point??null),departure_at,invoices:invoices.map(n=>({...n,destination:routePoint(n.destination)})),objective,revision}
    const saved=await api<Plan>(plan.id?`/route-plans/${plan.id}`:'/route-plans',{method:plan.id?'PUT':'POST',body:JSON.stringify(body)});setPlan(saved);setDirty(false);await list();return saved
  }
  async function calculate(optimize:boolean){const saved=dirty||!plan.id?await save():plan;setPlan(await api<Plan>(`/route-plans/${saved.id}/calculate`,{method:'POST',body:JSON.stringify({revision:saved.revision,optimize})}));await list()}
  return <div className="admin-page planning-editor">
    <header className="page-heading"><div><p className="eyebrow">PLANEJAMENTO LOGÍSTICO</p><h1>Roteirizador inteligente</h1><p>Escolha o caminhão e o motorista. Confira a sequência sugerida e confirme o planejamento.</p></div><Button disabled={busy} onClick={()=>{setPlan(blank());setDirty(false);setError('')}}>Novo planejamento</Button></header>
    {error&&<Alert>{error}</Alert>}
    <section className="panel route-history"><div className="route-history-heading"><h2>Planejamentos anteriores <small>{plans.length}</small></h2><input type="search" aria-label="Buscar planejamento" placeholder="Buscar planejamento" value={search} onChange={e=>setSearch(e.target.value)}/></div>
      <div className="route-history-list">{plans.filter(p=>`${p.name} ${p.status}`.toLocaleLowerCase().includes(search.toLocaleLowerCase())).map(p=><div className="route-history-row" key={p.id}><Button className="route-history-open" variant="ghost" disabled={busy} onClick={()=>run(async()=>{setPlan(await api<Plan>(`/route-plans/${p.id}`));setDirty(false)})}><span className="route-history-name">{p.name}</span><span>{p.status} · v{p.revision}</span></Button><RoutePdfButton path={`/route-plans/${p.id}/pdf`} name={p.name}/><Button variant="ghost" aria-label={`Excluir planejamento ${p.name}`} disabled={busy} onClick={()=>{if(window.confirm(`Excluir o planejamento "${p.name}"? Viagens existentes serão preservadas.`))run(async()=>{await api(`/route-plans/${p.id}?revision=${p.revision}`,{method:'DELETE'});if(plan.id===p.id){setPlan(blank());setDirty(false)}await list()})}}><Trash2 size={16}/></Button></div>)}</div>
    </section>
    <section className="panel"><h2>{plan.id?plan.name:'Criar planejamento'}</h2><p>{plan.status} · Revisão {plan.revision}{dirty?' · Alterações não salvas':''}</p>
      {locked&&<Alert tone="info">{plan.trip_id?'Saída iniciada. O planejamento está protegido.':'Planejamento confirmado. Cancele a confirmação explicitamente para editar.'}</Alert>}
      {plan.status==='CONFIRMADO'&&!plan.trip_id&&<Button variant="danger" disabled={busy} onClick={()=>{if(window.confirm('Cancelar a confirmação e liberar a edição?'))run(async()=>{setPlan(await api<Plan>(`/route-plans/${plan.id}/cancel-confirmation`,{method:'POST',body:JSON.stringify({revision:plan.revision})}));await list()})}}>Cancelar confirmação e alterar rota</Button>}
      <fieldset className="modal-form" disabled={busy||locked}>
        <label>Nome do planejamento<input maxLength={160} value={plan.name} onChange={e=>change({name:e.target.value})}/></label>
        <div className="form-row"><label>Caminhão<select value={plan.vehicle_id??''} onChange={e=>change({vehicle_id:Number(e.target.value)||null})}><option value="">Selecione</option>{vehicles.map(v=><option key={v.id} value={v.id}>{v.placa} · {v.modelo}</option>)}</select></label><label>Motorista<select value={plan.driver_id??''} onChange={e=>change({driver_id:Number(e.target.value)||null})}><option value="">Selecione</option>{drivers.map(d=><option key={d.id} value={d.id}>{d.nome}</option>)}</select></label><label>Objetivo<select value={plan.objective} onChange={e=>change({objective:e.target.value as Plan['objective']})}><option value="duration">Tempo de deslocamento</option><option value="distance">Distância de deslocamento</option></select></label><label>Saída prevista<input type="datetime-local" value={localInput(plan.departure_at)} onChange={e=>change({departure_at:e.target.value?new Date(e.target.value).toISOString():null})}/></label></div>
        {vehicle&&<><p>{vehicle.placa} · {vehicle.max_weight_kg??'—'} kg · {vehicle.max_volume_m3??'—'} m³ · {vehicle.average_km_l??'—'} km/l · {drivers.find(d=>d.id===plan.driver_id)?.nome??'Motorista pendente'}</p><VehicleRestriction day={vehicle.rodizio_dia}/>{vehicle.operational_restrictions&&<Alert tone="info">{vehicle.operational_restrictions}</Alert>}</>}
        <AddressPicker label="Endereço de origem" initialAddress={plan.origin?.address??''} onSelect={origin=>change({origin})}/>{plan.origin&&<p>Origem: {plan.origin.address}</p>}
        <AddressPicker label="Endereço de retorno" initialAddress={plan.return_point?.address??''} onSelect={return_point=>change({return_point})}/><p>Retorno: {plan.return_point?.address??'Mesmo endereço de origem'}</p>{plan.return_point&&<Button variant="ghost" onClick={()=>change({return_point:null})}>Retornar à origem</Button>}
        <InvoicePlanner key={plan.id} notes={plan.invoices} onChange={invoices=>change({invoices})}/>
        <div className="action-stack"><Button disabled={!plan.name.trim()} onClick={()=>run(async()=>{await save()})}>Salvar rascunho</Button><Button disabled={!plan.name||!plan.origin||!plan.vehicle_id||!plan.invoices.length} onClick={()=>run(()=>calculate(true))}>Otimizar e salvar</Button><Button variant="secondary" disabled={!plan.name||!plan.origin||!plan.vehicle_id||!plan.invoices.length} onClick={()=>run(()=>calculate(false))}>Calcular ordem manual e salvar</Button><Button disabled={dirty||!plan.result||plan.result.planning?.feasible===false} onClick={()=>run(async()=>{setPlan(await api<Plan>(`/route-plans/${plan.id}/confirm`,{method:'POST',body:JSON.stringify({revision:plan.revision})}));await list()})}>Confirmar planejamento</Button></div>
      </fieldset>
    </section>
    {plan.id>0&&!dirty&&<CostBudget planId={plan.id} sourceRevision={plan.revision}/>}
    <section className="panel"><h2>Sequência e indicadores</h2><PlanningSummary plan={plan}/><RouteMap plan={plan}/>{plan.id>0&&!dirty&&<Link to={`/admin/mapa-rotas?planejamento=${plan.id}`}>Abrir no Mapa rotas</Link>}</section>
  </div>
}
export function RoutesPage(){return <><LegacyRoutes/><details className="panel"><summary>Rotas estabelecidas e programação semanal</summary><EstablishedRoutes/></details></>}
