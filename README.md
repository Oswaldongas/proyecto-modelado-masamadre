# Plataforma de Reservaciones de Viajes - Masa Madre

Proyecto final de Bases de Datos No Relacionales (ITESO). Aplicación de consola en Python que integra **MongoDB**, **Cassandra** y **Dgraph**, cada una con su propio modelo de datos y 8 consultas (24 en total).

## Integrantes
- Oswaldo Oseguera Sandoval - 758479
- André Rodrigo Álvarez Flores - 757821
- Neguib Zayed Beltran Zuno - 755217

## De qué trata
Es una plataforma para buscar, reservar y recibir recomendaciones de viajes, ya sea en vuelos u hoteles. Cada base de datos se encarga de la parte que mejor resuelve:

- **MongoDB:** catálogos de destinos, hoteles y vuelos, y las reservaciones activas. Una reservación es un documento anidado que se lee completo en una sola operación.
- **Cassandra:** historial de reservaciones y búsquedas de cada usuario. Una tabla por patrón de consulta, para leer siempre una sola partición.
- **Dgraph:** red de usuarios, destinos, publicaciones e intereses, para hacer recomendaciones recorriendo relaciones de varios saltos.

## Arquitectura

```
          populate.py                 main.py
   (carga datos de prueba)      (menú con las 24 consultas)
               │                         │
               └────────────┬────────────┘
                            │ 1. pide la conexión
                            ▼
                       connect.py ──────── ping: regresa None si la base no responde
                            │ 2. entrega db / session / client
                            ▼
    ┌───────────────────┬─────────────────────┬─────────────────────────┐
    │  Mongo/model.py   │  Cassandra/model.py │  Dgraph/model_dgraph.py │  ◄── Data/base_data.py
    │  índices,         │  tablas,            │  esquema,               │      (usuarios y destinos
    │  poblado,         │  poblado,           │  poblado,               │       compartidos)
    │  8 pipelines      │  8 consultas CQL    │  8 consultas DQL        │
    └─────────┬─────────┴──────────┬──────────┴────────────┬────────────┘
              ▼ pymongo            ▼ cassandra-driver      ▼ pydgraph
       MongoDB :27017        Cassandra :9042           Dgraph :9080
                       (un contenedor de Docker por base)
```

- **`populate.py`** crea la estructura de cada base, la vacía y genera los datos de prueba.
- **`main.py`** muestra el menú. Al elegir una opción, obtiene la conexión (se crea una sola vez y se reutiliza), pide los parámetros y llama a la consulta del módulo de esa base.
- **`connect.py`** tiene una función de conexión por base. Si una base no está prendida, regresa `None` y la aplicación sigue funcionando con las demás.
- Cada **módulo de base** contiene todo lo suyo: estructura, generación de datos y consultas. Así se identifica fácilmente a qué base pertenece cada consulta.

## Organización del repositorio

```
proyecto-modelado-masamadre/
├── Mongo/
│   └── model.py            # colecciones, 7 índices, poblado, 8 pipelines y explain()
├── Cassandra/
│   └── model.py            # keyspace, tablas, poblado y consultas CQL
├── Dgraph/
│   └── model_dgraph.py     # esquema DQL, poblado y 8 consultas
├── Data/
│   └── base_data.py        # usuarios, destinos, usuario demo y fecha de referencia compartidos
├── connect.py              # conexiones a las tres bases
├── populate.py             # carga de datos de prueba
├── main.py                 # menú con las 24 consultas
└── requirements.txt        # dependencias de Python
```

## Requisitos
- Python 3.12 o más reciente (por eso se incluye `pyasyncore`, que necesita el driver de Cassandra).
- Docker.

## Cómo correrlo

**1. Prender las bases de datos con Docker:**

```bash
docker run -d --name mongodb -p 27017:27017 mongo:latest
docker run -d --name cassandra -p 9042:9042 cassandra:latest
docker run -d --name dgraph -p 8080:8080 -p 9080:9080 dgraph/standalone:latest
```

Cassandra tarda alrededor de un minuto en aceptar conexiones después de prenderse. Si ya creaste los contenedores antes, basta con `docker start mongodb cassandra dgraph`.

**2. Crear un entorno virtual e instalar las dependencias:**

