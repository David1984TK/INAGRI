import { useEffect, useRef } from 'react'
import { IconoAlerta } from './Iconos'

// Mensaje de error dentro de la tarjeta de acceso (por ejemplo, el que regresa la API).
// Al aparecer se desplaza a la vista: en pantallas bajas el botón queda lejos del aviso.
export default function AvisoError({ mensaje }) {
  const aviso = useRef(null)

  useEffect(() => {
    if (mensaje) aviso.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [mensaje])

  if (!mensaje) return null
  return (
    <div ref={aviso} className="aviso-error" role="alert">
      <IconoAlerta />
      <span>{mensaje}</span>
    </div>
  )
}
