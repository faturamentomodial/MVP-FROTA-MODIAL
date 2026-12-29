import { useEffect, useRef, useState } from 'react'
import { api } from '../services/api'
import { Alert, Button } from './UI'
import { currency } from '../utils/currency'

export { currency }

type Budget = {total:string|null;known_total:string;liters:string|null;inputs:Record<string,string|null>;categories:Record<string,string|null>;reason:string}
type Response = {revision:number;plan_revision:number;defaults:Record<string,string|null>;original:Budget|null;current:Budget|null}
const fields = [['distance_km','Distância prevista (km)'],['average_km_l','Consumo médio (km/l)'],['fuel_price','Preço por litro (R$)'],['tolls','Pedágios (R$)'],['overtime_hours','Horas extras'],['hourly_rate','Valor por hora (R$)'],['helpers','Quantidade de ajudantes'],['helper_rate','Valor por ajudante (R$)'],['parking','Estacionamentos (R$)'],['other','Outras despesas (R$)']] as const

export function CostBudget({planId,sourceRevision}:{planId:number;sourceRevision?:number}){
  const [data,setData]=useState<Response>(),[values,setValues]=useState<Record<string,string>>({}),[reason,setReason]=useState(''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[success,setSuccess]=useState(false)
  const pending=useRef(false)
  const [history,setHistory]=useState<unknown[]>()
  function apply(result:Response){setData(result);setValues(Object.fromEntries(fields.map(([key])=>[key,String(result.current?.inputs[key]??result.defaults[key]??(['distance_km','average_km_l','fuel_price'].includes(key)?'':'0'))])));setReason('');setHistory(undefined)}
  useEffect(()=>{let active=true;setData(undefined);setError('');setSuccess(false);api<Response>(`/costs/plans/${planId}`).then(r=>{if(active)apply(r)}).catch(e=>{if(active)setError(e.message)});return()=>{active=false}},[planId,sourceRevision])
  async function save(){if(pending.current||!data)return;pending.current=true;setBusy(true);setError('');setSuccess(false);try{const body={...values,distance_km:values.distance_km||null,average_km_l:values.average_km_l||null,fuel_price:values.fuel_price||null,revision:data.revision,plan_revision:data.plan_revision,reason};apply(await api<Response>(`/costs/plans/${planId}`,{method:'PUT',body:JSON.stringify(body)}));setSuccess(true)}catch(e){setError((e as Error).message)}finally{pending.current=false;setBusy(false)}}
  return <section className="panel cost-budget"><h2>Despesas previstas</h2><p>Dados do roteirizador e do veículo são reaproveitados ao criar o orçamento. Ajustes exigem justificativa. Salve o planejamento antes de orçar.</p>{error&&<Alert>{error}</Alert>}{success&&<Alert tone="success">Orçamento registrado com auditoria.</Alert>}
    {data&&<><form onSubmit={e=>{e.preventDefault();save()}}><fieldset disabled={busy} className="cost-fields">{fields.map(([key,label])=><label key={key}>{label}<input type="number" min="0" step={key==='helpers'?'1':key==='distance_km'||key==='average_km_l'||key==='fuel_price'||key==='overtime_hours'?'0.0001':'0.01'} value={values[key]??''} onChange={e=>{setValues(v=>({...v,[key]:e.target.value}));setSuccess(false)}}/></label>)}<label className="cost-wide">Justificativa do orçamento / ajuste<input required minLength={3} maxLength={1000} value={reason} onChange={e=>setReason(e.target.value)}/></label><Button type="submit" loading={busy}>Salvar orçamento</Button></fieldset></form>
    {data.current&&<div className="cost-totals"><p>Orçamento original: <strong>{currency(data.original?.total)}</strong></p><p>Previsão vigente: <strong>{currency(data.current.total)}</strong></p><p>Litros estimados: {data.current.liters==null?'Indisponível':Number(data.current.liters).toLocaleString('pt-BR',{maximumFractionDigits:3})}</p><p>Subtotal conhecido: {currency(data.current.known_total)}</p><small>Última justificativa: {data.current.reason}. Revisão {data.revision}. Sem dados de combustível, o total permanece indisponível.</small><Button variant="ghost" onClick={()=>api<unknown[]>(`/costs/plans/${planId}/audit`).then(setHistory).catch(e=>setError(e.message))}>Histórico do orçamento</Button>{history&&<pre className="cost-history">{JSON.stringify(history,null,2)}</pre>}</div>}</>}
  </section>
}
