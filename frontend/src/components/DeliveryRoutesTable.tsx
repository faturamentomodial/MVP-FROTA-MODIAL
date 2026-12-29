import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Dashboard } from '../types'
import { formatDate } from '../utils/format'
import { Button, Empty } from './UI'
import './delivery-routes-table.css'

export function DeliveryRoutesTable({ routes }: { routes: Dashboard['delivery_routes'] }) {
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(5)
  const pages = Math.max(1, Math.ceil(routes.length / pageSize))
  const currentPage = Math.min(page, pages)
  const start = (currentPage - 1) * pageSize
  const visibleRoutes = routes.slice(start, start + pageSize)

  return <section className="panel table-panel delivery-routes" aria-labelledby="delivery-routes-title">
    <header className="panel-title delivery-routes-heading">
      <div>
        <h2 id="delivery-routes-title">Entregas por rota</h2>
        <p>Consulte as 100 rotas mais recentes do período em páginas.</p>
      </div>
      <label>Rotas por página
        <select value={pageSize} onChange={event => { setPageSize(Number(event.target.value)); setPage(1) }}>
          {[5, 10, 20].map(size => <option key={size} value={size}>{size}</option>)}
        </select>
      </label>
    </header>
    {routes.length ? <>
      <div className="table-wrap">
        <table>
          <thead><tr><th>Rota</th><th>Motorista</th><th>Total</th><th>Entregues</th><th>Não entregues / ocorrências</th><th>Pendentes</th><th>Última entrega</th></tr></thead>
          <tbody>{visibleRoutes.map(route => <tr key={route.id}>
            <td><Link to={`/admin/viagens/${route.id}`}>#{route.id}</Link></td>
            <td>{route.driver_name}</td><td>{route.total}</td><td>{route.delivered}</td>
            <td>{route.failed}</td><td>{route.pending}</td><td>{formatDate(route.last_delivered_at)}</td>
          </tr>)}</tbody>
        </table>
      </div>
      <footer className="delivery-routes-footer">
        <span role="status">Mostrando {start + 1}–{Math.min(start + pageSize, routes.length)} de {routes.length} rotas</span>
        <nav aria-label="Paginação das entregas por rota">
          <Button variant="secondary" disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}><ChevronLeft size={16} aria-hidden/> Anterior</Button>
          <span>Página {currentPage} de {pages}</span>
          <Button variant="secondary" disabled={currentPage === pages} onClick={() => setPage(currentPage + 1)}>Próxima <ChevronRight size={16} aria-hidden/></Button>
        </nav>
      </footer>
    </> : <Empty title="Nenhuma rota" description="Não há entregas por rota para os filtros selecionados."/>}
  </section>
}
