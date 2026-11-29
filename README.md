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
- **Data:** datos de prueba.
- **connect.py:** conecta con las tres bases de datos.
- **populate.py:** crea los datos de prueba con Faker y los guarda en las bases de datos.
- **main.py:** menú con las 24 consultas del proyecto.
- **requirements.txt:** lista de librerías que hay que instalar.

## Cómo correrlo
1. Prender los contenedores de Docker de las bases de datos.
2. Instalar las librerías con el comando `pip install -r requirements.txt`.
3. Correr `python populate.py` para llenar las bases de datos con datos de prueba.
4. Correr `python main.py` para abrir el menú y hacer las consultas.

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

Los datos de prueba los genera Faker. Siempre salen los mismos datos, así que las pruebas se pueden repetir. Hay un usuario de ejemplo con datos para las 8 consultas, y el menú lo usa por defecto. Con la opción u del menú se puede cambiar de usuario.
