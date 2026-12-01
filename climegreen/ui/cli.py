"""Interfaz de línea de comandos de CLIMEGREEN (punto de entrada del menú).

Este módulo solo orquesta: delega la lógica en climegreen.core y las
constantes/rutas en climegreen.config.
"""

from typing import Any

from climegreen.config import RUTA_DATOS, ZONAS_VALIDAS, resolver_ruta_datos
from climegreen.core import alertas, almacenamiento, validaciones


def _cargar_lista_registros() -> list[dict[str, Any]]:
    """Carga los registros desde el módulo de almacenamiento."""
    datos = almacenamiento.cargar_datos(resolver_ruta_datos())
    if isinstance(datos, list):
        return datos
    return []


def _obtener_zonas_validas() -> list[str]:
    """Obtiene la lista de zonas válidas desde la configuración centralizada."""
    return ZONAS_VALIDAS


def pedir_texto_obligatorio(etiqueta: str) -> str:
    """Pide un texto no vacío con reintento."""
    while True:
        valor = input(etiqueta).strip()
        if valor:
            return valor
        print("Error: este campo no puede quedar vacío. Inténtalo de nuevo.")


def pedir_numero_flotante(etiqueta: str) -> float:
    """Pide un número decimal con reintento ante letras o campos vacíos."""
    while True:
        entrada = input(etiqueta).strip().replace(",", ".")
        if not entrada:
            print("Error: este campo no puede quedar vacío. Inténtalo de nuevo.")
            continue
        try:
            return float(entrada)
        except ValueError:
            print("Error: debes introducir un valor numérico (ej. 22.5). Inténtalo de nuevo.")


def validar_registro(registro: dict[str, Any]) -> tuple[bool, str]:
    """Valida el registro usando las funciones del módulo de validaciones."""
    zonas_validas = _obtener_zonas_validas()

    try:
        if not validaciones.validar_fecha(registro.get("fecha", "")):
            return False, "Fecha no válida (usa formato DD/MM/YYYY y que no sea futura)."

        if not validaciones.validar_zona(registro.get("zona", ""), zonas_validas):
            return False, f"Zona no válida. Zonas permitidas: {', '.join(zonas_validas)}."

        controles_numericos = [
            ("temperatura", validaciones.validar_temperatura, "Temperatura fuera de rango (-20 a 50 °C)."),
            ("humedad", validaciones.validar_humedad, "Humedad fuera de rango (0 a 100 %)."),
            ("viento", validaciones.validar_viento, "Viento fuera de rango (0 a 150 km/h)."),
            ("lluvia", validaciones.validar_lluvia, "Lluvia no válida (debe ser 0 mm o superior)."),
        ]

        for campo, funcion_val, mensaje_error in controles_numericos:
            if not funcion_val(registro.get(campo)):
                return False, mensaje_error

        return True, "Registro válido"
    except Exception as error:
        return False, f"Error al validar el registro: {error}"


def guardar_registro(registro: dict[str, Any]) -> bool:
    """Persiste el registro mediante el módulo de almacenamiento."""
    ruta = str(RUTA_DATOS)
    datos = _cargar_lista_registros()
    anadido = almacenamiento.agregar_registro(datos, registro)
    if not anadido:
        return False
    almacenamiento.guardar_datos(ruta, datos)
    return True


def evaluar_alertas(registro: dict[str, Any]) -> list[str]:
    """Evalúa alertas a partir del registro mediante el módulo de alertas."""
    resultado = alertas.evaluar_registro(registro)
    if isinstance(resultado, list):
        return resultado
    return [str(resultado)] if resultado else []


def validar_zona_entrada(zona: str) -> tuple[bool, str]:
    """Valida la zona introducida por el usuario contra las zonas configuradas."""
    zonas_validas = _obtener_zonas_validas()
    try:
        es_valida = bool(validaciones.validar_zona(zona, zonas_validas))
        if es_valida:
            return True, "Zona válida"
        return False, f"Zona no válida. Zonas permitidas: {', '.join(zonas_validas)}."
    except Exception as error:
        return False, f"Error al validar la zona: {error}"


def obtener_registros_por_zona(zona: str) -> list[dict[str, Any]]:
    """Filtra los registros almacenados por zona."""
    datos = _cargar_lista_registros()
    filtrados = almacenamiento.filtrar_por_zona(datos, zona)
    if isinstance(filtrados, list):
        return filtrados
    return []


