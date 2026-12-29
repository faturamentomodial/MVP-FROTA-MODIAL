"""Browser integration against disposable SQLite and offline provider boundaries."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent/'ui-roteirizador'
OUT.mkdir(exist_ok=True)
TEST=Path(tempfile.mkdtemp(prefix='modial-etapa4-ui-roteirizador-'))
os.environ.update(DATABASE_URL='sqlite+pysqlite:///'+(TEST/'ui.db').as_posix(),ENVIRONMENT='test',
    SECRET_KEY='isolated-browser-stage-two-test-only-key-123456',TRACKING_SYNC_ENABLED='false',
    POSITRON_LOGIN='',POSITRON_PASSWORD='',GEOAPIFY_API_KEY='',SANKHYA_CLIENT_ID='',
    SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',FRONTEND_DIST=str(ROOT/'frontend/dist'),
    ROUTES_ROUTER_PROVIDER='osrm',ROUTES_GEOCODER_PROVIDER='nominatim',CORS_ORIGINS='http://127.0.0.1:18083')
sys.path.insert(0,str(ROOT/'backend'))
from app.core.database import Base,engine,SessionLocal
from app.core.security import get_password_hash
from app.models import User,Driver,Vehicle
from app.models.enums import UserRole
from app.models.route_plans import RoutePlan
from app.services import route_planning as provider
from app.services.route_stops import invoice_key
sys.path.insert(0,str(ROOT/'backend/tests'))
from test_route_plans import fake_matrix,fake_geometry
provider.matrix=fake_matrix;provider.geometry=fake_geometry
Base.metadata.create_all(engine)
with SessionLocal() as db:
    admin=User(nome='Gestor de teste',email='admin@example.com',senha_hash=get_password_hash('Browser@123'),role=UserRole.ADMIN)
    user=User(nome='Motorista de teste',email='driver@example.com',senha_hash=get_password_hash('Browser@123'),role=UserRole.MOTORISTA)
    db.add_all([admin,user]);db.flush()
    driver=Driver(nome='Motorista de teste',user_id=user.id)
    vehicle=Vehicle(placa='TST2A01',marca='VW',modelo='Delivery',tipo='Baú',km_atual=1000,max_weight_kg=200,max_volume_m3=8,average_km_l=6.5)
    db.add_all([driver,vehicle]);db.flush()
    def point(i):return dict(address=f'Rua de teste {i}, São Paulo SP',latitude=-23.55+i*.01,longitude=-46.63)
    notes=[dict(number=str(100+i),external_id=str(900+i),company='1',series='A',partner=f'Cliente de teste {i}',
        destination=point(i),volumes=3,weight_kg=50,volume_m3=2,operation='DELIVERY' if i==1 else 'PICKUP',service_minutes=15,
        source='MANUAL',field_sources={'weight_kg':'MANUAL','volume_m3':'MANUAL'}) for i in (1,2)]
    data=dict(name='Planejamento logístico de teste',vehicle_id=vehicle.id,driver_id=driver.id,profile='truck',objective='duration',origin=point(0),return_point=point(3),departure_at='2026-12-28T08:00:00-03:00',invoices=notes)
    provider.calculate_planning(data,vehicle=provider.vehicle_planning_data(vehicle))
    plan=RoutePlan(created_by=admin.id,data=data)
    db.add(plan);db.commit();plan_id=plan.id

# Provider stubs exist only in this isolated subprocess, never in product code.
server_code="""import os,sys
assert os.environ['ENVIRONMENT']=='test' and 'modial-etapa4-ui-roteirizador-' in os.environ['DATABASE_URL']
sys.path.insert(0,'tests')
from test_route_plans import fake_matrix,fake_geometry
from app.services import route_planning
route_planning.matrix=fake_matrix;route_planning.geometry=fake_geometry
import uvicorn
uvicorn.run('app.main:app',host='127.0.0.1',port=18083)
"""
log=open(OUT/'browser-server.log','w',encoding='utf8')
server=subprocess.Popen([sys.executable,'-c',server_code],cwd=ROOT/'backend',env=os.environ.copy(),stdout=log,stderr=log,
    creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
BASE='http://127.0.0.1:18083'
result={'checks':[],'screenshots':[],'database':str(TEST/'ui.db')}
try:
    for _ in range(100):
        try:urlopen(BASE+'/health',timeout=1);break
        except Exception:
            if server.poll() is not None:raise RuntimeError('Test server stopped')
            time.sleep(.2)
    from playwright.sync_api import sync_playwright,expect
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(BASE+'/') else route.abort())
        errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(BASE+'/login')
        page.get_by_label('E-mail',exact=True).fill('admin@example.com');page.get_by_label('Senha',exact=True).fill('Browser@123')
        page.get_by_role('button',name='Entrar',exact=False).click()
        page.wait_for_url(BASE+'/admin')
        page.goto(BASE+'/admin/rotas')
        page.locator('.route-history-open').filter(has_text='Planejamento logístico de teste').click()
        expect(page.locator('.planning-metrics')).to_contain_text('100 kg')
        expect(page.locator('.planning-metrics')).to_contain_text('4 m³')
        expect(page.locator('.planning-summary tbody tr')).to_have_count(2)
        expect(page.locator('.planning-editor .leaflet-container')).to_be_visible()
        def capture(name):
            page.evaluate("""() => {const node=document.querySelector('.admin-page');let mark=document.getElementById('test-watermark');if(!mark){mark=document.createElement('p');mark.id='test-watermark';mark.textContent='AMBIENTE ISOLADO — DADOS DE TESTE';mark.style='background:#292b30;color:white;padding:12px';node.prepend(mark)}}""")
            page.screenshot(path=str(OUT/name),full_page=True);result['screenshots'].append(name)
        capture('roteirizador-desktop.png')
        result['checks'].append('Login, abertura de plano, indicadores do backend, horários por parada e mapa')
        page.get_by_role('button',name='Subir NF 102',exact=True).click()
        expect(page.get_by_text('Calcule para atualizar os indicadores e conferir a sequência.',exact=True)).to_be_visible()
        page.get_by_role('button',name='Calcular ordem manual e salvar',exact=True).click()
        expect(page.locator('.planning-summary tbody tr').first).to_contain_text('102')
        result['checks'].append('Ordem manual persistida e indicadores recalculados pelo backend')
        page.get_by_role('button',name='Confirmar planejamento',exact=True).click()
        expect(page.get_by_role('button',name='Otimizar e salvar',exact=True)).to_be_disabled()
        expect(page.get_by_role('button',name='Cancelar confirmação e alterar rota',exact=True)).to_be_visible()
        result['checks'].append('Confirmação protege edição e otimização')
        page.set_viewport_size({'width':390,'height':844})
        capture('roteirizador-mobile.png')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        result['checks'].append('Responsividade 390px sem overflow horizontal')
        page.set_viewport_size({'width':1440,'height':1000})
        page.goto(BASE+'/admin/central-operacoes')
        card=page.locator('.ops-route').filter(has_text='Planejamento logístico de teste')
        expect(card).to_contain_text('Retorno planejado:')
        expect(card).not_to_contain_text('Retorno planejado: Indisponível')
        page.get_by_label('Veículo',exact=True).select_option('1')
        capture('central-planejamento.png')
        result['checks'].append('Central conserva o planejamento e mostra as mesmas previsões')
        page.goto(BASE+'/admin/veiculos')
        page.locator('.row-actions button').first.click()
        expect(page.get_by_label('Capacidade de carga (kg)',exact=True)).to_have_value('200')
        expect(page.get_by_label('Consumo médio (km/l)',exact=True)).to_have_value('6.5')
        capture('cadastro-capacidade.png')
        result['checks'].append('Cadastro existente apresenta capacidade, consumo e restrições configuráveis')
        page.goto(BASE+'/admin/rotas')
        editor=page.locator('.planning-editor .invoice-planner')
        numbers=['9007199254740992','9007199254740993']
        batch=[dict(number=n,external_id=n,company='1',series='A',partner='Cliente de teste',
            volumes=1,address='Rua compartilhada de teste, São Paulo SP',source='SANKHYA') for n in numbers]
        # HTTP boundaries only: preserve the actual editor and its inclusion logic.
        page.route('**/api/route-plans/invoice-lookup-batch',lambda route:route.fulfill(json={'invoices':batch[:1]}))
        editor.get_by_label('Consultar notas em lote',exact=True).fill(','.join(numbers))
        editor.get_by_role('button',name='Consultar lote no Sankhya',exact=True).click()
        expect(editor.get_by_text('Notas não encontradas: '+numbers[1]+'.',exact=True)).to_be_visible()
        page.unroute('**/api/route-plans/invoice-lookup-batch')
        page.route('**/api/route-plans/invoice-lookup-batch',lambda route:route.fulfill(json={'invoices':batch}))
        calls=[]
        def geocode_shared(route):
            calls.append(route.request.url)
            route.fulfill(json={'candidates':[dict(address=batch[0]['address'],latitude=-23.55,
                longitude=-46.63,precision='building')]})
        page.route('**/api/route-plans/geocode?*',geocode_shared)
        editor.get_by_role('button',name='Consultar lote no Sankhya',exact=True).click()
        expect(editor.get_by_role('button',name='NF '+numbers[1],exact=False)).to_be_visible()
        editor.get_by_role('button',name='Incluir lote com endereços confirmados',exact=True).click()
        expect(editor.locator('.planning-notes li')).to_have_count(2)
        for number in numbers:expect(editor.locator('.planning-notes')).to_contain_text(number)
        assert len(calls)==1,calls
        result['checks'].append('NF longas distintas sem perda de precisão; lote com endereço repetido faz uma única geocodificação')
        assert not errors,errors
        result['javascript_errors']=errors
        result['completed']=True
        browser.close()
finally:
    server.terminate();server.wait(timeout=20);log.close();engine.dispose()
    (OUT/'interface.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False,indent=2))