```bash
python -m venv venv
source venv/bin/activate        # en Windows: venv\Scripts\activate
pip install -r requirements.txt
```

La versión de Faker está fija en `requirements.txt` para que todos generen exactamente los mismos datos.

**3. Llenar las bases con datos de prueba:**

```bash
python populate.py                    # las tres
python populate.py mongo              # solo MongoDB
python populate.py cassandra dgraph   # solo esas dos
```

Cada base se vacía antes de llenarse, así que se puede correr varias veces sin duplicar datos. Si una base no tiene conexión, avisa y sigue con las demás.

**4. Abrir el menú de consultas:**

```bash
python main.py
```

Cada opción pide sus parámetros con un valor por defecto (Enter = valor por defecto). Con los valores por defecto, todas las consultas tienen datos garantizados.

## Las 24 consultas

| Opción | Base | Consulta |
|---|---|---|
| 1 | MongoDB | Itinerario completo de una reservación |
| 2 | MongoDB | Vuelos directos entre dos ciudades en un día |
| 3 | MongoDB | Hoteles de una ciudad con rating ≥ 4, del más barato al más caro |
| 4 | MongoDB | Hoteles que tienen todas las amenidades pedidas |
| 5 | MongoDB | Reservaciones activas (pagadas y futuras) de un usuario |
| 6 | MongoDB | Búsqueda de destinos por palabra clave |
| 7 | MongoDB | Ingresos por destino en un mes (agregación) |
| 8 | MongoDB | Top 5 de hoteles más reservados con promedio de noches (agregación) |
| e | MongoDB | Análisis con `explain()` de las consultas 2, 3, 5, 7 y 8, con índice y sin índice |
| 9 | Cassandra | Últimas reservaciones de un usuario |
| 10 | Cassandra | Reservaciones de un usuario en un rango de fechas |
| 11 | Cassandra | Búsquedas recientes de un usuario |
| 12 | Cassandra | Búsquedas de un usuario en un día |
| 13 | Cassandra | Reservaciones por destino y mes |
| 14 | Cassandra | Búsquedas recientes hacia un destino |
| 15 | Cassandra | Últimos viajes completados de un usuario |
| 16 | Cassandra | Reservaciones canceladas de un usuario |
| u | Cassandra | Cambiar el usuario con el que se consulta Cassandra |
| 17 | Dgraph | Recomendaciones de viajes por intereses en común |
| 18 | Dgraph | Influenciadores de viaje en la red extendida |
| 19 | Dgraph | Conexiones de rutas y escalas populares |
| 20 | Dgraph | Amigos y compañeros de viaje en común |
| 21 | Dgraph | Destinos cercanos por categoría de entorno |
| 22 | Dgraph | Camino de conexión más corto entre dos viajeros |
| 23 | Dgraph | Destinos en tendencia en el círculo social directo e indirecto |
| 24 | Dgraph | Comunidades de viaje por estilo y presupuesto |

Las consultas se prueban con el **usuario demo**, Valeria Ramírez Ortega (`a1b2c3d4-0000-4000-8000-000000000001`), que es el usuario por defecto del menú.

## Datos compartidos (Data/base_data.py)
Para hacer las 24 consultas con un mismo usuario, los usuarios y destinos base están centralizados en `Data/base_data.py`. MongoDB y Dgraph usan los 60 usuarios de este módulo; Cassandra usa los mismos 5 primeros `user_id` (incluido el usuario demo) y genera aparte el resto de sus usuarios. Así, el usuario demo es el mismo en las tres bases:

- **USERS:** 60 usuarios con `user_id` (UUID), nombre, email y categoría de presupuesto (`mochilero`, `intermedio` o `lujo`). Los `user_id` son fijos (`a1b2c3d4-0000-4000-8000-000000000001` a `...000000000060`). El primero es el usuario demo (`DEMO_USER_ID`), y los primeros 5 tienen nombres fijos.
- **DESTINATIONS:** las 12 ciudades con id (`DEST-CUN`, `DEST-GDL`, ...), país, categoría, coordenadas, etiquetas, aeropuerto, título, descripción y precio base. Cancún, Playa del Carmen y Tulum son de playa y están a menos de 100 km entre vecinos; Querétaro y San Miguel de Allende son culturales y están a unos 52 km.
- **CITY_NAMES** y **TODAY** (2026-11-29): los nombres de las ciudades y la fecha de referencia, para que los resultados no dependan del día en que se ejecuten.