def imprimir_tabla_registros(zona: str, registros: list[dict[str, Any]]) -> None:
    """Imprime los registros filtrados en formato de tabla legible por consola."""
    print(f"\n--- Registros para la zona: {zona} ---")
    if not registros:
        print("No hay mediciones registradas para esta zona.")
        return

    cabeceras = ["Fecha", "Zona", "Temp (°C)", "Hum (%)", "Viento (km/h)", "Lluvia (mm)"]
    filas: list[list[str]] = []

    for item in registros:
        filas.append([
            str(item.get("fecha", "")),
            str(item.get("zona", zona)),
            str(item.get("temperatura", "")),
            str(item.get("humedad", "")),
            str(item.get("viento", "")),
            str(item.get("lluvia", "")),
        ])

    anchos = [
        max(len(cabeceras[i]), *(len(fila[i]) for fila in filas))
        for i in range(len(cabeceras))
    ]

    linea_sep = "+" + "+".join("-" * (ancho + 2) for ancho in anchos) + "+"
    encabezado = "|" + "|".join(f" {cabeceras[i]:<{anchos[i]}} " for i in range(len(cabeceras))) + "|"

    print(linea_sep)
    print(encabezado)
    print(linea_sep)
    for fila in filas:
        print("|" + "|".join(f" {fila[i]:<{anchos[i]}} " for i in range(len(cabeceras))) + "|")
    print(linea_sep)


def opcion_registrar() -> None:
    """Flujo completo de la opción 1: Registrar medición climática."""
    print("\n--- Registrar nueva medición en CLIMEGREEN ---")
    while True:
        fecha = pedir_texto_obligatorio("Fecha (DD/MM/YYYY): ")
        zona = pedir_texto_obligatorio("Zona / Distrito: ")
        temperatura = pedir_numero_flotante("Temperatura (°C): ")
        humedad = pedir_numero_flotante("Humedad (%): ")
        viento = pedir_numero_flotante("Viento (km/h): ")
        lluvia = pedir_numero_flotante("Lluvia (mm): ")

        registro = {
            "fecha": fecha,
            "zona": zona,
            "temperatura": temperatura,
            "humedad": humedad,
            "viento": viento,
            "lluvia": lluvia,
        }

        es_valido, mensaje = validar_registro(registro)
        if not es_valido:
            print(f"\nDatos no válidos: {mensaje}")
            reintentar = input("¿Quieres volver a introducir los datos? (s/n): ").strip().lower()
            if reintentar == "s":
                continue
            print("Registro cancelado.")
            return

        try:
            guardado = guardar_registro(registro)
        except Exception as error:
            print(f"\nError al guardar el registro: {error}")
            return

        if not guardado:
            print("No se guardó el registro porque ya existía o no se pudo añadir.")
            return

        lista_alertas = evaluar_alertas(registro)
        print("\nRegistro completado correctamente.")
        print(alertas.formatear_bloque_alertas(lista_alertas, zona=registro.get("zona")))
        break


def opcion_consultar_por_zona() -> None:
    """Flujo de la opción 2: Consultar por zona con salida en tabla."""
    print("\n--- Consultar mediciones por zona ---")
    zona = pedir_texto_obligatorio("Introduce la zona a consultar: ")

    es_valida, mensaje = validar_zona_entrada(zona)
    if not es_valida:
        print(f"\nAviso: {mensaje} Volviendo al menú principal.")
        return

    try:
        registros = obtener_registros_por_zona(zona)
    except Exception as error:
        print(f"\nError al consultar los registros: {error}")
        return

    imprimir_tabla_registros(zona, registros)


def ver_historico() -> None:
    """Muestra el histórico completo de registros (opción 3)."""
    registros = _cargar_lista_registros()
    imprimir_tabla_registros("(todas)", registros)


def mostrar_menu() -> None:
    print("\n=== CLIMEGREEN ===")
    print("1) Registrar")
    print("2) Consultar por zona")
    print("3) Histórico")
    print("4) Salir")


def main() -> None:
    while True:
        mostrar_menu()
        try:
            opcion = input("Selecciona una opción (1-4): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nSalida limpia de CLIMEGREEN. ¡Hasta pronto!")
            break

        if opcion == "1":
            opcion_registrar()
        elif opcion == "2":
            opcion_consultar_por_zona()
        elif opcion == "3":
            ver_historico()
        elif opcion == "4":
            print("\nSalida limpia de CLIMEGREEN. ¡Hasta pronto!")
            break
        else:
            print("\nOpción no válida. Introduce un número entre 1 y 4.")


if __name__ == "__main__":
    main()