import type { Plan } from '../types/routePlans'
import { Alert } from './UI'
import './planning.css'

const value=(n:number|null|undefined, unit='')=>n==null?'Não informado':`${n.toLocaleString('pt-BR',{maximumFractionDigits:2})}${unit}`
export const planningDate=(date:string|null|undefined)=>date?new Date(date).toLocaleString('pt-BR'):'Indisponível'
export function PlanningSummary({plan}:{plan:Plan}) {
  const result=plan.result, p=result?.planning
  if(!result)return <p className="muted">Calcule para atualizar os indicadores e conferir a sequência.</p>
  return <div className="planning-summary" aria-live="polite">
    <div className="planning-metrics">{[
      ['Distância estimada',value(result.distance/1000,' km')],['Direção estimada',value(result.duration/60,' min')],
      ['Duração com atendimentos',value(p?.total_seconds==null?null:p.total_seconds/60,' min')],['Retorno previsto',planningDate(p?.return_at)],
      ['Peso das mercadorias',value(p?.total_weight_kg,' kg')],['Cubagem das mercadorias',value(p?.total_volume_m3,' m³')],
      ['Volumes',value(p?.total_volumes)],['Pico de ocupação · peso',value(p?.weight_occupancy_percent,'%')],['Pico de ocupação · cubagem',value(p?.volume_occupancy_percent,'%')]
    ].map(([label,text])=><article key={label}><span>{label}</span><strong>{text}</strong></article>)}</div>
    {p&&<p><strong>{p.feasible?'Sequência calculada':'Sequência com violações'}</strong> · {p.algorithm} · {p.optimality_proven?'Ótima para a matriz e restrições verificadas':'Sem comprovação de ótimo global'}</p>}
    {p?.violations.map((message,i)=><Alert key={i}>{message}</Alert>)}
    {p?.warnings.length? <details open><summary>Alertas e restrições não verificadas ({p.warnings.length})</summary><ul>{p.warnings.map(w=><li key={w}>{w}</li>)}</ul></details>:null}
    {p?.timeline.length? <div className="table-wrap"><table><thead><tr><th>Ordem sugerida</th><th>Endereço e notas</th><th>Atendimento previsto</th><th>Carga após parada</th></tr></thead><tbody>{p.timeline.map((stop,i)=><tr key={i}><td>{i+1}</td><td>{stop.address}<small>{stop.invoices.join(', ')}</small></td><td>{planningDate(stop.arrival_at)}</td><td>{value(stop.weight_kg,' kg')} · {value(stop.volume_m3,' m³')}</td></tr>)}</tbody></table></div>:null}
  </div>
}
