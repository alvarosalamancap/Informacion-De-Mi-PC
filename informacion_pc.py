#!/usr/bin/env python3
"""CLI mejorada de Información de Mi PC."""

from __future__ import annotations

import argparse
import json
import sys

import collector

RESET = "\033[0m"
CYAN = "\033[36m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
MAGENTA = "\033[35m"
BOLD = "\033[1m"
DIM = "\033[2m"


def _supports_color() -> bool:
    return sys.stdout.isatty()


def paint(text: str, color: str) -> str:
    if not _supports_color():
        return text
    return f"{color}{text}{RESET}"


def header(title: str) -> None:
    line = "─" * 56
    print(paint(line, CYAN))
    print(paint(f"  {title}", BOLD + CYAN))
    print(paint(line, CYAN))


def print_system() -> None:
    info = collector.system_info()
    header("Información del sistema")
    rows = [
        ("Hostname", info["hostname"]),
        ("Usuario", info["user"]),
        ("Sistema", f"{info['os']} {info['os_release']}"),
        ("Versión", info["os_version"]),
        ("Arquitectura", info["architecture"]),
        ("Procesador", info["processor"]),
        ("Núcleos", f"{info['cpu_physical']} físicos / {info['cpu_logical']} lógicos"),
        ("Frecuencia", f"{info['cpu_freq_mhz']} MHz" if info["cpu_freq_mhz"] else "N/D"),
        ("Arranque", info["boot_time"]),
        ("Uptime", info["uptime"]),
        ("Python", info["python"]),
    ]
    for label, value in rows:
        print(f"  {paint(label + ':', GREEN)} {value}")


def print_cpu() -> None:
    info = collector.cpu_info()
    header("CPU")
    print(f"  Uso total: {paint(str(info['percent']) + '%', YELLOW)}")
    if info["load_avg"]:
        print(f"  Carga: {', '.join(str(v) for v in info['load_avg'])}")
    print("  Por núcleo:")
    for index, value in enumerate(info["per_cpu"], start=1):
        bar = "█" * int(value / 5) + "░" * (20 - int(value / 5))
        print(f"    CPU{index:<2} {bar} {value:5.1f}%")


def print_memory() -> None:
    info = collector.memory_info()
    header("Memoria")
    print(f"  RAM:  {info['used_h']} / {info['total_h']}  ({info['percent']}%)")
    print(f"  Libre disponible: {info['available_h']}")
    print(f"  Swap: {info['swap_used_h']} / {info['swap_total_h']}  ({info['swap_percent']}%)")


def print_network() -> None:
    info = collector.network_info()
    header("Información de red")
    io = info["io"]
    print(f"  Enviado: {io['bytes_sent_h']}   Recibido: {io['bytes_recv_h']}")
    print(f"  Tasa actual: ↑ {io['sent_bps_h']}   ↓ {io['recv_bps_h']}")
    for iface in info["interfaces"]:
        state = paint("UP", GREEN) if iface["is_up"] else paint("DOWN", YELLOW)
        print(f"\n  {paint(iface['name'], MAGENTA)}  [{state}]  MTU {iface['mtu']}")
        for address in iface["addresses"]:
            print(f"    {address['family']:<8} {address['address']}")


def print_connections(limit: int = 40) -> None:
    info = collector.connections_info(limit=limit)
    header("Conexiones de red")
    print(f"  Total: {info['total']}   Mostrando: {info['shown']}")
    if info["counts"]:
        summary = "  ".join(f"{key}={value}" for key, value in sorted(info["counts"].items()))
        print(f"  {DIM}{summary}{RESET}" if _supports_color() else f"  {summary}")
    print(f"  {'PROTO':<6} {'ESTADO':<14} {'LOCAL':<24} {'REMOTO':<24} PROCESO")
    for item in info["items"]:
        print(
            f"  {item['protocol']:<6} {item['status']:<14} {item['local']:<24} "
            f"{item['remote']:<24} {item['process']}"
        )


def print_disks() -> None:
    info = collector.disk_info()
    header("Almacenamiento")
    io = info["io"]
    print(f"  I/O: lectura {io['read_bps_h']}   escritura {io['write_bps_h']}")
    for part in info["partitions"]:
        print(
            f"  {part['mountpoint']:<16} {part['fstype']:<8} "
            f"{part['used_h']} / {part['total_h']}  ({part['percent']}%)  libre {part['free_h']}"
        )


