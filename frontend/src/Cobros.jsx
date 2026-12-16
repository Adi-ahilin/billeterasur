import { useState } from "react";
import { consultarCobro, crearCobro, pagarCobro } from "./api";

function primerError(errores) {
  if (!errores) return "No se pudo completar la operación.";
  return [].concat(Object.values(errores)[0]).join(" ");
}

export function GenerarCobro() {
  const [monto, setMonto] = useState("");
  const [cobro, setCobro] = useState(null);
  const [error, setError] = useState(null);
  const [enviando, setEnviando] = useState(false);

  async function generar(evento) {
    evento.preventDefault();
    setEnviando(true);
    setError(null);
    const resultado = await crearCobro(monto);
    if (resultado.ok) setCobro(resultado.datos);
    else setError(primerError(resultado.errores));
    setEnviando(false);
  }

  return (
    <div>
      <h2 className="subtitulo">Cobrar con código QR</h2>

      <form onSubmit={generar} noValidate>
        <div className="campo">
          <label htmlFor="monto-cobro">Monto a cobrar</label>
          <input
            id="monto-cobro"
            type="text"
            inputMode="numeric"
            placeholder="3000"
            value={monto}
            onChange={(e) => setMonto(e.target.value)}
          />
        </div>
        <button className="boton" type="submit" disabled={enviando}>
          {enviando ? "Generando…" : "Generar código"}
        </button>
      </form>

      {error && <div className="alerta" role="alert">{error}</div>}

      {cobro && (
        <div className="qr">
          {/* Imagen, no SVG inyectado: pintar marcado que viene del servidor
              exigiria dangerouslySetInnerHTML, prohibido por el control ASC. */}
          <img src={cobro.qr} alt="Código QR del cobro" width="220" height="220" />
          <p className="codigo mono">{cobro.token}</p>
                   <p className="vacio">
            Vence a las {new Date(cobro.expira_en).toLocaleTimeString("es-CL")} · sirve
            una sola vez.
          </p>
        </div>
      )}
    </div>
  );
}

export function PagarCobro({ alPagar }) {
  const [token, setToken] = useState("");
  const [detalle, setDetalle] = useState(null);
  const [comprobante, setComprobante] = useState(null);
  const [error, setError] = useState(null);
  const [ocupado, setOcupado] = useState(false);

  async function consultar(evento) {
    evento.preventDefault();
    setOcupado(true);
    setError(null);
    setComprobante(null);
    const resultado = await consultarCobro(token.trim());
    if (resultado.ok) setDetalle(resultado.datos);
    else {
      setDetalle(null);
      setError(primerError(resultado.errores));
    }
    setOcupado(false);
  }

  async function confirmar() {
    setOcupado(true);
    setError(null);
    const resultado = await pagarCobro(token.trim());
    if (resultado.ok) {
      setComprobante(resultado.datos);
      setDetalle(null);
      setToken("");
      alPagar();
    } else setError(primerError(resultado.errores));
    setOcupado(false);
  }

  return (
    <div>
      <h2 className="subtitulo">Pagar un cobro</h2>

      <form onSubmit={consultar} noValidate>
        <div className="campo">
          <label htmlFor="token-cobro">Código del cobro</label>
          <input
            id="token-cobro"
            type="text"
            placeholder="Pega aquí el código del QR"
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
        </div>
        <button className="boton secundario" type="submit" disabled={ocupado}>
          {ocupado ? "Consultando…" : "Ver qué me cobran"}
        </button>
      </form>

      {error && <div className="alerta" role="alert">{error}</div>}

      {detalle && (
        <div className="saldo">
          <span className="saldo-titulo">{detalle.comercio} te cobra</span>
          <strong className="saldo-monto">
            ${Number(detalle.monto).toLocaleString("es-CL")}
          </strong>
          <button className="boton" onClick={confirmar} disabled={ocupado}>
            {ocupado ? "Pagando…" : "Confirmar pago"}
          </button>
        </div>
      )}

      {comprobante && (
        <div className="saldo">
          <span className="saldo-titulo">Pagado a {comprobante.comercio}</span>
          <strong className="saldo-monto">
            ${Number(comprobante.monto).toLocaleString("es-CL")}
          </strong>
          <p className="codigo mono">Operación {comprobante.operacion}</p>
        </div>
      )}
    </div>
  );
}