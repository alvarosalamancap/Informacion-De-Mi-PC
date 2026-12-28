# Información de Mi PC

Monitor local del equipo, con panel web y consola. Muestra el estado del sistema en tiempo real: hardware, recursos, red, procesos y salud general.

**Autor:** Alvaro Salamanca Peña  
**Perfil:** Ingeniero en Computación e Informática  
**GitHub:** [github.com/alvarosalamancap](https://github.com/alvarosalamancap)

## Descripción

Este proyecto nació como un menú en Python para consultar información básica del PC. La versión actual conserva esa idea y la convierte en una herramienta de diagnóstico local, pensada para uso personal y para revisión técnica del equipo.

El panel web se ejecuta en la misma máquina que se quiere inspeccionar. No envía telemetría a servicios externos.

## Funcionalidades

- Identidad del sistema: hostname, usuario, sistema operativo, arquitectura y tiempo de actividad
- CPU: uso total, uso por núcleo, frecuencia y carga
- Memoria RAM y swap
- Discos, particiones y velocidad de lectura y escritura
- Interfaces de red, direcciones y tráfico
- Conexiones activas, con filtro por IP, puerto o proceso
- Procesos, con búsqueda y orden por CPU, memoria, nombre o PID
- Sensores, batería y GPU NVIDIA cuando el sistema los expone
- Puntaje de salud y alertas
- Exportación del informe en JSON
- CLI con menú interactivo, comandos directos y salida JSON

## Requisitos

- Python 3.10 o superior
- Dependencias listadas en `requirements.txt`

```bash
python3 -m pip install -r requirements.txt
```

## Panel web

```bash
python3 web/app.py
```

Abrir [http://127.0.0.1:5050](http://127.0.0.1:5050).

El servidor escucha solo en local. Atajos: `1` a `9` y `0` cambian de vista, `R` actualiza las métricas.

## Consola

```bash
python3 informacion_pc.py
python3 informacion_pc.py todo
python3 informacion_pc.py cpu
python3 informacion_pc.py --json
```

## API local

| Ruta | Descripción |
| --- | --- |
| `/api/system` | Identidad del equipo |
| `/api/live` | CPU, memoria, discos, red, sensores y salud |
| `/api/processes` | Procesos. Parámetros: `q`, `sort`, `limit` |
| `/api/connections` | Conexiones. Parámetros: `q`, `limit` |
| `/api/snapshot` | Captura completa |
| `/api/export` | Descarga del informe JSON |

## Estructura

```text
collector.py          Recolección de métricas
informacion_pc.py     Interfaz de consola
web/app.py            Servidor del panel web
web/static/           Interfaz del panel
tests/                Pruebas del recolector
```

## Pruebas

```bash
python3 -m pytest tests/test_collector.py
```

## Nota técnica

Las métricas corresponden a la máquina donde se ejecuta el programa. Los sensores, la batería y la GPU aparecen solo si el sistema operativo los expone.
