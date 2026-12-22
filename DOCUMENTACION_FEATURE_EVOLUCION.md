# Documentación de `features_evolucion`

Este documento describe todos los cambios presentes en la rama
`features_evolucion` y distingue entre:

- **Contenido incorporado desde `features`**: cambios de `cdd3454` a
  `ba2aa96`.
- **Trabajo añadido en esta evolución**: cambios de `ba2aa96` al commit
  actual `ac573cc`.

Antes de añadir este documento, la rama contenía 18 archivos distintos respecto
de su punto de partida `cdd3454`: 10 modificados y 8 creados. Con este
documento, el total actual es 19 archivos: 10 modificados y 9 creados.

## Historial de commits añadido

| Commit | Cambio |
|---|---|
| `7c11e7a` | Integración inicial de previsión Open-Meteo por territorios |
| `92ab7a7` | Datos de mediciones API para 20/12/2026 y 21/12/2026 |
| `d8ea015` | Ventanas emergentes para errores y 8 filas por página |
| `9e792ce` | Prioridad de datos API sobre datos manuales |
| `b8c9fd5` | Ventana emergente para alertas |
| `0c15b2a` | Estadísticas históricas de dos años desde Open-Meteo Archive |
| `ac573cc` | Configuración global persistente de zonas |
| `f1e750d` | Documento detallado de todos los cambios |

## Alcance completo respecto de `cdd3454`

### `.env.example`

**Tipo:** modificado.

Se añadieron las variables públicas de Open-Meteo:

- `OPEN_METEO_WEATHER_BASE_URL`
- `OPEN_METEO_GEOCODING_BASE_URL`
- `OPEN_METEO_API_KEY`
- `OPEN_METEO_USER_AGENT`

La URL meteorológica apunta a `https://api.open-meteo.com/v1`, la de
geocodificación a `https://geocoding-api.open-meteo.com/v1`, la clave queda
vacía para uso público y el agente identifica a ClimeGreen.

### `src/climegreen/api_client.py`

**Tipo:** creado.

Implementa el cliente HTTP reutilizable para Open-Meteo:

- Lectura de configuración desde variables de entorno y `.env`.
- Solicitudes GET con `requests`.
- Timeout configurable.
- Reintentos para timeout, errores de red, HTTP 429 y errores 5xx.
- Retraso configurable entre reintentos.
- Decodificación y validación de JSON.
- Registro estructurado de cada solicitud con estado, latencia, intento y
  resultado.
- Gestión de clave opcional `apikey`.
- Geocodificación por nombre.
- Consulta meteorológica por ubicación.
- Prueba de conexión con Madrid.
- Excepciones específicas `ApiConfigurationError` y `ApiError`.

Este archivo es la base técnica de las consultas de previsión, mediciones y
estadísticas históricas.

### `src/climegreen/logging_config.py`

**Tipo:** creado.

Configura el registro central de ClimeGreen:

- Logger compartido `climegreen`.
- Escritura en `logs/climegreen.log`.
- Salida simultánea a consola.
- Formato con fecha, nivel, módulo y mensaje.
- Configuración única mediante `_climegreen_configured`.
- Creación automática del directorio de logs.

### `src/climegreen/appwrite.py`

**Tipo:** modificado.

Se añadió la inicialización del sistema de logs al entrar en la Function de
Appwrite. Esto garantiza que las solicitudes, errores y operaciones de API
queden registrados también en el entorno desplegado.

### `src/climegreen/cli.py`

**Tipo:** modificado.

La ejecución de la interfaz de consola inicia ahora la configuración central
de logs. Las operaciones realizadas desde el menú quedan registradas con el
mismo formato que las demás interfaces.

### `src/climegreen/gui.py`

**Tipo:** modificado.

La interfaz gráfica inicializa el logging al lanzar la aplicación Tkinter.
Así se registran operaciones y errores sin depender de la interfaz web.

### `src/climegreen/config.py`

**Tipo:** modificado.

Se incorporaron dos rutas centralizadas:

- `LOG_PATH`: archivo de logs.
- `TERRITORY_CONFIG_PATH`: archivo JSON de asignaciones de provincias y
  ciudades autónomas por zona.

La ruta de configuración territorial se usa para persistir los cambios hechos
desde la pestaña Configuración.

### `src/climegreen/forecast.py`

**Tipo:** creado.

Contiene toda la lógica de datos meteorológicos y agregación por zona:

