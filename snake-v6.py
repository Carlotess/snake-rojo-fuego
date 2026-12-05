#!/usr/bin/env python3
"""
SNAKE: EDICIÓN ROJO FUEGO (Terminal Edition + Chiptune 8-Bit)
Juego de Snake en terminal con menú estilo Pokémon Rojo Fuego,
sprite animado en bloques ASCII y sintetizador chiptune de 8 bits.

Créditos:
Dirección de idea: CENJ @carlot.ss
Dirección Gráfica: Poldo @leop_palma09

Licencia MIT (ver LICENSE).
"""

import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave

try:
    import curses
except ImportError as exc:
    raise SystemExit(
        "Falta el módulo 'curses'. En Windows instálalo con: pip install windows-curses"
    ) from exc


# ==============================================================================
# SINTETIZADOR CHIPTUNE DE 8 BITS (SIN DEPENDENCIAS EXTERNAS)
# ==============================================================================

NOTAS_HZ = {
    "REST": 0.0,
    "C3": 130.81, "D3": 146.83, "E3": 164.81, "F3": 174.61, "G3": 196.00, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "F#4": 369.99, "G4": 392.00, "A4": 440.00, "Bb4": 466.16, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "F5": 698.46, "G5": 783.99, "A5": 880.00, "B5": 987.77,
    "C6": 1046.50,
}

# Melodía del menú (estilo aventura retro RPG)
MELODIA_MENU = [
    ("C4", 0.16), ("E4", 0.16), ("G4", 0.16), ("C5", 0.32),
    ("B4", 0.16), ("G4", 0.16), ("E4", 0.32),
    ("A4", 0.16), ("F4", 0.16), ("D4", 0.16), ("B4", 0.32),
    ("G4", 0.16), ("E4", 0.16), ("C4", 0.32),
    ("D4", 0.16), ("F4", 0.16), ("A4", 0.16), ("D5", 0.32),
    ("C5", 0.16), ("A4", 0.16), ("F4", 0.32),
    ("G4", 0.24), ("B4", 0.24), ("D5", 0.24), ("C5", 0.48),
    ("REST", 0.16),
]

# Melodía rápida durante la partida
MELODIA_JUEGO = [
    # La menor - Fa - Do - Sol
    ("A4", 0.12), ("E5", 0.12), ("A4", 0.12), ("C5", 0.12), ("D5", 0.12), ("E5", 0.24), ("REST", 0.12),
    ("F4", 0.12), ("C5", 0.12), ("F4", 0.12), ("A4", 0.12), ("C5", 0.12), ("D5", 0.24), ("REST", 0.12),
    ("G4", 0.12), ("E5", 0.12), ("G5", 0.12), ("E5", 0.12), ("C5", 0.12), ("D5", 0.12), ("E5", 0.24),
    ("D5", 0.12), ("B4", 0.12), ("G4", 0.12), ("B4", 0.12), ("D5", 0.12), ("F5", 0.12), ("E5", 0.12), ("D5", 0.12),
    # La menor - Fa - Re menor - Sol
    ("C5", 0.12), ("E5", 0.12), ("A5", 0.24), ("G5", 0.12), ("E5", 0.12), ("C5", 0.24),
    ("A4", 0.12), ("C5", 0.12), ("F5", 0.24), ("E5", 0.12), ("C5", 0.12), ("A4", 0.24),
    ("D4", 0.12), ("F4", 0.12), ("A4", 0.12), ("D5", 0.12), ("F5", 0.24), ("E5", 0.12), ("D5", 0.12),
    ("G4", 0.12), ("B4", 0.12), ("D5", 0.12), ("G5", 0.12), ("B4", 0.24), ("REST", 0.24),
]

SFX_NAVEGAR = [("C5", 0.04)]
SFX_SELECCION = [("E5", 0.05), ("G5", 0.08)]
SFX_COMER = [("B5", 0.05), ("E6" if "E6" in NOTAS_HZ else "C6", 0.09)]
SFX_GAMEOVER = [("G4", 0.14), ("F#4", 0.14), ("F4", 0.14), ("E4", 0.35)]


