// Isolated browser QA. API responses below are test fixtures, never production data.
// npm install --prefix <external-directory> playwright --no-save
// PLAYWRIGHT_MODULE points to that installation's playwright/index.mjs.
import assert from 'node:assert/strict'
import { mkdir, writeFile } from 'node:fs/promises'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'
const { chromium } = await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE).href)
const output = resolve(process.env.QA_OUTPUT || '../docs/previews/tracking-homologacao')
await mkdir(output, {recursive: true})
const browser = await chromium.launch({headless: true, executablePath: process.env.QA_CHROMIUM_PATH || undefined})
const results = []
const user = {id: 1, nome: 'Homologação local', email: 'teste@example.invalid', role: 'ADMIN', ativo: true}
let fleet
let occurrenceFailure = false
let occurrenceRequests = []
const initialFleet = () => ({provider_ready: true, checked_at: new Date().toISOString(), message: '', items: [
  [1, 'TEST-VAN', 'Peugeot Expert', 'Furgão', 'EM_MOVIMENTO', -23.5505, -46.6333],
  [2, 'STS6H84', 'Modelo aprovado caminhão grande', 'Baú', 'PARADO', -23.558, -46.62],
  [3, 'GAW4J82', 'Kia Bongo', 'Baú', 'EM_MOVIMENTO', -23.543, -46.62],
  [4, 'TEST-TRUCK', 'Caminhão grande', 'Truck', 'SEM_COMUNICACAO', -23.551, -46.607],
  [5, 'TEST-INVALID', 'Inválido', 'Baú', 'DESCONHECIDO', 100, -46.60],
].map(([id, placa, modelo, tipo, status, latitude, longitude]) => ({vehicle_id:id, placa, modelo, tipo, status,
  tracker_id:`test-${id}`,tracking_active:true,trip_id:null,driver_name:null,trip_started_at:null,
  position:{latitude,longitude,recorded_at:new Date().toISOString(),speed:status==='PARADO'?0:30,address:null}}))})

