// Iconos de trazo, dibujados a mano para la navegación y las acciones.
const TRAZOS = {
  hoy: <><circle cx="12" cy="12" r="8.5" /><path d="M12 7v5l3.5 2" /></>,
  calendario: <><rect x="3.5" y="5" width="17" height="15" rx="2" /><path d="M3.5 10h17M8 3v4M16 3v4" /></>,
  tareas: <><path d="M9 6.5h11M9 12h11M9 17.5h11" /><path d="m3.5 6.5 1.5 1.5 2.5-3M3.5 12l1.5 1.5 2.5-3M4 17.5h2" /></>,
  temario: <><path d="M4 5.5c2.5-1 5-1 8 1 3-2 5.5-2 8-1v13c-2.5-1-5-1-8 1-3-2-5.5-2-8-1z" /><path d="M12 6.5v13" /></>,
  semana: <><path d="M4 19.5h16" /><path d="M7 16.5v-5M12 16.5v-9M17 16.5v-3" /></>,
  ajustes: <><circle cx="12" cy="12" r="3" /><path d="M12 3v2.5M12 18.5V21M3 12h2.5M18.5 12H21M5.6 5.6l1.8 1.8M16.6 16.6l1.8 1.8M5.6 18.4l1.8-1.8M16.6 7.4l1.8-1.8" /></>,
  mas: <path d="M12 5v14M5 12h14" />,
  izq: <path d="m14.5 6-6 6 6 6" />,
  der: <path d="m9.5 6 6 6-6 6" />,
  cerrar: <path d="M6 6l12 12M18 6 6 18" />,
  estrella: <path d="m12 4 2.4 5 5.4.6-4 3.7 1.1 5.3L12 16l-4.9 2.6 1.1-5.3-4-3.7 5.4-.6z" />,
}

export default function Icono({ nombre, tam = 22, relleno = false }) {
  return (
    <svg
      className="icono"
      width={tam}
      height={tam}
      viewBox="0 0 24 24"
      fill={relleno ? 'currentColor' : 'none'}
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {TRAZOS[nombre]}
    </svg>
  )
}
