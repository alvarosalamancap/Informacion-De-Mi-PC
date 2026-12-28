# Información de Mi PC · NEXUS

Sistema para inspeccionar el equipo: CLI mejorada y panel web local con telemetría en tiempo real.

El programa original era un menú de consola con sistema, red, conexiones y disco. Esta versión conserva esa idea y la convierte en un monitor completo.

## Qué incluye

- Información de sistema, CPU, memoria, discos, red y conexiones
- Procesos, sensores, GPU NVIDIA, batería y puntaje de salud
- Panel web con diseño tecnológico, gráficos en vivo y exportación JSON
- CLI con menú, comandos directos y salida JSON

## Requisitos

- Python 3.10+
- Dependencias de `requirements.txt`

```bash
python3 -m pip install -r requirements.txt
```

## Panel web

```bash
python3 web/app.py
```

Abre [http://127.0.0.1:5050](http://127.0.0.1:5050). El servidor escucha solo en local.

Atajos: `1`–`9` y `0` cambian de vista, `R` actualiza.

## CLI

```bash
python3 informacion_pc.py
python3 informacion_pc.py todo
python3 informacion_pc.py cpu
python3 informacion_pc.py --json
```

## API local

| Ruta | Uso |
| --- | --- |
| `/api/system` | Identidad del equipo |
| `/api/live` | CPU, RAM, discos, red, sensores y salud |
| `/api/processes` | Procesos (`q`, `sort`, `limit`) |
| `/api/connections` | Conexiones (`q`, `limit`) |
| `/api/snapshot` | Captura completa |
| `/api/export` | Descarga del informe JSON |

## Nota

Las métricas corresponden a la máquina donde corre el proceso. Sensores, batería y GPU aparecen solo si el sistema los expone.