1. **Cliente por defecto**
   - Usa `OPEN_METEO_WEATHER_BASE_URL` cuando está disponible.
   - Usa `https://api.open-meteo.com/v1` como valor público por defecto.

2. **Previsión actual**
   - `fetch_current_forecasts()` solicita datos actuales de los 52
     territorios.
   - Obtiene temperatura, sensación térmica, humedad, precipitación, lluvia,
     viento y código meteorológico.
   - Convierte el código WMO a texto en español.
   - Permite recibir una lista de territorios configurada.

3. **Mediciones de 20/12/2026 y 21/12/2026**
   - `fetch_measurement_records()` solicita datos diarios para esas dos fechas.
   - Agrupa los 52 territorios por las cinco zonas.
   - Calcula promedios de temperatura, humedad y viento.
   - Calcula la media de precipitación acumulada.
   - Devuelve 10 registros: cinco zonas por dos días.

4. **Rango histórico móvil**
   - `historical_date_range()` calcula desde el mismo día hace dos años hasta
     ayer.
   - En la fecha de ejecución actual, el rango es 22/12/2024 a 21/12/2026.

5. **Datos históricos**
   - `fetch_historical_records()` consulta `archive-api.open-meteo.com`.
   - Solicita los datos diarios de los 52 territorios.
   - Agrupa y promedia por fecha y zona.
   - Devuelve 3.650 registros para 730 días y cinco zonas.

6. **Configuración territorial**
   - Las tres consultas aceptan una lista `territories`.
   - Así, una provincia movida a otra zona cambia la agregación sin modificar
     las coordenadas de la API.

### `src/climegreen/territories.py`

**Tipo:** creado.

Define el catálogo geográfico:

- 52 territorios: 50 provincias, Ceuta y Melilla.
- Coordenadas de cada territorio.
- Zona inicial de cada territorio.
- Lista `TERRITORY_NAMES`.
- Clase `Territory`.

También implementa persistencia de configuración:

- `load_zone_assignments()` carga el JSON guardado.
- `save_zone_assignments()` guarda el JSON de forma atómica.
- `get_configured_territories()` devuelve las coordenadas originales con las
  zonas guardadas.
- `TerritoryConfigurationError` identifica errores de configuración.
- La configuración inválida o incompleta se rechaza.

### `src/climegreen/web.py`

**Tipo:** modificado.

Es el archivo central de integración web.

#### Mediciones

- Consulta Open-Meteo para los días 20/12/2026 y 21/12/2026.
- Combina datos API y manuales:
  - API tiene prioridad para fecha/zona coincidente.
  - El dato manual se conserva si la API no tiene ese registro.
- Se muestran 8 filas por página.
- Los errores de introducción aparecen en diálogo emergente.
- Las alertas de registro guardado aparecen en diálogo emergente naranja.
- Los mensajes de éxito permanecen en línea.
- Las consultas usan la asignación territorial persistida.

#### Estadísticas

- Consulta el rango histórico móvil de dos años.
- Usa la misma combinación API/manual que Mediciones.
- Recalcula diario, semanal, mensual y anual.
- Aplica filtros de zona.
- Usa los datos combinados también en la exportación CSV.
- Muestra un aviso si Open-Meteo devuelve error, manteniendo datos manuales.

#### Previsión

- Añade la ruta `/prevision`.
- Consulta datos actuales de Open-Meteo.
- Permite filtrar por zona y territorio.
- Usa la configuración territorial persistida.

#### Configuración

- Añade la ruta `/configuracion`.
- Recibe el territorio y la zona destino mediante POST.
- Valida territorio y zona.
- Guarda la asignación de forma persistente.
- Devuelve mensajes de éxito o error.

#### Construcción de aplicación

- `create_app()` acepta rutas alternativas de JSON y configuración, útil para
  pruebas aisladas.
- La aplicación mantiene `app.config["TERRITORY_CONFIG_PATH"]`.

### `src/climegreen/templates/index.html`

**Tipo:** modificado.

- Añade enlace a Previsión y Configuración.
- Añade aviso de error de API.
- Convierte errores de entrada en `<dialog>`.
- Convierte alertas de registro guardado en `<dialog>` naranja.
- Mantiene mensajes de éxito en el panel.
- Actualiza el comentario de resumen a 8 registros por página.

### `src/climegreen/templates/statistics.html`

**Tipo:** modificado.

- Añade enlaces a Previsión y Configuración.
- Muestra el aviso de error de datos históricos.
- Conserva los cálculos, filtros y exportación existentes.

