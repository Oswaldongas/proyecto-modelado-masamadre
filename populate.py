# ==========================================
# SCRIPT DE POBLACIÓN DE DATOS
# ==========================================

# 1. GENERACIÓN DE DATOS BASE (CARPETA /data)
# - Importar la librería 'Faker' de Python para generar datos ficticios.
# - Crear listas predefinidas de ciudades (ej. GDL, MTY, CDMX) y amenidades.
# - Generar un diccionario en memoria con 500 usuarios base usando Faker (nombres, emails).

# 2. POBLADO DE MONGODB (Catálogos y Transacciones Activas)
# - Conectar a la instancia de MongoDB local.
# - Colección 'hotels': Insertar 100 hoteles generados aleatoriamente con Faker.
# - Colección 'flights': Insertar 300 vuelos variando rutas, fechas y escalas.
# - Colección 'destinations': Insertar 50 destinos con palabras clave en la descripción.
# - Colección 'reservations': Generar 500 reservaciones futuras vinculando los usuarios falsos con los catálogos.

# 3. POBLADO DE CASSANDRA (Registro Histórico)  -> implementado en Cassandra/model.py (bulk_insert)
# - Conectar al cluster local de Cassandra (connect.py) y crear el keyspace y las 6 tablas (init_cassandra).
# - Generar con Faker (semilla fija) unos 60 usuarios con ~1,300 reservaciones (jun-2025 a oct-2026)
#   y ~2,900 búsquedas. Un usuario demo tiene datos garantizados para las 8 consultas.
# - Cada reservación se inserta en reservations_by_user y reservations_by_destination;
#   si está Completada también en completed_trips_by_user y si está Cancelada en cancellations_by_user.
# - Cada búsqueda se inserta en searches_by_user y searches_by_destination.
# - Las inserciones usan sentencias preparadas y batches de 10 filas.

# 4. POBLADO DE DGRAPH (Motor de Recomendaciones)
# - Conectar al cliente de Dgraph local.
# - Crear nodos basados en los 500 usuarios y los 50 destinos previamente generados.
# - Generar mutaciones para crear aristas (relaciones) aleatorias como 'VISITED' o 'FRIENDS_WITH' para asegurar conexiones de 2do y 3er grado.

from connect import get_cassandra_session
from Cassandra import model as cassandra_model


def populate_cassandra():
    session = get_cassandra_session()
    if session is None:
        print("No se pudo conectar a Cassandra. ¿Está prendido el contenedor?")
        return
    cassandra_model.init_cassandra(session)   #
    cassandra_model.bulk_insert(session)      
    print("Cassandra poblada.")


if __name__ == "__main__":
    populate_cassandra()
    # populate_mongo()    <- compañeros de Mongo
    # populate_dgraph()   <- compañeros de Dgraph