def generar_wav_chiptune(secuencia, ruta_wav, sample_rate=22050, volumen=0.22):
    """Sintetiza una secuencia de notas en un archivo WAV de 8 bits (onda cuadrada + pulso)."""
    frames = bytearray()
    for nota, duracion in secuencia:
        freq = NOTAS_HZ.get(nota, 0.0)
        num_muestras = int(sample_rate * duracion)
        for i in range(num_muestras):
            if freq <= 0.0:
                val = 0
            else:
                t = i / sample_rate
                # Envolvente suave para evitar clics
                env = 1.0
                ataque = int(sample_rate * 0.008)
                caida = int(sample_rate * 0.015)
                if i < ataque:
                    env = i / max(1, ataque)
                elif i > num_muestras - caida:
                    env = max(0.0, (num_muestras - i) / max(1, caida))

                # Onda cuadrada (25% duty cycle) + sub-armónico triangular
                fase = (t * freq) % 1.0
                cuadrada = 1.0 if fase < 0.25 else -1.0
                tri = 4.0 * abs(((t * (freq * 0.5)) % 1.0) - 0.5) - 1.0
                mezcla = (0.7 * cuadrada + 0.3 * tri) * volumen * env
                val = int(max(-32767, min(32767, mezcla * 32767)))
            frames.extend(struct.pack("<h", val))

    with wave.open(ruta_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))


class MotorAudio8Bit:
    """Reproductor no bloqueante de música en bucle y efectos de sonido en Linux/macOS/Windows."""

    def __init__(self):
        self.activo = True
        self.temp_dir = tempfile.mkdtemp(prefix="snake_8bit_")
        self.reproductor = self._detectar_reproductor()
        self.archivos = {}
        self.proc_musica = None
        self.procs_sfx = []
        self.hilo_musica = None
        self.pista_actual = None
        self.detener_hilo = threading.Event()
        self.lock = threading.Lock()

        if self.reproductor:
            self._pregenerar_pistas()

    def _detectar_reproductor(self):
        if sys.platform == "win32":
            try:
                import winsound  # noqa: F401
                return "winsound"
            except ImportError:
                pass
        for cmd in ("aplay", "paplay", "pw-play", "ffplay", "afplay"):
            ruta = shutil.which(cmd)
            if ruta:
                return cmd
        return None

    def _popen_kwargs(self):
        kwargs = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if sys.platform == "win32" and hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        return kwargs

    def _pregenerar_pistas(self):
        pistas = {
            "menu": (MELODIA_MENU, 0.18),
            "juego": (MELODIA_JUEGO, 0.16),
            "navegar": (SFX_NAVEGAR, 0.22),
            "seleccion": (SFX_SELECCION, 0.24),
            "comer": (SFX_COMER, 0.26),
            "gameover": (SFX_GAMEOVER, 0.25),
        }
        for nombre, (sec, vol) in pistas.items():
            ruta = os.path.join(self.temp_dir, f"{nombre}.wav")
            generar_wav_chiptune(sec, ruta, volumen=vol)
            self.archivos[nombre] = ruta

    def _comando_play(self, ruta):
        if self.reproductor == "winsound":
            return [
                sys.executable,
                "-c",
                "import sys, winsound; winsound.PlaySound(sys.argv[1], winsound.SND_FILENAME)",
                ruta,
            ]
        if self.reproductor == "aplay":
            return ["aplay", "-q", ruta]
        if self.reproductor == "paplay":
            return ["paplay", ruta]
        if self.reproductor == "pw-play":
            return ["pw-play", ruta]
        if self.reproductor == "ffplay":
            return ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", ruta]
        if self.reproductor == "afplay":
            return ["afplay", ruta]
        return None

    def _terminar_proceso(self, proc):
        if proc is None:
            return
        try:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=1)
        except Exception:
            try:
                proc.kill()
                proc.wait(timeout=1)
            except Exception:
                pass

    def reproducir_sfx(self, nombre):
        if not self.activo or not self.reproductor or nombre not in self.archivos:
            return
        cmd = self._comando_play(self.archivos[nombre])
        if cmd:
            try:
                self.procs_sfx = [p for p in self.procs_sfx if p.poll() is None]
                self.procs_sfx.append(subprocess.Popen(cmd, **self._popen_kwargs()))
            except Exception:
                pass

    def iniciar_musica(self, nombre):
        if not self.reproductor or nombre not in self.archivos:
            return
        if self.pista_actual == nombre and self.hilo_musica and self.hilo_musica.is_alive():
            return
        self.detener_musica()
        self.pista_actual = nombre
        if not self.activo:
            return

        stop_event = threading.Event()
        self.detener_hilo = stop_event
        ruta = self.archivos[nombre]

        def bucle():
            while not stop_event.is_set() and self.activo:
                cmd = self._comando_play(ruta)
                if not cmd:
                    break
                proc = None
                try:
                    with self.lock:
                        if stop_event.is_set() or not self.activo:
                            break
                        proc = subprocess.Popen(cmd, **self._popen_kwargs())
                        self.proc_musica = proc
                    while proc.poll() is None:
                        if stop_event.is_set() or not self.activo:
                            self._terminar_proceso(proc)
                            break
                        time.sleep(0.05)
                except Exception:
                    self._terminar_proceso(proc)
                    break

        self.hilo_musica = threading.Thread(target=bucle, daemon=True)
        self.hilo_musica.start()

    def detener_musica(self):
        self.detener_hilo.set()
        with self.lock:
            proc = self.proc_musica
            self.proc_musica = None
        self._terminar_proceso(proc)

    def alternar_mute(self):
        self.activo = not self.activo
        if not self.activo:
            self.detener_musica()
        elif self.pista_actual:
            pista = self.pista_actual
            self.pista_actual = None
            self.iniciar_musica(pista)

    def limpiar(self):
        self.detener_musica()
        if self.hilo_musica and self.hilo_musica.is_alive():
            self.hilo_musica.join(timeout=1.5)
        for proc in self.procs_sfx:
            self._terminar_proceso(proc)
        self.procs_sfx.clear()
        shutil.rmtree(self.temp_dir, ignore_errors=True)


