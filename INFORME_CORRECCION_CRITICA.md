# Informe de corrección crítica

## Objetivo

Este informe resume las correcciones críticas aplicadas para cumplir el Proyecto II sin implementar todavía Comparativa ni Scheduler.

La intención es dejar preparada la estructura para:

- Comparativa futura mediante `record_identity`;
- Scheduler futuro mediante `update_interval_minutes`;
- caché/histórico consistente;
- múltiples lecturas API del mismo día.

---

## Correcciones aplicadas

### 1. `/prevision` lee caché en carga normal

Antes:

```text
GET /prevision
    -> fetch_current_forecasts()
    -> Open-Meteo
```

Ahora:

```text
GET /prevision
    -> leer JSON/Appwrite
    -> mostrar registros API persistidos
```

La API live solo se solicita al ejecutar la ingesta automática.

Después de una ingesta:

```text
POST /ingesta-automatica
    -> API
    -> persistir
    -> redirigir /prevision
    -> leer caché
```

Esto evita que recargar `/prevision` vuelva a consumir Open-Meteo.

### 2. `record_key` incluye `observed_at` para API

La identidad API ahora puede ser:

```text
fecha|zona|region|open-meteo|observed_at
```

Ejemplo:

```text
2026-12-24|centro|madrid|open-meteo|2026-12-24t01-15
```

La identidad manual sigue:

```text
fecha|zona|region|manual
```

Por tanto:

- varias lecturas API del mismo día se conservan;
- manuales siguen deduplicándose por fecha/zona/región/fuente;
- una lectura API distinta por hora no reemplaza la anterior.

### 3. Upsert conserva lecturas API distintas

`upsert_record()` usa `record_identity`.

Si la identidad API cambia por `observed_at`, se inserta una nueva lectura.

Si la identidad coincide:

- registro idéntico -> sin cambios;
- registro distinto -> reemplazo.

### 4. Migración legacy sin cambiar linaje

`load_data()` y `save_data()` recalculan `record_key`.

Los registros antiguos:

- sin `source` siguen sin fuente;
- la pantalla los interpreta como `Manual*`;
- `record_identity` usa `"manual"` por defecto;
- región ausente no se añade artificialmente a la clave.

Esto conserva el linaje antiguo sin inventar una región.

### 5. Caché ante límite 429

El cliente:

- detecta 429;
- registra razón;
- registra `Retry-After`;
- no reintenta el límite diario.

La UI de ingesta:

- usa caché;
- muestra aviso amarillo;
- no vuelve a consultar API al redirigir.

### 6. Contratos preparados para futuro

Comparativa:

- `record_identity()` es la clave común;
- manual/API pueden coexistir;
- región/fuente están separadas.

Scheduler:

- `config.json` contiene `update_interval_minutes`;
- `ingest_current_weather()` puede llamarse desde una tarea programada;
- no hay scheduler activo todavía.

---

## Inconsistencias todavía existentes

### 1. Comparativa no existe

No hay vista que compare:

- manual;
- API;
- discrepancias por variable.

La estructura está preparada mediante `record_identity`, pero falta implementar la vista.

### 2. Scheduler no existe

`update_interval_minutes` existe, pero no controla ninguna tarea.

Falta elegir:

- APScheduler;
- schedule;
- inicio/parada;
- registro de ejecución.

### 3. `/prevision` normal usa caché, pero no live

La página normal ya no consulta Open-Meteo.

La actualización live solo ocurre mediante botón Ingesta.

Esto es correcto para caché, pero la página ya no muestra previsión live sin ejecutar ingesta.

### 4. Histórico 90 días solo consola

`ingest_historical_weather()` existe.

No existe botón web.

El JSON vacío no se rellena automáticamente.

### 5. API por ciudad

La ingesta trabaja por 52 territorios/provincias.

`get_weather_for_location()` existe, pero no se usa.

El requisito de API por ciudad sigue pendiente.

### 6. Registros antiguos sin región/fuente

La pantalla usa:

- región = zona si falta;
- fuente = Manual* si falta.

La identidad legacy no añade región artificial.

Esto evita inventar datos, pero puede permitir coexistencia entre:

- antiguo sin región;
- nuevo manual con región zona.

La migración definitiva debería decidir una política.

### 7. Configuración

`config.json` contiene:

- zones;
- thresholds;
- update_interval_minutes.

Actualmente:

- thresholds no controla alertas;
- zones no controla ingesta;
- interval no controla scheduler.

### 8. 401/403/404

El cliente controla 429 y 503.

401/403/404 se tratan genéricamente.

Falta mensaje específico por tipo de error.

### 9. Appwrite

`record_key`, `region`, `source` y `observed_at` deben existir en el schema.

No se observa migración automática de columnas.

### 10. Logs eliminados

Los logs actuales fueron eliminados.

La configuración sigue escribiendo en `logs/climegreen.log`.

La próxima ejecución generará logs nuevos.

---

## Estado crítico actual

Cumple:

- caché normal en `/prevision`;
- ingesta actual instantánea;
- fallback caché ante 429;
- identidad temporal API;
- manual/API coexisten;
- registro legacy sin inventar región;
- logging HTTP;
- tests mocks.

Pendiente:

- Comparativa;
- Scheduler;
- API por ciudad;
- configuración de umbral/zona/intervalo;
- migración definitiva de antiguos;
- mensajes HTTP específicos;
- schema Appwrite;
- botón web ingesta histórica.