async function setup(size, before = false, role = 'ADMIN', path = '/admin/rastreamento') {
  const page = await browser.newPage({viewport:size, reducedMotion:'no-preference'})
  page.setDefaultTimeout(15000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  await page.addInitScript(({user,role}) => {
    localStorage.setItem('fleet_token','isolated-qa-token')
    localStorage.setItem('fleet_user',JSON.stringify({...user,role}))
  }, {user,role})
  await page.route('**/api/**', async route => {
    const url = new URL(route.request().url())
    let data
    if(url.pathname.endsWith('/auth/me')) data = {...user,role}
    else if(url.pathname.endsWith('/tracking')) data = fleet
    else if(url.pathname.endsWith('/history')) data = fleet.items.slice(0,3).map(v=>v.position)
    else if(url.pathname.endsWith('/operations')) data = {
      generated_at:new Date().toISOString(),vehicles:fleet.items.slice(0,4),
      routes:[{id:'qa-route',name:'Percurso de teste',vehicle_id:3,driver_id:1,trip_id:null,status:'PROGRAMADA',
        next_stops:[],progress_percent:null,delay_minutes:null,href:'/admin/rotas',estimate_reason:'Homologação',
        planned_geometry:{coordinates:[[-46.62,-23.543],[-46.615,-23.55],[-46.61,-23.554]]}}],
      alerts:[{id:'ocorrencia-qa',category:'OCORRENCIA',priority:'MEDIA',title:'Ocorrência de teste',
        href:'/admin/ocorrencias?occurrence=1',vehicle_id:3}],indicators:{},
      integration:{configured:true,enabled:true,last_success_at:new Date().toISOString(),error:null},
      filter_options:{vehicles:[],drivers:[],routes:[]},
    }
    else if(url.pathname.endsWith('/occurrences')) {
      occurrenceRequests.push(url.search)
      if(occurrenceFailure) return route.fulfill({status:503,json:{detail:'QA unavailable'}})
      if(url.searchParams.get('status')==='ABERTA') {
        const second = url.searchParams.get('page')==='2'
        data = {items:[{id:second?2:1,vehicle_id:second?3:999,status:'ABERTA'}],total:2,page:second?2:1,page_size:100}
      } else data = {items:[],total:0,page:1,page_size:100}
    } else data = {}
    return route.fulfill({json:data})
  })
  await page.goto(`http://127.0.0.1:${before?'5179':'5180'}${path}`)
  await page.locator('.tracking-vehicle-marker').first().waitFor()
  await page.evaluate(() => {
    const banner = document.createElement('div')
    banner.textContent = 'HOMOLOGAÇÃO LOCAL • DADOS DE TESTE • SEM CONEXÃO À FROTA REAL'
    banner.style.cssText='position:fixed;top:0;left:0;right:0;background:#25262b;color:white;padding:4px;text-align:center;font:10px sans-serif;z-index:99999;pointer-events:none'
    document.body.append(banner)
  })
  await page.waitForTimeout(900)
  return {page,errors}
}
const marker = (page, plate) => page.locator(`.tracking-vehicle-marker[title^="${plate} ·"]`)
try {
  // Baseline skips invalid-coordinate fixture: old code has no validation.
  fleet=initialFleet();fleet.items.pop()
  const before=await setup({width:1440,height:1050},true)
  await before.page.screenshot({path:resolve(output,'antes-desktop.png'),fullPage:true})
  assert.deepEqual(before.errors,[])
  await before.page.close()

  fleet=initialFleet()
  const {page,errors}=await setup({width:1440,height:1050})
  assert.equal(await page.locator('.tracking-vehicle-marker').count(),4)
  assert.ok(await page.locator('.fleet-marker-visual img').evaluateAll(es=>es.every(e=>e.getBoundingClientRect().width<=110&&e.getBoundingClientRect().height<=110)))
  assert.match(await marker(page,'GAW4J82').locator('img').getAttribute('src'),/bongo\.webp/)
  assert.match(await marker(page,'STS6H84').locator('img').getAttribute('src'),/large-truck-isometric\.webp/)
  assert.match(await marker(page,'TEST-VAN').locator('img').getAttribute('src'),/van-expert\.webp/)
  assert.equal(await marker(page,'GAW4J82').locator('.fleet-marker-status').evaluate(e=>e.style.backgroundColor),'rgb(220, 38, 38)')
  assert.equal(await marker(page,'STS6H84').locator('.fleet-marker-status').evaluate(e=>e.style.backgroundColor),'rgb(37, 99, 235)')
  assert.equal(await marker(page,'TEST-VAN').locator('.fleet-marker-status').evaluate(e=>e.style.backgroundColor),'rgb(22, 163, 74)')
  assert.equal(await marker(page,'TEST-TRUCK').locator('.fleet-marker-status').evaluate(e=>e.style.backgroundColor),'rgb(156, 163, 175)')
  assert.ok(occurrenceRequests.some(q=>q.includes('page=2')))
  await page.screenshot({path:resolve(output,'depois-desktop.png'),fullPage:true})
  results.push('Desktop: modelos, placas, quatro cores e paginação das ocorrências; coordenada inválida omitida')

  await marker(page,'GAW4J82').click()
  await page.locator('.fleet-marker.is-selected').waitFor()
  await page.waitForTimeout(500)
  assert.match(await page.locator('.leaflet-popup-content').innerText(),/GAW4J82.*Ocorrência ativa.*Em movimento/)
  await page.screenshot({path:resolve(output,'depois-selecionado.png'),fullPage:true})
  const originalSize=await marker(page,'GAW4J82').locator('.fleet-marker').evaluate(e=>e.style.getPropertyValue('--vehicle-size'))
  await page.locator('.leaflet-control-zoom-out').click({clickCount:3,delay:350})
  await page.waitForTimeout(500)
  const smallerSize=await marker(page,'GAW4J82').locator('.fleet-marker').evaluate(e=>e.style.getPropertyValue('--vehicle-size'))
  assert.ok(parseInt(smallerSize)<parseInt(originalSize))
  await page.screenshot({path:resolve(output,'depois-zoom-afastado.png'),fullPage:true})

  // Real updates reuse the Leaflet marker and preserve the manually chosen zoom.
  await marker(page,'GAW4J82').evaluate(e=>{window.qaMarker=e;window.qaStart=e.style.transform})
  fleet.items[2].position.latitude+=.004
  await page.getByRole('button',{name:'Atualizar',exact:true}).click()
  await page.waitForTimeout(1100)
  assert.equal(await marker(page,'GAW4J82').evaluate(e=>e===window.qaMarker),true)
  assert.notEqual(await marker(page,'GAW4J82').evaluate(e=>e.style.transform),await page.evaluate(()=>window.qaStart))
  assert.equal(await marker(page,'GAW4J82').locator('.fleet-marker').evaluate(e=>e.style.getPropertyValue('--vehicle-size')),smallerSize)
  results.push('Seleção e popup preservam status; zoom adapta ícones; atualização reutiliza marcador e preserva zoom')

  // Coincident vehicles retain their positions; only labels are deconflicted.
  for(const v of fleet.items.slice(0,4))v.position={...fleet.items[2].position}
  await page.getByRole('button',{name:'Atualizar',exact:true}).click()
  await page.waitForTimeout(1100)
  await page.mouse.move(0,0)
  const visibleLabels=await page.locator('.fleet-marker-plate').evaluateAll(es=>es.filter(e=>getComputedStyle(e).visibility==='visible').map(e=>e.textContent))
  assert.deepEqual(visibleLabels,['GAW4J82'])
  await page.screenshot({path:resolve(output,'depois-etiquetas-proximas.png'),fullPage:true})
  results.push('Colisão: etiqueta selecionada tem prioridade, sem deslocar coordenadas dos veículos')

  await page.getByRole('button',{name:'Ver rota percorrida · 24 horas'}).click()
  await page.locator('path.leaflet-interactive').waitFor({state:'attached'})
  await page.getByRole('button',{name:'Tela cheia',exact:true}).click()
  await page.waitForFunction(()=>!!document.fullscreenElement)
  await page.getByRole('button',{name:'Sair da tela cheia',exact:true}).click()
  await page.waitForFunction(()=>!document.fullscreenElement)
  assert.deepEqual(errors,[])
  await page.close()
  results.push('Histórico e tela cheia aprovados; zero erros JavaScript')

  for(const [name,size] of [['tablet',{width:820,height:1180}],['mobile',{width:390,height:844}]]) {
    fleet=initialFleet()
    const view=await setup(size)
    assert.equal(await view.page.locator('.tracking-vehicle-marker').count(),4)
    assert.equal(await view.page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true)
    await view.page.screenshot({path:resolve(output,`depois-${name}.png`),fullPage:true})
    assert.deepEqual(view.errors,[])
    await view.page.close()
    results.push(`${name}: quatro marcadores, sem transbordamento horizontal e sem erros JavaScript`)
  }

  fleet=initialFleet();occurrenceRequests=[]
  const purchases=await setup({width:1440,height:1000},false,'COMPRAS')
  assert.equal(occurrenceRequests.length,0)
  assert.equal(await marker(purchases.page,'GAW4J82').locator('.fleet-marker-status').evaluate(e=>e.style.backgroundColor),'rgb(22, 163, 74)')
  await purchases.page.close()
  results.push('COMPRAS: nenhuma consulta de ocorrências sem permissão, status original mantido')

  occurrenceFailure=true;fleet=initialFleet()
  const failed=await setup({width:1440,height:1000})
  assert.ok(await failed.page.getByText('Não foi possível verificar ocorrências ativas.',{exact:false}).isVisible())
  assert.equal(await marker(failed.page,'GAW4J82').locator('.fleet-marker-status').evaluate(e=>e.style.backgroundColor),'rgb(22, 163, 74)')
  await failed.page.close()
  results.push('Falha de ocorrências: aviso explícito, sem simular ocorrência nem ausência confirmada')

  fleet={...initialFleet(),items:[]};occurrenceFailure=false
  const empty=await setupEmpty()
  await empty.close()
  results.push('Frota vazia: aviso sem posições disponíveis, nenhum marcador')

  fleet=initialFleet();fleet.items[3].status='ATUALIZADA'
  for(const [name,size] of [['desktop',{width:1440,height:1050}],['mobile',{width:390,height:844}]]) {
    const central=await setup(size,false,'ADMIN','/admin/central-operacoes')
    assert.equal(await central.page.locator('.tracking-vehicle-marker').count(),4)
    assert.equal(await marker(central.page,'GAW4J82').locator('.fleet-marker-status').evaluate(e=>e.style.backgroundColor),'rgb(220, 38, 38)')
    assert.match(await marker(central.page,'TEST-TRUCK').getAttribute('title'),/GPS atualizado/)
    await marker(central.page,'GAW4J82').click()
    await central.page.locator('path[stroke-dasharray="8 6"]').waitFor({state:'attached'})
    await central.page.waitForTimeout(500)
    assert.equal(await central.page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true)
    await central.page.screenshot({path:resolve(output,`central-${name}.png`),fullPage:true})
    assert.deepEqual(central.errors,[])
    await central.page.close()
    results.push(`Central V2 ${name}: modelos, ocorrência real do snapshot, seleção, percurso planejado tracejado e ATUALIZADA preservados`)
  }
  await writeFile(resolve(output,'resultados.json'),JSON.stringify({environment:'Isolated test fixtures; not live fleet',results},null,2))
  console.log(JSON.stringify(results,null,2))
} finally {await browser.close()}

async function setupEmpty() {
  const page=await browser.newPage()
  await page.addInitScript(user=>{localStorage.setItem('fleet_token','qa');localStorage.setItem('fleet_user',JSON.stringify(user))},user)
  await page.route('**/api/**',route=>route.fulfill({json:route.request().url().includes('/auth/me')?user:route.request().url().includes('/occurrences')?{items:[],total:0}:fleet}))
  await page.goto('http://127.0.0.1:5180/admin/rastreamento')
  await page.getByText('Sem posições disponíveis',{exact:true}).waitFor()
  assert.equal(await page.locator('.tracking-vehicle-marker').count(),0)
  return page
}