# ==============================================================================
# UTILIDADES SEGURAS DE DIBUJO EN CURSES
# ==============================================================================

def safe_addstr(stdscr, y, x, texto, attr=0):
    """Escribe texto en pantalla evitando errores si se exceden los bordes de la terminal."""
    max_y, max_x = stdscr.getmaxyx()
    if y < 0 or y >= max_y or x >= max_x:
        return
    if x < 0:
        texto = texto[-x:]
        x = 0
    disponible = max_x - x - 1
    if disponible <= 0:
        return
    try:
        stdscr.addstr(y, x, texto[:disponible], attr)
    except curses.error:
        pass


def dibujar_caja_rpg(stdscr, top, left, alto, ancho, attr_borde):
    """Dibuja un marco doble estilo diálogo de Pokémon Rojo Fuego."""
    if ancho < 4 or alto < 3:
        return
    right = left + ancho - 1
    bottom = top + alto - 1

    safe_addstr(stdscr, top, left, "+" + "=" * (ancho - 2) + "+", attr_borde)
    for y in range(top + 1, bottom):
        safe_addstr(stdscr, y, left, "|", attr_borde)
        safe_addstr(stdscr, y, right, "|", attr_borde)
    safe_addstr(stdscr, bottom, left, "+" + "=" * (ancho - 2) + "+", attr_borde)


# ==============================================================================
# ARTE Y SPRITES ESTILO POKÉMON ROJO FUEGO
# ==============================================================================

TITULO_ASCII = [
    r"  ____  _   _    _    _  _______ ",
    r" / ___|| \ | |  / \  | |/ / ____|",
    r" \___ \|  \| | / _ \ | ' /|  _|  ",
    r"  ___) | |\  |/ ___ \| . \| |___ ",
    r" |____/|_| \_/_/   \_\_|\_\_____|",
]

SPRITE_SERPIENTE = [
    r"      .---.          ",
    r"     / o o \         ",
    r"    |   ^   |        ",
    r"     \ === /         ",
    r"      |   |   .---.  ",
    r"   .--'   '--'     \ ",
    r"  /   .-------.     |",
    r" |   /         \    |",
    r"  \  \   .---. /   / ",
    r"   '--' /     '---'  ",
]

LENGUA_FRAMES = [
    "      ~              ",
    "     ~-~             ",
    "    ~---~            ",
    "     ~-~             ",
]


