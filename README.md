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
- **Cassandra, Mongo y Dgraph:** una carpeta por cada base de datos. En Cassandra el código está en model.py.
- **Data:** datos base que comparten las bases.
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

## Cassandra
Para prender Cassandra con Docker:

```
docker run -d --name cassandra -p 9042:9042 cassandra:latest
```

Cassandra guarda cada dato en varias tablas, una por cada consulta que necesitamos. Así cada consulta lee una sola tabla y es rápida. Por ahora están hechas estas tablas:

Falta hacer las otras 5 tablas y las otras 6 consultas de Cassandra.

## Mongo

## DGraph
Para prender Dgraph con Docker:
docker run -d --name dgraph -p 8080:8080 -p 9080:9080 dgraph/standalone:latest

Dgraph guarda la información en forma de grafo mediante nodos (`Usuario`, `Destino`, `Publicacion`, `Interes`) conectados por relaciones con propiedades (*facets*). Así las recomendaciones y rutas se resuelven recorriendo conexiones directamente sin hacer cruces pesados. Por ahora está hecho el esquema completo, el poblado de datos (`python populate.py dgraph`) y las primeras 5 consultas (opciones 17 a 21):

* Recomendaciones de viajes por intereses en común
* Identificación de influenciadores en la red extendida
* Conexiones de rutas y escalas populares
* Sugerencias de amigos y compañeros de viaje en común
* Destinos cercanos recomendados por categoría de entorno

Falta hacer las últimas 3 consultas de Dgraph (camino más corto entre dos viajeros, destinos en tendencia por círculo social y comunidades por estilo y presupuesto).

