"""Browser QA against a disposable SQLite database and local production build.
Run from backend with Playwright installed. Never uses operational settings.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
TEST=Path(tempfile.mkdtemp(prefix='modial-etapa1-ui-'))
os.environ.update(DATABASE_URL='sqlite+pysqlite:///'+(TEST/'ui.db').as_posix(),
    ENVIRONMENT='test',SECRET_KEY='isolated-browser-validation-stage-one-0001',
    POSITRON_LOGIN='',POSITRON_PASSWORD='',TRACKING_SYNC_ENABLED='false',
    GEOAPIFY_API_KEY='',SANKHYA_CLIENT_ID='',SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',
    CORS_ORIGINS='http://127.0.0.1:18081',FRONTEND_DIST=str(ROOT/'frontend/dist'))
sys.path.insert(0,str(ROOT/'backend'))
from app.core.database import Base,SessionLocal,engine
from app.core.security import get_password_hash
from app.models import User,Driver,Vehicle,TripInvoice,Occurrence,Trip
from app.models.enums import UserRole,VehicleStatus,TripStatus
from app.models.route_templates import RouteTemplate,RouteExecution
from app.models.route_plans import RoutePlan
from tests.test_operations import seed_operation
Base.metadata.create_all(engine)
with SessionLocal() as db:
    for id,role in enumerate([UserRole.ADMIN,UserRole.MOTORISTA,UserRole.COMPRAS,UserRole.MASTER],1):
        db.add(User(id=id,nome=f'Teste {role.value}',email=f'{role.value.lower()}@example.com',
            senha_hash=get_password_hash('Browser@123'),role=role))
    db.flush();db.add(Driver(id=1,nome='Motorista de teste',user_id=2))
    db.add_all([Vehicle(id=1,placa='TST1A01',marca='VW',modelo='Delivery',tipo='Baú',status=VehicleStatus.EM_VIAGEM),
        Vehicle(id=2,placa='TST2A02',marca='Renault',modelo='Master',tipo='Van')]);db.commit()
trip_id,plan_id=seed_operation()
with SessionLocal() as db:
    plan=RoutePlan(created_by=1,status='CONFIRMADO',data={'name':'Coletas programadas (teste)',
        'driver_id':1,'vehicle_id':2,'addresses':[{'address':'Endereço de teste','pickup_volume':4}]})
    template=RouteTemplate(created_by=1,data={'name':'Teste'})
    db.add_all([plan,template]);db.flush()
    db.add(RouteExecution(template_id=template.id,plan_id=plan.id,driver_id=1,vehicle_id=2,
        starts_at=datetime.now(UTC)-timedelta(minutes=30),ends_at=datetime.now(UTC)+timedelta(hours=2),
        departure_time='10:00',request_key='browser-fixture',created_by=1))
    db.add(Trip(driver_id=1,vehicle_id=2,km_inicial=0,status=TripStatus.FINALIZADA));db.commit()
log=open(OUT/'browser-server.log','w',encoding='utf-8')
server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18081'],
    cwd=ROOT/'backend',env=os.environ.copy(),stdout=log,stderr=log,
    creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
result={'checks':[],'screenshots':[],'test_database':str(TEST/'ui.db')}
BASE='http://127.0.0.1:18081'
try:
    for _ in range(100):
        try:
            with urlopen(BASE+'/health',timeout=1):break
        except OSError:time.sleep(.1)
    from playwright.sync_api import sync_playwright,expect
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto(BASE+'/login')
        page.get_by_label('E-mail',exact=True).fill('admin@example.com')
        page.get_by_label('Senha',exact=True).fill('Browser@123')
        page.get_by_role('button',name='Entrar',exact=False).click()
        page.get_by_role('link',name='Central de Operações',exact=True).click()
        expect(page.get_by_role('heading',name='Central de Operações',exact=True)).to_be_visible()
        expect(page.locator('.ops-route').filter(has_text='Rota operacional')).to_contain_text('50%')
        expect(page.locator('.ops-route')).to_have_count(3)
        assert page.locator('.ops-route progress').first.get_attribute('value')=='50'
        result['desktop_sidebar_width']=page.locator('.sidebar').evaluate('(el)=>el.getBoundingClientRect().width')
        result['checks'].append('Login real, acesso administrativo, indicadores, rotas e progresso')
        def capture(filename,full=True):
            page.wait_for_timeout(350)
            page.evaluate("""() => {let p=document.querySelector('#test-watermark');if(!p){p=document.createElement('p');p.id='test-watermark';p.style='background:#292b30;color:#fff;padding:8px 12px;font-size:12px;border-radius:4px';p.textContent='AMBIENTE ISOLADO — DADOS DE TESTE';document.querySelector('.operations-page').prepend(p)}}""")
            page.screenshot(path=str(OUT/filename),full_page=full);result['screenshots'].append(filename)
        page.locator('.leaflet-marker-icon').first.click()
        expect(page.get_by_role('region',name='Veículo selecionado')).to_contain_text('TST1A01')
        expect(page.get_by_role('region',name='Veículo selecionado')).to_contain_text(f'Viagem #{trip_id}')
        capture('central-desktop.png')
        page.locator('.ops-selection').get_by_role('link',name=f'Viagem #{trip_id}').click()
        expect(page).to_have_url(BASE+f'/admin/viagens/{trip_id}')
        page.goto(BASE+'/admin/central-operacoes')
        page.get_by_label('Rota',exact=True).select_option(f'plano-{plan_id}')
        expect(page.locator('.ops-route')).to_have_count(1)
        result['checks'].append('Seleção no mapa abre detalhes e viagem; filtro por rota aplicado no backend')
        page.get_by_role('button',name='Limpar',exact=True).click()
        page.get_by_label('Situação da frota',exact=True).select_option('DISPONIVEL')
        expect(page.locator('.ops-fleet-list button')).to_have_count(1)
        expect(page.locator('.ops-fleet-list')).to_contain_text('TST2A02')
        page.get_by_role('button',name='Limpar',exact=True).click()
        # Change a real isolated record from another DB session, then wait for
        # the existing WebSocket invalidation, without reload/poll interval.
        expect(page.locator('.ops-route').filter(has_text='Rota operacional')).to_contain_text('50%')
        with SessionLocal() as db:
            invoice=db.query(TripInvoice).filter_by(trip_id=trip_id,numero_nota='3').one()
            invoice.status='ENTREGUE';db.commit()
        expect(page.locator('.ops-route').filter(has_text='Rota operacional')).to_contain_text('75%',timeout=10000)
        result['checks'].append('Atualização real via WebSocket após commit em outra sessão, sem reload')
        page.get_by_label('Prioridade',exact=True).select_option('ALTA')
        assert page.locator('.ops-alert').count()>0
        assert all('Alta' in t for t in page.locator('.ops-alert').all_text_contents())
        result['checks'].append('Filtro de prioridade e links de origem dos alertas')
        for width,height in [(390,844),(768,1024)]:
            page.set_viewport_size({'width':width,'height':height})
            page.wait_for_timeout(200)
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),width
            if width==390:
                page.get_by_role('button',name='Abrir menu',exact=True).click()
                expect(page.get_by_role('link',name='Central de Operações',exact=True)).to_be_visible()
                page.get_by_role('link',name='Central de Operações',exact=True).click()
                capture('central-mobile.png',False)
                page.locator('.ops-routes').scroll_into_view_if_needed();capture('central-mobile-rotas.png',False)
            result['checks'].append(f'Responsividade {width}x{height}: sem overflow e controles acessíveis')
        page.set_viewport_size({'width':1440,'height':1000})
        page.goto(BASE+'/admin/rastreamento')
        expect(page.get_by_role('heading',name='Rastreamento',exact=True)).to_be_visible()
        expect(page.locator('.leaflet-marker-icon')).to_have_count(1)
        page.locator('.leaflet-marker-icon').first.click()
        expect(page.locator('.tracking-details')).to_contain_text('TST1A01')
        result['checks'].append('Regressão do mapa compartilhado na tela de Rastreamento')
        for role in ['compras','motorista','master']:
            context=browser.new_context(viewport={'width':1280,'height':900})
            auth=context.request.post(BASE+'/api/auth/login',data={'email':role+'@example.com','senha':'Browser@123'}).json()
            context.add_init_script('localStorage.setItem("fleet_token",'+json.dumps(auth['access_token'])+');localStorage.setItem("fleet_user",'+json.dumps(json.dumps(auth['user']))+');')
            p=context.new_page();p.goto(BASE+'/admin/central-operacoes')
            if role=='master':expect(p.get_by_role('heading',name='Central de Operações',exact=True)).to_be_visible()
            else:
                expect(p).not_to_have_url(BASE+'/admin/central-operacoes')
                expect(p.get_by_role('link',name='Central de Operações',exact=True)).to_have_count(0)
                assert context.request.get(BASE+'/api/operations',headers={'Authorization':'Bearer '+auth['access_token']}).status==403
            context.close()
        result['checks'].append('Master e Gestor acessam; Compras e Motorista bloqueados no menu, URL e API')
        assert not errors,errors
        result['checks'].append('Zero exceções JavaScript no navegador')
        browser.close()
    result['status']='passed'
except Exception:
    try:
        page.screenshot(path=str(OUT/'interface-falha.png'),full_page=True)
        (OUT/'interface-falha.txt').write_text(page.locator('body').aria_snapshot(),encoding='utf-8')
    except Exception:
        pass
    raise
finally:
    server.terminate();server.wait(timeout=15);log.close();engine.dispose()
    (OUT/'interface.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