Los datos salen iguales en cada ejecución y en cualquier máquina. Los nombres de los usuarios 6 a 60 los genera Faker con su propia semilla. Cada base genera aparte los datos que solo usa ella, como los hoteles en Mongo o el historial en Cassandra.

## MongoDB
Guarda los catálogos y las reservaciones en la base `viajes_masamadre`, con 4 colecciones:

- **destinations:** los 12 destinos (título, descripción, precio base y su `destination_id` de `base_data`).
- **hotels:** 104 hoteles en las 12 ciudades, con rating, precio por noche y amenidades.
- **flights:** 296 vuelos entre las ciudades, con y sin escalas.
- **reservations:** 500 reservaciones. Cada una guarda dentro los datos del cliente, una copia de sus vuelos (1 o 2) con la referencia `flight_id`, el hospedaje con la referencia `hotel_id`, el desglose del precio y el estado del pago (`Pagado`, `Pendiente` o `Cancelado`).

Hay 7 índices, uno o dos por consulta: el de texto en `destinations` (en español, para que "playas" encuentre "playa"), uno en `flights`, dos en `hotels` y tres en `reservations`. Las 8 consultas usan `aggregate`. Las ciudades y amenidades que escribe el usuario se aceptan sin importar mayúsculas ni acentos.

Los datos de prueba salen siempre iguales (menos los `ObjectId`) y cada consulta tiene datos garantizados con los valores por defecto del menú. La opción **e** corre `explain()` de los requerimientos 2, 3, 5, 7 y 8, con índice y sin índice (`$natural`), para comparar cuántas llaves y documentos revisa cada una.

## Cassandra
Guarda el historial en el keyspace `viajes_masamadre`. Cada dato se escribe en varias tablas, una por cada consulta que se necesita, para que cada consulta lea una sola partición sin `ALLOW FILTERING`. Las 6 tablas:

| Tabla | Partition key | Clustering key | Opciones |
|---|---|---|---|
| `reservations_by_user` | `user_id` | `reservation_date DESC, reservation_id` | 9, 10 |
| `searches_by_user` | `user_id` | `search_timestamp DESC, search_id` | 11, 12 |
| `reservations_by_destination` | `(destination_city, month)` | `reservation_date, reservation_id` | 13 |
| `searches_by_destination` | `destination` | `search_timestamp DESC, user_id` | 14 |
| `completed_trips_by_user` | `user_id` | `trip_end_date DESC, reservation_id` | 15 |
| `cancellations_by_user` | `user_id` | `cancellation_date DESC, reservation_id` | 16 |

Cada reservación se guarda en `reservations_by_user` y en `reservations_by_destination`, y además en `completed_trips_by_user` si está completada o en `cancellations_by_user` si está cancelada. Cada búsqueda se guarda en `searches_by_user` y en `searches_by_destination`.

Los datos de prueba los genera Faker con semilla fija, así que salen iguales en cada corrida. Los 5 primeros usuarios tienen los mismos `user_id` que en `Data/base_data.py` (el primero es el usuario demo) y los otros 55 se generan en el propio módulo. Las inserciones usan sentencias preparadas y lotes de 10 filas. El usuario demo tiene datos garantizados para las 8 consultas, y con la opción `u` del menú se puede cambiar de usuario.

## Dgraph
Guarda la información como un grafo con 4 tipos de nodo (`Usuario`, `Destino`, `Publicacion` e `Interes`) conectados por relaciones como `SIGUE_A`, `VIAJO_CON`, `VISITO`, `INTERESADO_EN`, `TIENE_TAG`, `CERCANO_A` y `CONECTA_CON`. Algunas relaciones tienen propiedades (*facets*), como `distancia_km` en `CERCANO_A` o `rating` en `CONECTA_CON`, y todas se declaran con `@reverse` para recorrerlas en ambos sentidos. Así las recomendaciones y rutas se resuelven recorriendo conexiones, sin cruces pesados.

El esquema tiene índices `hash` en los identificadores, `exact` en categorías y nombres, `term` en los nombres para buscar por palabras e `int`/`float` en los campos numéricos. Las 8 consultas (opciones 17 a 24) están implementadas en `Dgraph/model_dgraph.py`.