#!/usr/bin/env python3
import sys
from datetime import datetime

# Formatos de fecha aceptados, puedes añadir más si quieres
FORMATOS_FECHA = [
    "%d/%m/%Y",  # 31/12/2025
    "%Y-%m-%d",  # 2025-12-31
    "%d-%m-%Y",  # 31-12-2025
]

def parse_fecha(cadena):
    for fmt in FORMATOS_FECHA:
        try:
            return datetime.strptime(cadena, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"Formato de fecha no válido: '{cadena}'. "
        "Ejemplos válidos: 31/12/2025, 2025-12-31, 31-12-2025"
    )

def main():
    if len(sys.argv) != 3:
        print("Uso: python nombre_del_script.py FECHA1 FECHA2")
        print("Ejemplo: python nombre_del_script.py 01/01/2024 15/01/2024")
        sys.exit(1)

    fecha1_str = sys.argv[1]
    fecha2_str = sys.argv[2]

    try:
        fecha1 = parse_fecha(fecha1_str)
        fecha2 = parse_fecha(fecha2_str)
    except ValueError as e:
        print(e)
        sys.exit(1)

    dias = abs((fecha2 - fecha1).days)
    print(dias)

if __name__ == "__main__":
    main()
