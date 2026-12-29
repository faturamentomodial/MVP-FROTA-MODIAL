import { useState } from 'react'
import { AddressPicker } from './AddressPicker'
import { Alert, Button } from './UI'
import { api } from '../services/api'
import type { Note, Point, InvoiceLookup } from '../types/routePlans'
import { routePoint } from '../utils/routePoint'
import type { GeocodingResult } from './LocationEditor'
import './planning.css'

const empty=():Partial<Note>=>({number:'',volumes:null,weight_kg:null,volume_m3:null,service_minutes:null,operation:'DELIVERY',source:'MANUAL',external_id:null,field_sources:{}})
const importedData=(n:InvoiceLookup):Partial<Note>=>({number:n.number,external_id:n.external_id,company:n.company,series:n.series,partner:n.partner,volumes:n.volumes,weight_kg:n.weight_kg??null,volume_m3:n.volume_m3??null,source:n.source,field_sources:n.field_sources??{}})
const key=(n:Partial<Note>)=>n.external_id?`id:${n.external_id}`:`${n.number}|${n.company??''}|${n.series??''}`
const invoiceNumber=(number:string)=>number.replace(/^0+(?=\d)/,'')
const localInput=(date?:string|null)=>date?new Date(new Date(date).getTime()-new Date(date).getTimezoneOffset()*60000).toISOString().slice(0,16):''
export function InvoicePlanner({notes,onChange}:{notes:Note[];onChange:(notes:Note[])=>void}) {
  const [draft,setDraft]=useState<Partial<Note>>(empty),[destination,setDestination]=useState<Point|null>(null),[query,setQuery]=useState('')
  const [batch,setBatch]=useState(''),[matches,setMatches]=useState<InvoiceLookup[]>([]),[busy,setBusy]=useState(false),[error,setError]=useState(''),[editing,setEditing]=useState<number|null>(null)
  function patch(values:Partial<Note>){setDraft(d=>({...d,...values,field_sources:{...d.field_sources,...Object.fromEntries(Object.keys(values).map(k=>[k,'MANUAL' as const]))}}))}
  function reset(){setDraft(empty());setDestination(null);setQuery('');setEditing(null)}
  function add(){
    if(!destination||!draft.number?.trim())return
    const note={...draft,number:draft.number.trim(),destination:routePoint(destination)} as Note
    if(notes.some((n,i)=>i!==editing&&key(n)===key(note))){setError('Nota já incluída neste planejamento.');return}
    onChange(editing==null?[...notes,note]:notes.map((n,i)=>i===editing?note:n));reset();setError('')
  }
  async function lookup(){setBusy(true);setError('');try{
    const numbers=[...new Set(batch.split(/[\s,;]+/).filter(Boolean))]
    if(!numbers.length||numbers.length>100||numbers.some(n=>!/^\d{1,18}$/.test(n)))throw new Error('Informe de 1 a 100 números válidos, separados por espaço, vírgula ou linha.')
    const result=await api<{invoices:InvoiceLookup[]}>('/route-plans/invoice-lookup-batch',{method:'POST',body:JSON.stringify({numbers})})
    setMatches(result.invoices);const missing=numbers.filter(n=>!result.invoices.some(i=>invoiceNumber(i.number)===invoiceNumber(n)));if(missing.length&&result.invoices.length)setError(`Notas não encontradas: ${missing.join(', ')}.`);if(!result.invoices.length)setError('Nenhuma nota encontrada. É possível informar os dados manualmente.')
  }catch(e){setError((e as Error).message)}finally{setBusy(false)}}
  function select(n:InvoiceLookup){setDraft({...empty(),...importedData(n)});setQuery(n.address);setDestination(null);setEditing(null)}
  async function prepareBatch(){setBusy(true);setError('');const added=[...notes], unresolved:InvoiceLookup[]=[];const problems:string[]=[]
    const locations=new Map<string,GeocodingResult|Error>()
    try{for(const note of matches){
      if(added.some(n=>key(n)===key(note)))continue
      if(matches.filter(n=>invoiceNumber(n.number)===invoiceNumber(note.number)).length>1){unresolved.push(note);continue}
      if(added.length>=100||note.address.length<5){unresolved.push(note);continue}
      try{
        if(!locations.has(note.address)){
          if(locations.size)await new Promise(resolve=>setTimeout(resolve,1100))
          try{locations.set(note.address,await api<GeocodingResult>(`/route-plans/geocode?address=${encodeURIComponent(note.address)}`))}
          catch(e){locations.set(note.address,e instanceof Error?e:new Error(String(e)))}
        }
        const found=locations.get(note.address)!
        if(found instanceof Error)throw found
        const p=found.selected??(found.candidates.length===1?found.candidates[0]:null)
        if(!p||!(p.manual_confirmed||p.precision==='building')){unresolved.push(note);continue}
        const data=importedData(note)
        added.push({...empty(),...data,destination:{address:note.address,latitude:p.latitude,longitude:p.longitude}} as Note)
      }catch(e){unresolved.push(note);problems.push((e as Error).message)}
    }
    onChange(added);setMatches(unresolved)
    if(unresolved.length)setError(`${unresolved.length} notas exigem seleção de empresa/série ou complemento manual de endereço. ${problems[0]??''}`)
    }finally{setBusy(false)}
  }
  return <div className="invoice-planner"><h3>Notas fiscais e carga</h3><fieldset disabled={busy}>
    <label>Consultar notas em lote<textarea rows={2} value={batch} onChange={e=>setBatch(e.target.value)} placeholder="Ex.: 1024, 1025, 1026"/></label>
    <div className="action-stack"><Button variant="secondary" onClick={lookup} disabled={!batch.trim()}>Consultar lote no Sankhya</Button>{matches.length>0&&<Button variant="secondary" onClick={prepareBatch}>Incluir lote com endereços confirmados</Button>}</div>
    <p className="muted">NUNOTA identifica a nota; empresa e série distinguem números iguais. Endereços ambíguos exigem seleção. Peso em kg e cubagem em m³; valores ausentes ficam em branco.</p>
    {matches.map(n=><Button variant="secondary" key={key(n)} onClick={()=>select(n)}>NF {n.number} · Empresa {n.company} · Série {n.series||'?'} · {n.partner} · NUNOTA {n.external_id}</Button>)}
    {error&&<Alert>{error}</Alert>}
    <details open={editing!=null||!!draft.number}><summary>{editing==null?'Incluir ou completar uma nota':'Editar nota'}</summary>
      <div className="form-row"><label>Número da nota<input value={draft.number??''} maxLength={80} onChange={e=>patch({number:e.target.value})}/></label><label>NUNOTA<input value={draft.external_id??''} maxLength={120} onChange={e=>patch({external_id:e.target.value||null})}/></label><label>Empresa<input value={draft.company??''} maxLength={80} onChange={e=>patch({company:e.target.value})}/></label><label>Série<input value={draft.series??''} maxLength={80} onChange={e=>patch({series:e.target.value})}/></label></div>
      <label>Cliente<input value={draft.partner??''} maxLength={300} onChange={e=>patch({partner:e.target.value})}/></label>
      <div className="form-row">{([['volumes','Volumes'],['weight_kg','Peso bruto (kg)'],['volume_m3','Cubagem (m³)'],['service_minutes','Atendimento (min)']] as const).map(([field,label])=><label key={field}>{label}<input type="number" min={field==='volumes'?1:0} step={field==='volumes'?1:'any'} placeholder="Desconhecido" value={draft[field]??''} onChange={e=>patch({[field]:e.target.value===''?null:Number(e.target.value)})}/><small>Origem: {draft.field_sources?.[field]??'MANUAL'}</small></label>)}</div>
      <div className="form-row"><label>Operação<select value={draft.operation??'DELIVERY'} onChange={e=>patch({operation:e.target.value as Note['operation']})}><option value="DELIVERY">Entrega</option><option value="PICKUP">Coleta</option></select></label><label>Atender a partir de<input type="datetime-local" value={localInput(draft.window_start)} onChange={e=>patch({window_start:e.target.value?new Date(e.target.value).toISOString():null})}/></label><label>Atender até<input type="datetime-local" value={localInput(draft.window_end)} onChange={e=>patch({window_end:e.target.value?new Date(e.target.value).toISOString():null})}/></label></div>
      <label>Tipos de veículo proibidos neste cliente (separados por vírgula)<input value={draft.forbidden_vehicle_types?.join(', ')??''} onChange={e=>patch({forbidden_vehicle_types:e.target.value.split(',').map(v=>v.trim()).filter(Boolean)})}/></label>
      <AddressPicker label="Destino da nota" initialAddress={query} onQueryChange={q=>{setQuery(q);setDestination(null);setDraft(d=>({...d,field_sources:{...d.field_sources,address:'MANUAL'}}))}} onSelect={p=>{setDestination(p);setDraft(d=>({...d,field_sources:{...d.field_sources,address:d.field_sources?.address??'MANUAL'}}))}}/>
      {destination&&<p>Destino selecionado: {destination.address}</p>}
      <div className="action-stack"><Button disabled={!destination||!draft.number?.trim()||(editing==null&&notes.length>=100)} onClick={add}>{editing==null?'Adicionar nota':'Salvar edição da nota'}</Button><Button variant="ghost" onClick={reset}>Limpar edição</Button></div>
    </details>
    <ol className="planning-notes">{notes.map((note,i)=><li key={`${key(note)}-${i}`}><div><strong>{note.operation==='PICKUP'?'Coleta':'Entrega'} · NF {note.number}</strong><p>{note.partner} · {note.destination.address}</p><small>{note.volumes??'—'} volumes · {note.weight_kg??'—'} kg · {note.volume_m3??'—'} m³ · {note.source} · NUNOTA {note.external_id??'—'} · Empresa {note.company??'—'} / Série {note.series??'—'}</small></div><div className="action-stack"><Button variant="secondary" aria-label={`Subir NF ${note.number}`} disabled={i===0} onClick={()=>{const items=[...notes];[items[i-1],items[i]]=[items[i],items[i-1]];onChange(items)}}>↑</Button><Button variant="secondary" aria-label={`Descer NF ${note.number}`} disabled={i===notes.length-1} onClick={()=>{const items=[...notes];[items[i+1],items[i]]=[items[i],items[i+1]];onChange(items)}}>↓</Button><Button variant="secondary" onClick={()=>{setDraft(note);setDestination(note.destination);setQuery(note.destination.address);setEditing(i)}}>Editar</Button><Button variant="danger" onClick={()=>{onChange(notes.filter((_,j)=>i!==j));reset()}}>Remover</Button></div></li>)}</ol>
    </fieldset></div>
}