def print_processes(limit: int = 15) -> None:
    info = collector.processes_info(limit=limit, sort="cpu")
    header("Procesos con más CPU")
    print(f"  Total de procesos: {info['total']}")
    print(f"  {'PID':<8} {'CPU%':>6} {'MEM%':>6} {'RSS':>10}  NOMBRE")
    for item in info["items"]:
        print(f"  {item['pid']:<8} {item['cpu']:>6.1f} {item['memory']:>6.1f} {item['rss_h']:>10}  {item['name']}")


def print_sensors() -> None:
    info = collector.sensors_info()
    header("Sensores, batería y GPU")
    if info["battery"]:
        battery = info["battery"]
        plug = "conectado" if battery["plugged"] else "batería"
        print(f"  Batería: {battery['percent']}% ({plug})  restante {battery['secs_left_h']}")
    else:
        print("  Batería: no detectada")
    if info["gpus"]:
        for gpu in info["gpus"]:
            print(
                f"  GPU: {gpu['name']}  uso {gpu['utilization']}%  "
                f"VRAM {gpu['memory_used_mb']:.0f}/{gpu['memory_total_mb']:.0f} MB  {gpu['temperature']}°C"
            )
    else:
        print("  GPU NVIDIA: no detectada")
    if info["temperatures"]:
        for temp in info["temperatures"][:12]:
            print(f"  {temp['label']}: {temp['current']}°C")
    else:
        print("  Temperaturas: no disponibles en este equipo")


def print_health() -> None:
    live = collector.live_metrics()
    health = live["health"]
    header("Salud del sistema")
    print(f"  Puntaje: {health['score']}/100  ({health['status']})")
    if not health["alerts"]:
        print(paint("  Sin alertas activas.", GREEN))
        return
    for alert in health["alerts"]:
        color = YELLOW if alert["level"] == "warning" else "\033[31m"
        print(f"  {paint(alert['level'].upper(), color)}  {alert['text']}")


def print_all() -> None:
    print_system()
    print()
    print_cpu()
    print()
    print_memory()
    print()
    print_disks()
    print()
    print_network()
    print()
    print_sensors()
    print()
    print_health()


def interactive_menu() -> None:
    actions = {
        "1": print_system,
        "2": print_cpu,
        "3": print_memory,
        "4": print_network,
        "5": print_connections,
        "6": print_disks,
        "7": print_processes,
        "8": print_sensors,
        "9": print_health,
        "10": print_all,
    }
    while True:
        print()
        print(paint("╔══════════════════════════════════════╗", CYAN))
        print(paint("║     INFORMACIÓN DE MI PC  ·  CLI     ║", BOLD + CYAN))
        print(paint("╚══════════════════════════════════════╝", CYAN))
        print("  1. Sistema")
        print("  2. CPU")
        print("  3. Memoria")
        print("  4. Red")
        print("  5. Conexiones")
        print("  6. Discos")
        print("  7. Procesos")
        print("  8. Sensores / GPU / batería")
        print("  9. Salud del sistema")
        print(" 10. Informe completo")
        print(" 11. Exportar JSON")
        print("  0. Salir")
        option = input(paint("Seleccione una opción: ", YELLOW)).strip()
        print()
        if option == "0":
            print(paint("Create by @alvarosalamancap", DIM))
            print("Saliendo. Hasta luego.")
            break
        if option == "11":
            path = "informe-pc.json"
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(collector.export_report(), handle, ensure_ascii=False, indent=2)
            print(f"Informe guardado en {path}")
            continue
        action = actions.get(option)
        if action:
            action()
        else:
            print("Opción no válida. Intente nuevamente.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Información de Mi PC — CLI")
    parser.add_argument(
        "section",
        nargs="?",
        choices=["sistema", "cpu", "memoria", "red", "conexiones", "discos", "procesos", "sensores", "salud", "todo"],
        help="Sección a mostrar. Sin argumentos abre el menú interactivo.",
    )
    parser.add_argument("--json", action="store_true", help="Imprime el informe completo en JSON")
    args = parser.parse_args()

    if args.json:
        json.dump(collector.export_report(), sys.stdout, ensure_ascii=False, indent=2)
        print()
        return

    mapping = {
        "sistema": print_system,
        "cpu": print_cpu,
        "memoria": print_memory,
        "red": print_network,
        "conexiones": print_connections,
        "discos": print_disks,
        "procesos": print_processes,
        "sensores": print_sensors,
        "salud": print_health,
        "todo": print_all,
    }
    if args.section:
        mapping[args.section]()
        return
    interactive_menu()


if __name__ == "__main__":
    main()
