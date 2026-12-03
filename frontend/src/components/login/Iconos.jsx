// Íconos de las vistas de acceso (iniciar sesión, crear cuenta, recuperar y cambiar contraseña).
// Mismo trazo que el diseño: 24×24, línea redondeada y color heredado del texto.

const Svg = ({ tamano = 22, grosor = 1.8, children }) => (
  <svg
    width={tamano}
    height={tamano}
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    strokeWidth={grosor}
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    {children}
  </svg>
)

export const IconoCorreo = () => (
  <Svg>
    <rect x="3" y="5" width="18" height="14" rx="3" />
    <path d="m4 8 8 6 8-6" />
  </Svg>
)

export const IconoCandado = () => (
  <Svg>
    <rect x="4" y="11" width="16" height="10" rx="3" />
    <path d="M8 11V8a4 4 0 0 1 8 0v3" />
  </Svg>
)

export const IconoPersona = () => (
  <Svg>
    <circle cx="12" cy="8" r="4" />
    <path d="M4 21a8 8 0 0 1 16 0" />
  </Svg>
)

export const IconoTelefono = () => (
  <Svg>
    <rect x="6" y="2.5" width="12" height="19" rx="3" />
    <path d="M10.5 18h3" />
  </Svg>
)

export const IconoUbicacion = () => (
  <Svg>
    <path d="M12 21s-7-6.2-7-11.5a7 7 0 0 1 14 0C19 14.8 12 21 12 21Z" />
    <circle cx="12" cy="9.5" r="2.5" />
  </Svg>
)

export const IconoOjo = ({ oculto }) => (
  <Svg>
    <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
    <circle cx="12" cy="12" r="3" />
    {oculto && <path d="m3 3 18 18" />}
  </Svg>
)

export const IconoFlecha = () => (
  <Svg tamano={20} grosor={2.2}>
    <path d="M5 12h14M13 6l6 6-6 6" />
  </Svg>
)

export const IconoVolver = () => (
  <Svg tamano={18} grosor={2.2}>
    <path d="M19 12H5M11 18l-6-6 6-6" />
  </Svg>
)

export const IconoPalomita = () => (
  <Svg tamano={14} grosor={2.6}>
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  </Svg>
)

export const IconoAlerta = () => (
  <Svg tamano={20} grosor={2}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7.5v5.5M12 16.5h.01" />
  </Svg>
)
