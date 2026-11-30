# Plataforma de Reservaciones de Viajes - Masa Madre

## Integrantes
- Oswaldo Oseguera Sandoval - 758479
- André Rodrigo Álvarez Flores - 757821
- Neguib Zayed Beltran Zuno - 755217

## De qué trata
Es una plataforma para buscar, reservar y recibir recomendaciones de viajes, ya sea en vuelos u hoteles. Cada base de datos se encarga de una parte:

- **MongoDB:** guarda los catálogos de vuelos, hoteles y destinos, y las reservaciones.
- **Cassandra:** guarda el historial de reservaciones y búsquedas de cada usuario.
- **Dgraph:** guarda las conexiones entre usuarios y destinos para hacer recomendaciones.

## Qué hay en el repositorio
- **Cassandra, Mongo y Dgraph:** una carpeta por cada base de datos. En Mongo y Cassandra el código está en model.py.
- **Data:** datos base que comparten las tres bases (ver abajo).
- **connect.py:** conecta con las tres bases de datos.
- **populate.py:** crea los datos de prueba con Faker y los guarda en las bases de datos.
- **main.py:** menú con las 24 consultas del proyecto.
- **requirements.txt:** lista de librerías que hay que instalar.

## Cómo correrlo
1. Prender los contenedores de Docker de las bases de datos.
2. Instalar las librerías con el comando `pip install -r requirements.txt`.
3. Correr `python populate.py` para llenar las bases de datos con datos de prueba.
4. Correr `python main.py` para abrir el menú y hacer las consultas.

`populate.py` también puede llenar solo algunas bases:

```
python populate.py                    # las tres
python populate.py mongo              # solo MongoDB
python populate.py cassandra dgraph   # solo esas dos
```

Si una base no tiene conexión, avisa y sigue con las demás. Cassandra se vacía antes de llenarse, así que se puede correr varias veces sin duplicar datos.

## Datos compartidos (Data/base_data.py)
Para hacer las 24 consultas con un mismo usuario, las tres bases usan los mismos usuarios y destinos. Están en `Data/base_data.py`:

- **USERS:** 60 usuarios con `user_id` (UUID), nombre, email y categoría de presupuesto (`mochilero`, `intermedio` o `lujo`). Los `user_id` son fijos (`a1b2c3d4-0000-4000-8000-000000000001` a `...000000000060`). El primero es el usuario demo (`DEMO_USER_ID`), y los primeros 5 tienen nombres escritos a mano para usarlos en el video.
- **DESTINATIONS:** las 12 ciudades con id (`DEST-CUN`, `DEST-GDL`, ...), categoría, coordenadas, etiquetas, aeropuerto, título, descripción y precio base. Cancún, Playa del Carmen y Tulum son de playa y están a menos de 100 km entre vecinos; Querétaro y San Miguel de Allende son culturales y están a unos 52 km.
- **CITY_NAMES** y **TODAY** (2026-11-29): los nombres de las ciudades y la fecha de referencia.

Los datos salen iguales en cada ejecución. Los nombres de los usuarios 6 a 60 los genera Faker con su propia semilla, por eso la versión de Faker está fija en `requirements.txt`. Cada base genera aparte los datos que solo usa ella, como los hoteles en Mongo o el historial en Cassandra.

## MongoDB
Para prender MongoDB con Docker:

```
docker run -d --name mongodb -p 27017:27017 mongo:latest
```

MongoDB guarda los catálogos y las reservaciones en la base `viajes_masamadre`, con 4 colecciones:

- **destinations:** los 12 destinos (título, descripción, precio base y su `destination_id` de `base_data`).
- **hotels:** unos 100 hoteles en las 12 ciudades, con rating, precio por noche y amenidades.
- **flights:** unos 300 vuelos entre las ciudades, con y sin escalas.
- **reservations:** 500 reservaciones. Cada una guarda dentro los datos del cliente, una copia de sus vuelos (1 o 2), el hospedaje, el desglose del precio y el estado del pago (`Pagado`, `Pendiente` o `Cancelado`).

Hay 7 índices, uno o dos por consulta: el de texto en `destinations` (en español, para que "playas" encuentre "playa"), uno en `flights`, dos en `hotels` y tres en `reservations`. Las 8 consultas usan `aggregate`.

Los datos de prueba salen siempre iguales (menos los `ObjectId`) y cada consulta tiene datos garantizados con los valores por defecto del menú. En el menú, la opción **e** corre `explain()` de los requerimientos 2, 3, 5, 7 y 8, con índice y sin índice (`$natural`), para comparar cuántas llaves y documentos revisa cada una.

## Cassandra
Para prender Cassandra con Docker:

```
docker run -d --name cassandra -p 9042:9042 cassandra:latest
```

Cassandra guarda cada dato en varias tablas, una por cada consulta que necesitamos. Así cada consulta lee una sola tabla y es rápida. Las tablas son:

- **reservations_by_user:** reservaciones de cada usuario.
- **searches_by_user:** búsquedas de cada usuario.
- **reservations_by_destination:** reservaciones por destino y mes.
- **searches_by_destination:** búsquedas hacia cada destino.
- **completed_trips_by_user:** viajes ya terminados de cada usuario.
- **cancellations_by_user:** reservaciones canceladas de cada usuario.

Las reservaciones y búsquedas las genera Faker para los 60 usuarios compartidos. Siempre salen los mismos datos, así que las pruebas se pueden repetir. Hay un usuario de ejemplo con datos para las 8 consultas, y el menú lo usa por defecto. Con la opción u del menú se puede cambiar de usuario.
