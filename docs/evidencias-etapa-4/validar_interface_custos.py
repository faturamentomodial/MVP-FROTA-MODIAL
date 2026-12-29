"""Functional Chromium checks against a disposable, offline SQLite database."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent/'ui-custos-final'
OUT.mkdir(exist_ok=True)
TEST=Path(tempfile.mkdtemp(prefix='modial-etapa4-ui-custos-'))
os.environ.update(DATABASE_URL='sqlite+pysqlite:///'+(TEST/'ui.db').as_posix(),ENVIRONMENT='test',
    SECRET_KEY='isolated-browser-stage-three-test-only-key-123456',TRACKING_SYNC_ENABLED='false',
    POSITRON_LOGIN='',POSITRON_PASSWORD='',GEOAPIFY_API_KEY='',SANKHYA_CLIENT_ID='',
    SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',FRONTEND_DIST=str(ROOT/'frontend/dist'),
    ROUTES_ROUTER_PROVIDER='osrm',ROUTES_GEOCODER_PROVIDER='nominatim',CORS_ORIGINS='http://127.0.0.1:18084')
sys.path.insert(0,str(ROOT/'backend'))
from app.core.database import Base,engine,SessionLocal
from app.core.security import get_password_hash
from app.models import User,Driver,Vehicle,Trip,TripInvoice
from app.models.enums import UserRole
from app.models.route_plans import RoutePlan
Base.metadata.create_all(engine)
with SessionLocal() as db:
    admin=User(nome='Gestor de teste',email='admin@example.com',senha_hash=get_password_hash('Browser@123'),role=UserRole.ADMIN)
    user=User(nome='Motorista de teste',email='driver@example.com',senha_hash=get_password_hash('Browser@123'),role=UserRole.MOTORISTA)
    db.add_all([admin,user]);db.flush()
    driver=Driver(nome='Motorista de teste',user_id=user.id)
    vehicle=Vehicle(placa='TST3A01',marca='VW',modelo='Delivery',tipo='Baú',km_atual=1100,average_km_l=5)
    db.add_all([driver,vehicle]);db.flush()
    trip=Trip(driver_id=driver.id,vehicle_id=vehicle.id,km_inicial=1000,km_final=1100,km_percorrido=100,status='FINALIZADA')
    db.add(trip);db.flush()
    db.add(TripInvoice(trip_id=trip.id,numero_nota='100',volumes=1,status='ENTREGUE'))
    point=dict(address='Rua de teste, São Paulo SP',latitude=-23.55,longitude=-46.63)
    plan=RoutePlan(created_by=admin.id,data=dict(name='Rota de homologação de custos',vehicle_id=vehicle.id,driver_id=driver.id,trip_id=trip.id,
        origin=point,profile='truck',invoices=[],stops=[],result={'distance':100000,'duration':3600,
            'geometry':{'type':'LineString','coordinates':[[-46.63,-23.55],[-46.62,-23.54]]}}))
    missing=RoutePlan(created_by=admin.id,data=dict(name='Plano sem dados',invoices=[],stops=[],profile='truck'))
    db.add_all([plan,missing]);db.commit();pid=plan.id;tid=trip.id;missing_pid=missing.id
log=open(OUT/'browser-server.log','w',encoding='utf8')
server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','18084'],cwd=ROOT/'backend',env=os.environ.copy(),stdout=log,stderr=log,
    creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
BASE='http://127.0.0.1:18084'
result={'checks':[],'screenshots':[],'database':str(TEST/'ui.db')}
try:
    for _ in range(100):
        try: urlopen(BASE+'/health',timeout=1);break
        except Exception:
            if server.poll() is not None: raise RuntimeError('Test server stopped')
            time.sleep(.2)
    from playwright.sync_api import sync_playwright,expect
    expect.set_options(timeout=30000)
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={'width':1440,'height':1000})
        page.route('**/*',lambda route:route.continue_() if route.request.url.startswith(BASE+'/') else route.abort())
        errors=[];result['javascript_errors']=errors;page.on('pageerror',lambda error:errors.append(str(error)))
        page.goto(BASE+'/login')
        page.get_by_label('E-mail',exact=True).fill('admin@example.com');page.get_by_label('Senha',exact=True).fill('Browser@123')
        page.get_by_role('button',name='Entrar',exact=False).click();page.wait_for_url(BASE+'/admin')
        page.goto(BASE+f'/admin/custos?plan_id={pid}')
        expect(page.get_by_role('heading',name='Controle de Custos',exact=True)).to_be_visible()
        expect(page.get_by_label('Distância prevista (km)',exact=True)).to_have_value('100')
        expect(page.get_by_label('Consumo médio (km/l)',exact=True)).to_have_value('5.0')
        page.get_by_label('Preço por litro (R$)',exact=True).fill('6')
        page.get_by_label('Pedágios (R$)',exact=True).fill('10')
        page.get_by_label('Justificativa do orçamento / ajuste',exact=True).fill('Orçamento de homologação')
        page.get_by_role('button',name='Salvar orçamento',exact=True).click()
        expect(page.get_by_text('Orçamento registrado com auditoria.',exact=True)).to_be_visible()
        expect(page.locator('.cost-totals')).to_contain_text('130,00')
        result['checks'].append('Dados do planejamento/veículo reutilizados e orçamento calculado no backend')
        def capture(name):
            page.evaluate('window.scrollTo(0,0)')
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'Horizontal page overflow'
            page.evaluate("""() => {const node=document.querySelector('.admin-page');let mark=document.getElementById('test-watermark');if(!mark){mark=document.createElement('p');mark.id='test-watermark';mark.textContent='AMBIENTE ISOLADO — DADOS DE TESTE';mark.style='background:#292b30;color:white;padding:12px';node.prepend(mark)}}""")
            page.screenshot(path=str(OUT/name),full_page=True);result['screenshots'].append(name)
        capture('orcamento-desktop.png')
        page.get_by_role('button',name='Histórico do orçamento',exact=True).click()
        expect(page.locator('.cost-history')).to_contain_text('COST_BUDGET_SAVE')
        page.get_by_label('Preço por litro (R$)',exact=True).fill('7')
        page.get_by_label('Justificativa do orçamento / ajuste',exact=True).fill('Ajuste de homologação')
        page.get_by_role('button',name='Salvar orçamento',exact=True).click()
        expect(page.locator('.cost-totals')).to_contain_text('150,00')
        expect(page.locator('.cost-totals')).to_contain_text('130,00')
        result['checks'].append('Ajuste preserva orçamento original e histórico consultável')
        page.goto(BASE+f'/admin/custos?trip_id={tid}')
        page.get_by_role('button',name='Lançar despesa',exact=True).click()
        expect(page.get_by_role('dialog')).to_be_visible()
        dialog=page.get_by_role('dialog')
        dialog.get_by_label('Categoria',exact=True).select_option('COMBUSTIVEL')
        dialog.get_by_label('Valor (R$)',exact=True).fill('100.25')
        dialog.get_by_label('Observações / critério de apuração',exact=True).fill('Consumo apurado por medição do tanque')
        dialog.get_by_label('Referência ou endereço do comprovante',exact=True).fill('recibo-teste-001.pdf')
        dialog.get_by_role('button',name='Salvar despesa',exact=True).click()
        expect(dialog).not_to_be_visible()
        expect(page.locator('.cost-metrics')).to_contain_text('100,25')
        expect(page.locator('.cost-metrics')).to_contain_text('1,00')
        page.locator('summary').filter(has_text='Despesas (1)').click()
        expect(page.locator('.cost-entry')).to_contain_text('recibo-teste-001.pdf')
        result['checks'].append('Lançamento, responsável, data, comprovante e indicadores realizados')
        page.get_by_role('button',name='Editar',exact=True).click()
        dialog.get_by_label('Valor (R$)',exact=True).fill('110.25')
        dialog.get_by_role('button',name='Salvar despesa',exact=True).click()
        expect(dialog).not_to_be_visible()
        expect(page.locator('.cost-metrics')).to_contain_text('110,25')
        capture('custos-desktop.png')
        page.set_viewport_size({'width':390,'height':844});capture('custos-mobile.png')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        result['checks'].append('Edição persiste; desktop e mobile sem overflow horizontal')
        page.set_viewport_size({'width':1440,'height':1000})
        page.get_by_label('Categoria',exact=True).select_option('ALIMENTACAO')
        expect(page.get_by_text('Nenhuma viagem neste filtro. Orçamentos podem ser registrados pelo planejamento.',exact=True)).to_be_visible()
        page.get_by_role('button',name='Limpar filtros',exact=True).click()
        expect(page.get_by_role('button',name='Lançar despesa',exact=True)).to_be_visible()
        page.get_by_role('button',name='Auditoria',exact=True).click()
        expect(page.get_by_role('dialog')).to_contain_text('EXPENSE_UPDATE')
        page.get_by_role('button',name='Fechar',exact=True).click()
        page.locator('summary').filter(has_text='Despesas (1)').click()
        page.once('dialog',lambda dialog:dialog.accept())
        page.get_by_role('button',name='Excluir',exact=True).click()
        expect(page.locator('summary').filter(has_text='Despesas (0)')).to_be_visible()
        result['checks'].append('Filtro de categoria, auditoria e exclusão preservando histórico')
        page.goto(BASE+f'/admin/viagens/{tid}')
        page.get_by_role('button',name='Controle de Custos',exact=True).click()
        expect(page).to_have_url(BASE+f'/admin/custos?trip_id={tid}')
        page.goto(BASE+'/admin/rotas')
        page.locator('.route-history-open').filter(has_text='Rota de homologação de custos').click()
        page.screenshot(path=str(OUT/'planejamento-integracao.png'),full_page=True)
        expect(page.get_by_role('heading',name='Despesas previstas',exact=True)).to_be_visible()
        page.goto(BASE+'/admin/central-operacoes')
        expect(page.locator('main').get_by_role('link',name='Controle de Custos',exact=True)).to_be_visible()
        result['checks'].append('Acesso integrado nos detalhes da viagem, no roteirizador e na Central')
        page.goto(BASE+f'/admin/custos?plan_id={missing_pid}')
        expect(page.get_by_label('Distância prevista (km)',exact=True)).to_have_value('')
        expect(page.get_by_label('Consumo médio (km/l)',exact=True)).to_have_value('')
        page.get_by_label('Preço por litro (R$)',exact=True).fill('6')
        page.get_by_label('Justificativa do orçamento / ajuste',exact=True).fill('Orçamento com dados pendentes')
        page.get_by_role('button',name='Salvar orçamento',exact=True).click()
        expect(page.locator('.cost-totals')).to_contain_text('Previsão vigente: Indisponível')
        result['checks'].append('Ausência de distância e consumo permanece desconhecida no formulário e no orçamento')
        page.get_by_label('Distância prevista (km)',exact=True).fill('0')
        page.get_by_label('Consumo médio (km/l)',exact=True).fill('1')
        page.get_by_label('Preço por litro (R$)',exact=True).fill('0')
        page.get_by_label('Horas extras',exact=True).fill('999999999')
        page.get_by_label('Valor por hora (R$)',exact=True).fill('999999999')
        page.get_by_label('Outras despesas (R$)',exact=True).fill('0.01')
        page.get_by_label('Justificativa do orçamento / ajuste',exact=True).fill('Teste dos centavos sem perda de precisão')
        page.get_by_role('button',name='Salvar orçamento',exact=True).click()
        expect(page.locator('.cost-totals')).to_contain_text('999.999.998.000.000.001,01')
        capture('custos-precisao-desktop.png')
        result['checks'].append('Orçamento real de API acima da faixa segura Number preserva centavos na tela')
        assert not errors,errors
        result['javascript_errors']=errors
        result['completed']=True
        browser.close()
finally:
    server.terminate();server.wait(timeout=20);log.close();engine.dispose()
    (OUT/'interface.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False,indent=2))
