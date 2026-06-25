import { Component } from "react";

/**
 * Error Boundary global: captura errores de render de cualquier sección y muestra un
 * fallback en vez de dejar la app en blanco (pantalla negra). Para un dashboard clínico
 * la robustez es prioritaria: un fallo de una vista no debe tumbar toda la sesión.
 *
 * React no provee aún equivalente con hooks, por lo que se implementa como clase
 * (componentDidCatch / getDerivedStateFromError).
 */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // Registrar para depuración (visible en consola; no se envía a terceros).
    console.error("Error de render capturado por ErrorBoundary:", error, info);
  }

  handleReload = () => {
    window.location.reload();
  };

  render() {
    if (this.state.error) {
      return (
        <div className="errboundary">
          <div className="errboundary-card">
            <div className="errboundary-title">Algo salió mal</div>
            <p className="errboundary-text">
              Ocurrió un error inesperado al mostrar esta pantalla. Puedes recargar la página
              para continuar; tus datos no se han perdido.
            </p>
            <button className="btn btn-primary" onClick={this.handleReload}>
              Recargar
            </button>
            <p className="errboundary-disclaimer">
              Prototipo académico · no es un dispositivo médico ni sustituye un diagnóstico profesional.
            </p>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
