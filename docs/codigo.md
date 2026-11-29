# El código de `snake-v6.py`

Todo está en un archivo, dividido en bloques con comentarios de sección. En orden:

| Bloque | Qué contiene |
|---|---|
| Sintetizador chiptune | `NOTAS_HZ`, las melodías, los efectos y `generar_wav_chiptune` |
| Motor de audio | `MotorAudio8Bit` |
| Dibujo seguro | `safe_addstr`, `dibujar_caja_rpg` |
| Arte | `TITULO_ASCII`, `SPRITE_SERPIENTE`, `LENGUA_FRAMES`, `dibujar_sprite_serpiente` |
| Menú | `VELOCIDADES`, `mostrar_menu` |
| Partida | `jugar_partida`, `pantalla_gameover` |
| Entrada | `main`, lanzado con `curses.wrapper` |

## Flujo del programa

```
main
 └─ mostrar_menu ──── False ──► salir
        │ True
        ▼
    jugar_partida ─── "menu" (Esc/Q) ──► mostrar_menu
        │ choque
        ▼
    pantalla_gameover ──► "reintentar" | "menu" | "salir"
```

`main` define los colores y la configuración, crea un único `MotorAudio8Bit` y alterna entre menú y partida. Al salir llama a `audio.limpiar()` dentro de un `finally`, que detiene la música y borra los WAV temporales.

La configuración es un diccionario que el menú modifica y la partida lee:

```python
{"vel_idx": 1, "paredes": True, "acelerar": True}
```

El estado del audio no está ahí: vive en `audio.activo`.

## Sintetizador

Una melodía es una lista de pares `(nota, segundos)`. `NOTAS_HZ` traduce cada nota a su frecuencia, y `"REST"` o un nombre desconocido producen silencio.

`generar_wav_chiptune` escribe un WAV mono, a 22050 Hz y 16 bits. El sonido "8-bit" viene de la forma de onda, no de la resolución:

- 70 % onda cuadrada con ciclo de trabajo del 25 %;
- 30 % onda triangular una octava por debajo;
- una envolvente de 8 ms de ataque y 15 ms de caída para evitar chasquidos.

Pistas generadas: `menu` y `juego` (en bucle); `navegar`, `seleccion`, `comer` y `gameover` (efectos).

`SFX_COMER` incluye `"E6" if "E6" in NOTAS_HZ else "C6"`. Como `E6` no está en la tabla, siempre suena `C6`.

## Motor de audio (`MotorAudio8Bit`)

No usa librerías de sonido: lanza un reproductor del sistema como subproceso.

| Método | Función |
|---|---|
| `__init__` | Crea la carpeta temporal `snake_8bit_*`, detecta el reproductor y genera las pistas |
| `reproducir_sfx(nombre)` | Lanza un efecto y no espera a que termine |
| `iniciar_musica(nombre)` | Arranca un hilo que relanza el WAV cada vez que acaba |
| `detener_musica()` | Activa el evento de parada y termina el proceso actual |
| `alternar_mute()` | Cambia `activo`; al reactivar, reinicia la última pista |
| `limpiar()` | Detiene la música y borra la carpeta temporal |

### El fallo de la música superpuesta

Todos los hilos de música comparten `self.detener_hilo` y `self.proc_musica`. Al cambiar de pista:

1. `detener_musica` activa el evento y termina el proceso.
2. `iniciar_musica` **borra el evento enseguida** y arranca el hilo nuevo.
3. El hilo anterior, que estaba en su `sleep(0.05)`, despierta cuando el evento ya está borrado y `self.proc_musica` apunta al proceso nuevo. No se entera de que debía parar y sigue en bucle con su propia pista.

Se reprodujo con un reproductor falso que solo anota qué le piden: en 5 de 5 intentos quedaron dos hilos vivos tras pasar de `menu` a `juego`.

Arreglo propuesto, todavía sin aplicar: dar a cada hilo su propio `threading.Event` y guardar su proceso en una variable local, para que un hilo nuevo no pueda "reactivar" al anterior.

## Dibujo

- `safe_addstr` recorta el texto a los límites de la ventana e ignora `curses.error`, así el resto del código no tiene que comprobar bordes.
- `dibujar_caja_rpg` dibuja un marco con `+`, `=` y `|`.
- `dibujar_sprite_serpiente` anima según el número de fotograma: parpadea en 2 de cada 24, sube y baja una fila cada 6 y cambia la lengua cada 3.

## Menú

`mostrar_menu` redibuja en bucle con `getch` y un `timeout` de 90 ms, que marca el ritmo de la animación (una pulsación adelanta el fotograma). Devuelve `True` para jugar y `False` para salir. Por debajo de 64×24 muestra un aviso en lugar del menú.

## Partida

La serpiente es una lista de coordenadas `(fila, columna)` con la cabeza en la posición 0. Empieza con 3 segmentos, en el centro, hacia la derecha.

Cada vuelta del bucle:

1. Dibuja barra de estado, tablero, comida y serpiente.
2. Lee una tecla con `timeout(velocidad)`.
3. Atiende pausa, mute y salida.
4. Cambia de dirección, salvo que sea la opuesta a la actual.
5. Calcula la nueva cabeza y resuelve bordes y choques.
6. Inserta la cabeza; si comió, suma 10 puntos y genera otra comida, y si no, quita la cola.

La velocidad la marca la espera de `getch`: si llega una tecla antes de que venza el plazo, el paso ocurre de inmediato. Por eso mantener una tecla pulsada acelera la serpiente.

`pantalla_gameover` bloquea hasta recibir una opción y devuelve `"reintentar"`, `"menu"` o `"salir"`.

## Cómo probarlo sin sonido

Si no encuentra ningún reproductor en el `PATH`, el juego queda en silencio:

```bash
env PATH=/nonexistent "$(command -v python3)" snake-v6.py
```
