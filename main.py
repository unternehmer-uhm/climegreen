"""Punto de entrada de CLIMEGREEN.

Permite ejecutar la aplicación con:
    python main.py            (desde la raíz del proyecto)
    python -m climegreen      (como módulo del paquete)
"""

from climegreen.ui.cli import main

if __name__ == "__main__":
    main()
