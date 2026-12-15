import { useEffect, useState } from "react";
import { cerrarSesion, iniciarSesion, obtenerPerfil, obtenerSaldo } from "./api";
import { GenerarCobro, PagarCobro } from "./Cobros";
import Registro from "./Registro";
import "./App.css";


export default function App() {
  const [perfil, setPerfil] = useState(null);
  const [vista, setVista] = useState("login");
  const [revisando, setRevisando] = useState(true);

  useEffect(() => {
    // Al cargar se pregunta si ya hay sesion abierta. La respuesta ademas
    // entrega la cookie CSRF que se necesita despues para cerrar sesion.
    obtenerPerfil().then((r) => {
      if (r.ok) setPerfil(r.datos);
      setRevisando(false);
    });
  }, []);

  if (revisando) {
    return (
      <main className="pantalla">
        <section className="tarjeta">
          <div className="marca">BilleteraSur</div>
          <p className="bajada">Comprobando sesión…</p>
        </section>
      </main>
    );
  }

  if (perfil) return <Perfil perfil={perfil} alSalir={() => setPerfil(null)} />;
  if (vista === "registro") return <Registro alVolver={() => setVista("login")} />;
  return <Login alEntrar={setPerfil} alRegistrarse={() => setVista("registro")} />;
}

function Login({ alEntrar, alRegistrarse }) {
  const [valores, setValores] = useState({ email: "", password: "" });
  const [errores, setErrores] = useState({});
  const [enviando, setEnviando] = useState(false);

  function cambiar(id, valor) {
    setValores((previos) => ({ ...previos, [id]: valor }));
    if (errores[id]) setErrores((previos) => ({ ...previos, [id]: undefined }));
  }

  async function enviar(evento) {
    evento.preventDefault();
    setEnviando(true);
    setErrores({});
    const resultado = await iniciarSesion(valores);
    if (resultado.ok) alEntrar(resultado.datos);
    else setErrores(resultado.errores);
    setEnviando(false);
  }

  return (
    <main className="pantalla">
      <section className="tarjeta">
        <div className="marca">BilleteraSur</div>
        <h1>Iniciar sesión</h1>
        <p className="bajada">Accede a tu cuenta para ver tu perfil.</p>

        {errores.general && (
          <div className="alerta" role="alert">{errores.general.join(" ")}</div>
        )}

        <form onSubmit={enviar} noValidate>
          <div className="campo">
            <label htmlFor="email">Correo electrónico</label>
            <input
              id="email" name="email" type="email" placeholder="ana@ejemplo.cl"
              value={valores.email} autoComplete="username"
              onChange={(e) => cambiar("email", e.target.value)}
            />
            {errores.email && <p className="error">{[].concat(errores.email).join(" ")}</p>}
          </div>

          <div className="campo">
            <label htmlFor="password">Contraseña</label>
            <input
              id="password" name="password" type="password"
              value={valores.password} autoComplete="current-password"
              onChange={(e) => cambiar("password", e.target.value)}
            />
            {errores.password && <p className="error">{[].concat(errores.password).join(" ")}</p>}
          </div>

          <button className="boton" type="submit" disabled={enviando}>
            {enviando ? "Entrando…" : "Entrar"}
          </button>
        </form>

        <p className="ayuda">
             ¿Olvidaste tu contraseña? Escríbenos a <strong>soporte@billeterasur.cl</strong>.
          No enviamos enlaces de recuperación por correo: la contraseña se restablece
          con verificación de identidad en el canal de soporte.
        </p>

        <button className="boton secundario" onClick={alRegistrarse}>
          Crear una cuenta
        </button>
      </section>
    </main>
  );
}

const ETIQUETAS = {
  CARGA: "Carga de saldo",
  ENVIO: "Envío",
  RECEPCION: "Recepción",
};

function formatearMonto(valor) {
  const numero = Number(valor);
  const texto = new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0,
  }).format(Math.abs(numero));
  return numero < 0 ? `− ${texto}` : texto;
}

function Perfil({ perfil, alSalir }) {
  const [saliendo, setSaliendo] = useState(false);
  const [billetera, setBilletera] = useState(null);
  const [errorSaldo, setErrorSaldo] = useState(null);
  const [seccion, setSeccion] = useState("resumen");

  function refrescar() {
    obtenerSaldo().then((r) => {
      if (r.ok) {
        setBilletera(r.datos);
        setErrorSaldo(null);
      } else {
        setErrorSaldo(r.errores?.general?.join(" ") ?? "No se pudo obtener el saldo.");
      }
    });
  }

  useEffect(() => {
    obtenerSaldo().then((r) => {
      if (r.ok) setBilletera(r.datos);
      else setErrorSaldo(r.errores?.general?.join(" ") ?? "No se pudo obtener el saldo.");
    });
  }, []);

  async function salir() {
    setSaliendo(true);
    await cerrarSesion();
    alSalir();
  }

  return (
    <main className="pantalla">
      <section className="tarjeta exito">
        <div className="marca">BilleteraSur</div>
        <h1>Mi cuenta</h1>

        <div className="saldo">
          <span className="saldo-titulo">Saldo disponible</span>
          <strong className="saldo-monto">
            {billetera ? formatearMonto(billetera.saldo) : "—"}
          </strong>
        </div>

        {errorSaldo && <div className="alerta" role="alert">{errorSaldo}</div>}

        {billetera && (
          <>
            <h2 className="subtitulo">Últimos movimientos</h2>
            {billetera.movimientos.length === 0 ? (
              <p className="vacio">Todavía no hay movimientos en esta cuenta.</p>
            ) : (
              <ul className="movimientos">
                {billetera.movimientos.map((m) => (
                  <li key={m.fecha} className="movimiento">
                    <span>
                      {ETIQUETAS[m.tipo] ?? m.tipo}
                      {m.contraparte && <span className="mono"> · {m.contraparte}</span>}
                    </span>
                    <span className={Number(m.monto) < 0 ? "monto sale" : "monto entra"}>
                      {formatearMonto(m.monto)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}

        <div className="pestanas">
          <button
            className={seccion === "resumen" ? "pestana activa" : "pestana"}
            onClick={() => setSeccion("resumen")}
          >
            Resumen
          </button>
          <button
            className={seccion === "cobrar" ? "pestana activa" : "pestana"}
            onClick={() => setSeccion("cobrar")}
          >
            Cobrar
          </button>
          <button
            className={seccion === "pagar" ? "pestana activa" : "pestana"}
            onClick={() => setSeccion("pagar")}
          >
            Pagar
          </button>
        </div>

        {seccion === "cobrar" && <GenerarCobro />}
        {seccion === "pagar" && <PagarCobro alPagar={refrescar} />}


        <dl className="resumen">
          <dt>Nombre</dt>
          <dd>{perfil.full_name}</dd>
          <dt>Correo</dt>
          <dd>{perfil.email}</dd>
          <dt>RUT</dt>
          <dd className="mono">{perfil.rut}</dd>
          <dt>Teléfono</dt>
          <dd className="mono">{perfil.phone}</dd>
          <dt>Identificador</dt>
          <dd className="mono">{perfil.id}</dd>
        </dl>

        <p className="pie">
          El RUT y el teléfono llegan enmascarados desde el servidor, y el RUT de la
          contraparte de cada movimiento también. El dato completo no sale de la API ni
          siquiera para su propio titular, porque ninguna función de la aplicación lo
          necesita en el navegador.
        </p>

        <button className="boton" onClick={salir} disabled={saliendo}>
          {saliendo ? "Cerrando sesión…" : "Cerrar sesión"}
        </button>
      </section>
    </main>
  );
}