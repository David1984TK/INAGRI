import { Navigate, Outlet } from 'react-router-dom'
import { sesionCompleta } from '../services/sesion'
import BarraNavegacion from './BarraNavegacion'

// Marco de las pantallas con sesión. Sin sesión (o con la contraseña temporal sin cambiar)
// manda al login.
export default function Layout() {
  if (!sesionCompleta()) {
    return <Navigate to="/login" replace />
  }

  return (
    <>
      <BarraNavegacion />
      <main className="contenido">
        <Outlet />
      </main>
    </>
  )
}
