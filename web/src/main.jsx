import React from 'react'
import ReactDOM from 'react-dom/client'
import '@fontsource-variable/recursive/casl.css'
import './estilos.css'
import App from './App'

ReactDOM.createRoot(document.getElementById('raiz')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)

if ('serviceWorker' in navigator && import.meta.env.PROD) {
  window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js'))
}
