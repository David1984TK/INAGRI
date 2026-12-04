const ANCHO = 1000
const ALTO = 100

// Tres marcas redondeadas a `paso` que cubren todos los valores (mínimo, medio y máximo),
// sin salirse de los límites de la variable (la humedad va de 0 a 100 %).
function escala(valores, paso, [limiteBajo, limiteAlto] = [-Infinity, Infinity]) {
  let bajo = Math.floor(Math.min(...valores) / paso) * paso
  let alto = Math.ceil(Math.max(...valores) / paso) * paso
  if (bajo === alto) {
    bajo -= paso
    alto += paso
  }
  if ((alto - bajo) % (paso * 2) !== 0) alto += paso
  if (alto > limiteAlto) {
    bajo = Math.max(limiteBajo, bajo - (alto - limiteAlto))
    alto = limiteAlto
  }
  if (bajo < limiteBajo) bajo = limiteBajo
  return [bajo, (bajo + alto) / 2, alto]
}

// Gráfica de humedad y temperatura en el mismo lienzo, cada una con su eje:
// humedad a la izquierda y temperatura a la derecha.
// lecturas: [{ fecha_hora, humedad, temperatura }]. desde/hasta en milisegundos.
export default function GraficaDoble({ lecturas, desde, hasta, etiquetasX }) {
  const ordenadas = [...lecturas]
    .map((l) => ({ t: new Date(l.fecha_hora).getTime(), humedad: l.humedad, temperatura: l.temperatura }))
    .sort((a, b) => a.t - b.t)

  const series = [
    { clave: 'humedad', unidad: '%', paso: 10, limites: [0, 100], clase: 'grafica-doble-humedad' },
    { clave: 'temperatura', unidad: '°C', paso: 5, clase: 'grafica-doble-temperatura' },
  ].map((serie) => {
    const marcas = escala(
      ordenadas.map((p) => p[serie.clave]),
      serie.paso,
      serie.limites,
    )
    const [minimo, , maximo] = marcas
    const y = (valor) => ALTO - ((valor - minimo) / (maximo - minimo)) * ALTO
    return { ...serie, marcas, y }
  })

  const x = (t) => ((t - desde) / (hasta - desde)) * ANCHO
  const ultimo = ordenadas.at(-1)
  const [humedad, temperatura] = series

  const ejeY = (serie, lado) => (
    <div className={`grafica-doble-eje-y grafica-doble-eje-${lado}`} aria-hidden="true">
      {[...serie.marcas].reverse().map((marca) => (
        <span key={marca}>
          {marca} {serie.unidad}
        </span>
      ))}
    </div>
  )

  return (
    <div className="grafica-doble">
      {ejeY(humedad, 'izquierdo')}
      <div className="grafica-doble-lienzo">
        <svg
          viewBox={`0 0 ${ANCHO} ${ALTO}`}
          preserveAspectRatio="none"
          role="img"
          aria-label="Gráfica de humedad y temperatura"
        >
          {humedad.marcas.map((marca) => (
            <line
              key={marca}
              x1="0"
              x2={ANCHO}
              y1={humedad.y(marca)}
              y2={humedad.y(marca)}
              className="grafica-doble-guia"
              vectorEffect="non-scaling-stroke"
            />
          ))}
          {series.map((serie) => (
            <path
              key={serie.clave}
              d={ordenadas
                .map((p, i) => `${i === 0 ? 'M' : 'L'}${x(p.t).toFixed(1)},${serie.y(p[serie.clave]).toFixed(1)}`)
                .join(' ')}
              className={`grafica-doble-linea ${serie.clase}`}
              vectorEffect="non-scaling-stroke"
            />
          ))}
        </svg>
        {series.map((serie) => (
          <span
            key={serie.clave}
            className={`grafica-doble-punto ${serie.clase}`}
            style={{
              left: `${(x(ultimo.t) / ANCHO) * 100}%`,
              top: `${(serie.y(ultimo[serie.clave]) / ALTO) * 100}%`,
            }}
          />
        ))}
      </div>
      {ejeY(temperatura, 'derecho')}
      <div className="grafica-doble-eje-x" aria-hidden="true">
        {etiquetasX.map((etiqueta, i) => (
          <span key={i}>{etiqueta}</span>
        ))}
      </div>
    </div>
  )
}
