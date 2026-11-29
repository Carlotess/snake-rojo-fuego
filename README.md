# Snake: Edición Rojo Fuego

Snake para la terminal, con un menú inspirado en Pokémon Rojo Fuego, un sprite animado en ASCII y música chiptune de 8 bits que el propio juego sintetiza al arrancar.

Es un solo archivo (`snake-v6.py`) y usa únicamente la biblioteca estándar de Python.

Captura real del menú en una terminal de 100×32:

```
+============================================================================+
|                       ____  _   _    _    _  _______                       |
|                      / ___|| \ | |  / \  | |/ / ____|                      |
|                      \___ \|  \| | / _ \ | ' /|  _|                        |
|                       ___) | |\  |/ ___ \| . \| |___                       |
|                      |____/|_| \_/_/   \_\_|\_\_____|                      |
|                  ★ EDICIÓN ROJO FUEGO • CHIPTUNE 8-BIT ★                   |
+============================================================================+

+==========================+ +===============================================+
|                          | |  ¿QUÉ DESEAS HACER?                           |
|        .---.             | |                                               |
|       / - - \            | | ► ▶ INICIAR AVENTURA                          |
|      |   ^   |           | |   VELOCIDAD:   < NORMAL >                     |
|    ~-~\ === /            | |   BORDES:      < SÓLIDOS >                    |
|        |   |   .---.     | |   ACELERACIÓN: < SÍ >                         |
|     .--'   '--'     \    | |   MÚSICA 8-BIT:< ON >                         |
|    /   .-------.     |   | |   SALIR DEL JUEGO                             |
|   |   /         \    |   | |                                               |
|    \  \   .---. /   /    | |                                               |
+==   '--' /     '---'  ===+ +===============================================+
+============================================================================+
| Controles: [↑/↓] Mover  [←/→] Cambiar  [ENTER] Elegir  [M] Mute            |
| Dirección de idea: CENJ @carlot.ss  |  Dirección Gráfica: Poldo @leop_palma09
+============================================================================+
```

## Requisitos

| Qué | Detalle |
|---|---|
| Python 3 con `curses` | Probado con Python 3.14 en Fedora. |
| Terminal | Recomendado 82×27 o más, con color y UTF-8. |
| Reproductor de audio (opcional) | El primero que encuentre entre `aplay`, `paplay`, `pw-play`, `ffplay` y `afplay`. Sin ninguno, el juego funciona en silencio. |

Sistemas:

- **Linux:** es donde se probó.
- **macOS:** debería funcionar con `afplay`; no se probó.
- **Windows:** no funciona tal cual, porque Python para Windows no trae `curses`. No se probó.

## Cómo jugar

```bash
git clone https://github.com/Carlotess/snake-rojo-fuego.git
cd snake-rojo-fuego
python3 snake-v6.py
```

Come las `●` para crecer. Cada una vale 10 puntos. La partida termina si la serpiente (`@` es la cabeza) choca consigo misma o con un borde sólido.

## Controles

| Pantalla | Tecla | Acción |
|---|---|---|
| Menú | `↑` `↓` / `W` `S` | Mover la selección |
| Menú | `←` `→` / `A` `D` | Cambiar la opción seleccionada |
| Menú | `Enter` / `Espacio` | Elegir |
| Menú | `M` | Activar o silenciar el audio |
| Menú | `Q` / `Esc` | Salir |
| Partida | Flechas / `WASD` | Dirigir la serpiente |
| Partida | `P` | Pausa |
| Partida | `M` | Activar o silenciar el audio |
| Partida | `Esc` / `Q` | Volver al menú |
| Fin de partida | `R` | Reintentar |
| Fin de partida | `M` / `Enter` / `Esc` | Volver al menú |
| Fin de partida | `Q` | Salir |

## Opciones

| Opción | Valores | Por defecto |
|---|---|---|
| Velocidad (ms por paso) | Lenta 145 · Normal 105 · Rápida 75 · Extrema 50 | Normal |
| Bordes | Sólidos (chocar mata) · Atravesables (se sale por el lado contrario) | Sólidos |
| Aceleración | Cada comida resta 3 ms por paso, con un mínimo de 35 ms | Sí |
| Música 8-bit | On / Off (silencia música y efectos) | On |

Las opciones y el puntaje no se guardan al salir.

## Problemas conocidos

Comprobados ejecutando el juego:

1. **La música se superpone.** Al pasar del menú a la partida, el hilo de la música anterior sigue vivo: la melodía del menú se sigue relanzando encima de la del juego. Ver [la explicación](docs/codigo.md#el-fallo-de-la-música-superpuesta).
2. **Mantener una tecla acelera la serpiente.** Cada pulsación hace avanzar un paso sin esperar al temporizador.
3. **Avisos `SyntaxWarning`.** El arte ASCII tiene barras invertidas sin escapar. Python 3.12 o posterior lo avisa (se ve al cerrar el juego); no afecta a la partida.
4. **Terminal de menos de 27 filas:** el menú no muestra el recuadro de controles y créditos, aunque el aviso de tamaño recomiende 76×26.
5. **Detalles visuales del menú:** la línea de créditos pisa el borde derecho de su recuadro (se corta en terminales angostas), y el sprite, al bajar en la animación, pisa el borde inferior del suyo.

Detectados leyendo el código, sin probar:

- Mover la cabeza a la casilla que la cola está por dejar cuenta como choque.
- El tablero se calcula al empezar la partida: si cambias el tamaño de la ventana, no se ajusta.
- Con una terminal muy pequeña, jugar desde el aviso de tamaño puede fallar.

## Documentación del código

[docs/codigo.md](docs/codigo.md) explica la estructura del archivo, el sintetizador de audio y el bucle del juego.

## Créditos

- **Dirección de idea:** CENJ (`@carlot.ss`)
- **Dirección gráfica:** Poldo (`@leop_palma09`)

## Licencia

[MIT](LICENSE): puedes usar, copiar, modificar y distribuir el juego, conservando el aviso de copyright.

Proyecto de aficionados. Pokémon y Pokémon Rojo Fuego son marcas de sus respectivos dueños; este juego no está afiliado a ellos, y la licencia no otorga derechos sobre esas marcas.
