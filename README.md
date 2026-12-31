# Chozas de Canales 3D

Videojuego en el navegador ambientado en Chozas de Canales (Toledo), con las calles y edificios reales del pueblo. A pie o en bici, con vista aérea, modo noche y notas de corrección desde dentro del juego (botón 📝; se copian y se pegan en el chat). El primer reto es recoger las 12 uvas.

## Archivos
- `index.html`: pantalla, menús y estilos.
- `juego.js`: el juego (three.js r128, sin compilación).
- `mapa.js`: calles, edificios y zonas del pueblo.
- `monumentos.js`: ayuntamiento e iglesia modelados a mano sobre su planta real.

## Probarlo
Abre `index.html` con un servidor local, por ejemplo `python3 -m http.server`, y entra en http://localhost:8000.

## Créditos
Calles © OpenStreetMap contributors y Overture Maps Foundation (ODbL). Casas y número de plantas © Dirección General del Catastro. Color de los tejados a partir de la ortofoto PNOA © Instituto Geográfico Nacional (CC BY 4.0). Las fachadas y los monumentos son inventados; los comercios llevan el nombre cambiado a propósito.