### `src/climegreen/templates/forecast.html`

**Tipo:** creado.

Página de previsión actual:

- Tabla de 52 territorios.
- Campos de temperatura, sensación, humedad, precipitación, lluvia y viento.
- Estado meteorológico en español.
- Filtro por zona.
- Filtro por territorio.
- Navegación a las demás pestañas.

### `src/climegreen/templates/configuration.html`

**Tipo:** creado.

Página de configuración:

- Cinco cajas, una por zona.
- Cada caja contiene los territorios asignados.
- Cada territorio tiene selector de zona y botón Mover.
- Muestra el número de territorios por zona.
- Presenta mensajes de éxito o error.

### `src/climegreen/static/styles.css`

**Tipo:** modificado.

Se añadieron estilos para:

- Diálogos de error y alerta.
- Fondo oscurecido del diálogo.
- Colores rojo/naranja según tipo.
- Página de previsión.
- Tabla de previsión.
- Página de configuración.
- Cuadrícula de cinco cajas.
- Controles de movimiento de territorio.
- Diseño responsive con tres columnas y una columna en móviles.

### `tests/test_forecast.py`

**Tipo:** creado.

Cubre:

- Mapeo de los 52 territorios.
- Consulta de previsión actual.
- Agregación de mediciones de dos días.
- Rango histórico móvil.
- Consulta histórica de Archive.
- Persistencia de asignaciones territoriales.
- Cambio de Madrid a Norte.

### `tests/test_web_forecast.py`

**Tipo:** creado.

Cubre:

- Filtros de previsión.
- Datos API en Mediciones.
- Paginación de 8 filas.
- Ventana emergente de errores.
- Ventana emergente de alertas.
- Prioridad API sobre datos manuales.
- Conservación de manuales sin equivalente API.
- Cálculos históricos con datos API/manuales.
- Persistencia y uso de una nueva zona territorial.

### `README.md`

**Tipo:** modificado.

Documenta:

- Página de previsión.
- Datos de mediciones de 20/12/2026 y 21/12/2026.
- Estadísticas de los últimos dos años.
- Configuración global de zonas.
- Uso de datos manuales como respaldo.

### `DOCUMENTACION_FEATURE_EVOLUCION.md`

**Tipo:** creado por este documento.

Es la referencia detallada de la rama:

- Distingue cambios heredados desde `features`.
- Enumera commits añadidos.
- Describe cada archivo creado o modificado.
- Explica el flujo de datos de Mediciones, Estadísticas y Configuración.
- Registra las validaciones realizadas.
- Incluye la limitación de cuota de Open-Meteo.

## Reglas de datos resultantes

### Mediciones

1. Se consulta Open-Meteo para 20/12/2026 y 21/12/2026.
2. Se cargan los registros manuales.
3. Si fecha/zona coincide, gana el dato API.
4. Si no existe dato API, se conserva el dato manual.
5. Se muestran 8 registros por página.

### Estadísticas

1. Se consulta Open-Meteo Archive para el rango móvil de dos años.
2. Se cargan los registros manuales.
3. Si fecha/zona coincide, gana el dato API.
4. Si no existe dato API, se conserva el dato manual.
5. `calculate_averages()` realiza los cálculos diario, semanal, mensual y anual.
6. La exportación usa exactamente la misma combinación.

### Configuración de zonas

1. Se carga el archivo `territory_zones.json`.
2. Si no existe, se usan las asignaciones iniciales.
3. Al mover un territorio, se guarda el JSON completo.
4. Las próximas consultas de API usan esa asignación.
5. Las consultas se recalculan por zona sin cambiar las coordenadas.

## Validación realizada

- Suite completa: **55 pruebas aprobadas**.
- Compilación Python de los módulos modificados.
- Verificación de página Configuración:
  - 5 cajas de zona.
  - 52 controles de territorio.
- Verificación de página Mediciones:
  - 8 filas visibles por página.
- Verificación de página Estadísticas:
  - Respuesta HTTP 200.
  - Periodo más reciente visible.
- Verificación de consulta histórica real:
  - 3.650 registros generados.
  - 730 días × 5 zonas.

## Nota sobre la cuota de Open-Meteo

La API Archive puede responder HTTP 429 cuando se excede el límite horario.
En ese caso la aplicación muestra el aviso de datos históricos no obtenidos y
continúa con los datos manuales disponibles. Esto es una limitación del
proveedor, no un error de configuración de ClimeGreen.