def dibujar_sprite_serpiente(stdscr, top, left, frame, colores):
    """Dibuja el sprite pixelado de serpiente animado con ojos parpadeantes y lengua."""
    parpadeo = (frame % 24) in (10, 11)
    offset_y = 1 if (frame // 6) % 2 == 1 else 0

    for idx, linea in enumerate(SPRITE_SERPIENTE):
        y = top + idx + offset_y
        if idx == 1 and parpadeo:
            linea = linea.replace("o o", "- -")
        safe_addstr(stdscr, y, left, linea, colores["snake"] | curses.A_BOLD)

    lengua = LENGUA_FRAMES[(frame // 3) % len(LENGUA_FRAMES)]
    safe_addstr(stdscr, top + 3 + offset_y, left + 2, lengua.strip(), colores["rojo"] | curses.A_BOLD)


# ==============================================================================
# MENÚ PRINCIPAL ESTILO POKÉMON ROJO FUEGO
# ==============================================================================

VELOCIDADES = [
    ("LENTA", 145),
    ("NORMAL", 105),
    ("RÁPIDA", 75),
    ("EXTREMA", 50),
]


def _ocultar_cursor():
    try:
        curses.curs_set(0)
    except curses.error:
        pass


def mostrar_menu(stdscr, colores, config, audio):
    """Pantalla de título y configuración previa a la partida."""
    _ocultar_cursor()
    stdscr.nodelay(True)
    stdscr.timeout(90)

    audio.iniciar_musica("menu")

    opciones = ["INICIAR AVENTURA", "VELOCIDAD", "BORDES", "ACELERACIÓN", "MÚSICA 8-BIT", "SALIR"]
    seleccion = 0
    frame = 0

    while True:
        stdscr.erase()
        alto, ancho = stdscr.getmaxyx()

        # Verificar tamaño mínimo cómodo
        if alto < 24 or ancho < 64:
            safe_addstr(stdscr, 1, 2, "TERMINAL MUY PEQUEÑA", colores["rojo"] | curses.A_BOLD)
            safe_addstr(stdscr, 3, 2, f"Actual: {ancho}x{alto} | Mínimo recomendado: 76x26", colores["texto"])
            safe_addstr(stdscr, 5, 2, "Agranda la ventana o presiona ENTER para jugar ya.", colores["amarillo"])
            stdscr.refresh()
            tecla = stdscr.getch()
            if tecla in (10, 13, curses.KEY_ENTER):
                return True
            if tecla in (ord("q"), ord("Q"), 27):
                return False
            continue

        caja_ancho = min(78, ancho - 4)
        left_base = max(2, (ancho - caja_ancho) // 2)

        # 1. Banner superior estilo portada Rojo Fuego
        dibujar_caja_rpg(stdscr, 1, left_base, 8, caja_ancho, colores["rojo"] | curses.A_BOLD)
        for i, linea in enumerate(TITULO_ASCII):
            tx = left_base + max(2, (caja_ancho - len(linea)) // 2)
            safe_addstr(stdscr, 2 + i, tx, linea, colores["amarillo"] | curses.A_BOLD)

        subtitulo = "★ EDICIÓN ROJO FUEGO • CHIPTUNE 8-BIT ★"
        sx = left_base + max(2, (caja_ancho - len(subtitulo)) // 2)
        safe_addstr(stdscr, 7, sx, subtitulo, colores["rojo"] | curses.A_BOLD)

        # 2. Zona central: Sprite animado a la izquierda + Menú RPG a la derecha
        zona_y = 10
        sprite_box_w = min(28, caja_ancho // 2 - 1)
        menu_box_w = caja_ancho - sprite_box_w - 1

        dibujar_caja_rpg(stdscr, zona_y, left_base, 12, sprite_box_w, colores["borde"])
        dibujar_sprite_serpiente(
            stdscr,
            zona_y + 1,
            left_base + max(2, (sprite_box_w - 21) // 2),
            frame,
            colores,
        )

        menu_x = left_base + sprite_box_w + 1
        dibujar_caja_rpg(stdscr, zona_y, menu_x, 12, menu_box_w, colores["borde"] | curses.A_BOLD)
        safe_addstr(stdscr, zona_y + 1, menu_x + 3, "¿QUÉ DESEAS HACER?", colores["amarillo"] | curses.A_BOLD)

        vel_nombre, _ = VELOCIDADES[config["vel_idx"]]
        bordes_txt = "SÓLIDOS" if config["paredes"] else "ATRAVESABLES"
        acel_txt = "SÍ" if config["acelerar"] else "NO"
        audio_txt = "ON" if audio.activo else "OFF"

        etiquetas = [
            "▶ INICIAR AVENTURA",
            f"VELOCIDAD:   < {vel_nombre} >",
            f"BORDES:      < {bordes_txt} >",
            f"ACELERACIÓN: < {acel_txt} >",
            f"MÚSICA 8-BIT:< {audio_txt} >",
            "SALIR DEL JUEGO",
        ]

        for idx, texto in enumerate(etiquetas):
            y = zona_y + 3 + idx
            cursor = "► " if idx == seleccion else "  "
            estilo = (colores["amarillo"] | curses.A_BOLD) if idx == seleccion else colores["texto"]
            safe_addstr(stdscr, y, menu_x + 2, cursor + texto, estilo)

        # 3. Caja inferior de controles y créditos de autores
        pie_y = zona_y + 12
        if pie_y + 4 < alto:
            dibujar_caja_rpg(stdscr, pie_y, left_base, 4, caja_ancho, colores["borde"])
            ayuda = "Controles: [↑/↓] Mover  [←/→] Cambiar  [ENTER] Elegir  [M] Mute"
            safe_addstr(stdscr, pie_y + 1, left_base + 2, ayuda, colores["texto"])

            autores = "Dirección de idea: CENJ @carlot.ss  |  Dirección Gráfica: Poldo @leop_palma09"
            ax = left_base + max(2, (caja_ancho - len(autores)) // 2)
            safe_addstr(stdscr, pie_y + 2, ax, autores, colores["amarillo"] | curses.A_BOLD)

        stdscr.refresh()
        frame += 1

        tecla = stdscr.getch()
        if tecla == -1:
            continue

        if tecla in (curses.KEY_UP, ord("w"), ord("W")):
            seleccion = (seleccion - 1) % len(opciones)
            audio.reproducir_sfx("navegar")
        elif tecla in (curses.KEY_DOWN, ord("s"), ord("S")):
            seleccion = (seleccion + 1) % len(opciones)
            audio.reproducir_sfx("navegar")
        elif tecla in (ord("m"), ord("M")):
            audio.alternar_mute()
        elif tecla in (curses.KEY_LEFT, ord("a"), ord("A"), curses.KEY_RIGHT, ord("d"), ord("D")):
            delta = -1 if tecla in (curses.KEY_LEFT, ord("a"), ord("A")) else 1
            if seleccion == 1:
                config["vel_idx"] = (config["vel_idx"] + delta) % len(VELOCIDADES)
                audio.reproducir_sfx("navegar")
            elif seleccion == 2:
                config["paredes"] = not config["paredes"]
                audio.reproducir_sfx("navegar")
            elif seleccion == 3:
                config["acelerar"] = not config["acelerar"]
                audio.reproducir_sfx("navegar")
            elif seleccion == 4:
                audio.alternar_mute()
        elif tecla in (10, 13, curses.KEY_ENTER, ord(" ")):
            if seleccion == 0:
                audio.reproducir_sfx("seleccion")
                return True
            elif seleccion == 1:
                config["vel_idx"] = (config["vel_idx"] + 1) % len(VELOCIDADES)
                audio.reproducir_sfx("navegar")
            elif seleccion == 2:
                config["paredes"] = not config["paredes"]
                audio.reproducir_sfx("navegar")
            elif seleccion == 3:
                config["acelerar"] = not config["acelerar"]
                audio.reproducir_sfx("navegar")
            elif seleccion == 4:
                audio.alternar_mute()
            elif seleccion == 5:
                return False
        elif tecla in (ord("q"), ord("Q"), 27):
            return False


# ==============================================================================
# BUCLE PRINCIPAL DE JUEGO
# ==============================================================================

def jugar_partida(stdscr, colores, config, audio):
    """Ejecuta una partida de Snake con los parámetros elegidos."""
    _ocultar_cursor()
    stdscr.nodelay(True)

    audio.iniciar_musica("juego")

    alto, ancho = stdscr.getmaxyx()
    top, left = 2, 2
    bottom, right = alto - 2, ancho - 3

    centro_y = (top + bottom) // 2
    centro_x = (left + right) // 2
    serpiente = [
        (centro_y, centro_x),
        (centro_y, centro_x - 1),
        (centro_y, centro_x - 2),
    ]

    direccion = curses.KEY_RIGHT
    puntaje = 0
    vel_nombre, velocidad = VELOCIDADES[config["vel_idx"]]
    pausado = False

    def generar_comida():
        while True:
            y = random.randint(top + 1, bottom - 1)
            x = random.randint(left + 1, right - 1)
            if (y, x) not in serpiente:
                return (y, x)

    comida = generar_comida()

    while True:
        stdscr.timeout(velocidad)
        stdscr.erase()

        # Barra superior de estado
        modo_borde = "SÓLIDOS" if config["paredes"] else "LIBRES"
        audio_estado = "ON" if audio.activo else "OFF"
        barra = (
            f" SNAKE ROJO FUEGO | Puntos: {puntaje} | Vel: {vel_nombre} | "
            f"Bordes: {modo_borde} | Audio[M]: {audio_estado} | [P]ausa [ESC]Menú "
        )
        safe_addstr(stdscr, 0, left, barra, colores["amarillo"] | curses.A_BOLD)

        # Dibujar bordes del tablero
        char_h = "=" if config["paredes"] else "."
        char_v = "|" if config["paredes"] else ":"
        color_borde = colores["rojo"] if config["paredes"] else colores["borde"]

        safe_addstr(stdscr, top, left, "+" + char_h * (right - left - 1) + "+", color_borde)
        safe_addstr(stdscr, bottom, left, "+" + char_h * (right - left - 1) + "+", color_borde)
        for y in range(top + 1, bottom):
            safe_addstr(stdscr, y, left, char_v, color_borde)
            safe_addstr(stdscr, y, right, char_v, color_borde)

        # Dibujar comida y serpiente
        safe_addstr(stdscr, comida[0], comida[1], "●", colores["rojo"] | curses.A_BOLD)
        for i, (y, x) in enumerate(serpiente):
            caracter = "@" if i == 0 else "o"
            safe_addstr(stdscr, y, x, caracter, colores["snake"] | (curses.A_BOLD if i == 0 else 0))

        if pausado:
            msg_pausa = " [ JUEGO EN PAUSA - Presiona P para continuar ] "
            safe_addstr(
                stdscr,
                centro_y,
                max(left + 1, (ancho - len(msg_pausa)) // 2),
                msg_pausa,
                colores["amarillo"] | curses.A_REVERSE | curses.A_BOLD,
            )

        stdscr.refresh()

        tecla = stdscr.getch()
        if tecla in (ord("p"), ord("P")):
            pausado = not pausado
            continue
        if tecla in (ord("m"), ord("M")):
            audio.alternar_mute()
            continue
        if tecla in (27, ord("q"), ord("Q")):
            return "menu"

        if pausado:
            continue

        mapa_wasd = {
            ord("w"): curses.KEY_UP,
            ord("W"): curses.KEY_UP,
            ord("s"): curses.KEY_DOWN,
            ord("S"): curses.KEY_DOWN,
            ord("a"): curses.KEY_LEFT,
            ord("A"): curses.KEY_LEFT,
            ord("d"): curses.KEY_RIGHT,
            ord("D"): curses.KEY_RIGHT,
        }
        tecla = mapa_wasd.get(tecla, tecla)

        opuestos = {
            curses.KEY_UP: curses.KEY_DOWN,
            curses.KEY_DOWN: curses.KEY_UP,
            curses.KEY_LEFT: curses.KEY_RIGHT,
            curses.KEY_RIGHT: curses.KEY_LEFT,
        }
        if tecla in opuestos and tecla != opuestos[direccion]:
            direccion = tecla

        cabeza_y, cabeza_x = serpiente[0]
        if direccion == curses.KEY_UP:
            cabeza_y -= 1
        elif direccion == curses.KEY_DOWN:
            cabeza_y += 1
        elif direccion == curses.KEY_LEFT:
            cabeza_x -= 1
        elif direccion == curses.KEY_RIGHT:
            cabeza_x += 1

        # Manejo de bordes (choque o teletransporte)
        if config["paredes"]:
            if cabeza_y <= top or cabeza_y >= bottom or cabeza_x <= left or cabeza_x >= right:
                audio.detener_musica()
                audio.reproducir_sfx("gameover")
                return pantalla_gameover(stdscr, colores, puntaje, ancho, centro_y, left)
        else:
            if cabeza_y <= top:
                cabeza_y = bottom - 1
            elif cabeza_y >= bottom:
                cabeza_y = top + 1
            if cabeza_x <= left:
                cabeza_x = right - 1
            elif cabeza_x >= right:
                cabeza_x = left + 1

        nueva_cabeza = (cabeza_y, cabeza_x)
        if nueva_cabeza in serpiente:
            audio.detener_musica()
            audio.reproducir_sfx("gameover")
            return pantalla_gameover(stdscr, colores, puntaje, ancho, centro_y, left)

        serpiente.insert(0, nueva_cabeza)

        if nueva_cabeza == comida:
            puntaje += 10
            audio.reproducir_sfx("comer")
            comida = generar_comida()
            if config["acelerar"]:
                velocidad = max(35, velocidad - 3)
        else:
            serpiente.pop()


def pantalla_gameover(stdscr, colores, puntaje, ancho, centro_y, left):
    """Muestra el cartel final estilo RPG y permite reiniciar o volver al menú."""
    stdscr.nodelay(False)
    box_w = min(54, ancho - 4)
    bx = max(left + 1, (ancho - box_w) // 2)
    by = max(3, centro_y - 3)

    dibujar_caja_rpg(stdscr, by, bx, 6, box_w, colores["rojo"] | curses.A_BOLD)
    safe_addstr(stdscr, by + 1, bx + 3, "¡LA SERPIENTE SE HA DEBILITADO!", colores["rojo"] | curses.A_BOLD)
    safe_addstr(stdscr, by + 2, bx + 3, f"Puntaje obtenido: {puntaje} pts", colores["amarillo"] | curses.A_BOLD)
    safe_addstr(stdscr, by + 4, bx + 3, "[R] Reintentar   [M/ENTER] Menú   [Q] Salir", colores["texto"])
    stdscr.refresh()

    while True:
        tecla = stdscr.getch()
        if tecla in (ord("r"), ord("R")):
            return "reintentar"
        if tecla in (ord("m"), ord("M"), 10, 13, curses.KEY_ENTER, 27):
            return "menu"
        if tecla in (ord("q"), ord("Q")):
            return "salir"


# ==============================================================================
# PUNTO DE ENTRADA
# ==============================================================================

def _configurar_entorno_windows():
    """Prepara la consola de Windows (UTF-8 y baja latencia de tecla ESC)."""
    if sys.platform != "win32":
        return
    os.environ.setdefault("ESCDELAY", "25")
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleCP(65001)
        kernel32.SetConsoleOutputCP(65001)
    except Exception:
        pass


def main(stdscr):
    stdscr.keypad(True)
    if curses.has_colors():
        curses.start_color()
        bg = -1
        try:
            curses.use_default_colors()
        except curses.error:
            bg = curses.COLOR_BLACK
        curses.init_pair(1, curses.COLOR_GREEN, bg)
        curses.init_pair(2, curses.COLOR_RED, bg)
        curses.init_pair(3, curses.COLOR_YELLOW, bg)
        curses.init_pair(4, curses.COLOR_CYAN, bg)
        curses.init_pair(5, curses.COLOR_WHITE, bg)
        colores = {
            "snake": curses.color_pair(1),
            "rojo": curses.color_pair(2),
            "amarillo": curses.color_pair(3),
            "borde": curses.color_pair(4),
            "texto": curses.color_pair(5),
        }
    else:
        colores = {k: curses.A_NORMAL for k in ("snake", "rojo", "amarillo", "borde", "texto")}

    config = {
        "vel_idx": 1,      # NORMAL por defecto
        "paredes": True,   # Bordes sólidos por defecto
        "acelerar": True,  # Aceleración progresiva activada
    }

    audio = MotorAudio8Bit()
    try:
        while True:
            iniciar = mostrar_menu(stdscr, colores, config, audio)
            if not iniciar:
                break
            while True:
                accion = jugar_partida(stdscr, colores, config, audio)
                if accion == "reintentar":
                    continue
                elif accion == "menu":
                    break
                else:
                    return
    finally:
        audio.limpiar()


if __name__ == "__main__":
    _configurar_entorno_windows()
    curses.wrapper(main)
