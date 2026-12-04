import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import ProveedorAvisos from './components/ProveedorAvisos'
import DetalleParcela from './pages/DetalleParcela'
import IniciarSesion from './pages/IniciarSesion'
import Lecturas from './pages/Lecturas'
import MisParcelas from './pages/MisParcelas'
import Perfil from './pages/Perfil'

function App() {
  return (
    <ProveedorAvisos>
      <Routes>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="/login" element={<IniciarSesion />} />
        <Route element={<Layout />}>
          <Route path="/parcelas" element={<MisParcelas />} />
          <Route path="/parcelas/:id" element={<DetalleParcela />} />
          <Route path="/lecturas" element={<Lecturas />} />
          <Route path="/perfil" element={<Perfil />} />
        </Route>
        <Route path="*" element={<Navigate to="/parcelas" replace />} />
      </Routes>
    </ProveedorAvisos>
  )
}

export default App
