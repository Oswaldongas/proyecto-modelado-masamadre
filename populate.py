# ==========================================
# SCRIPT DE POBLACIÓN DE DATOS
# ==========================================
# Uso:
#   python populate.py                    -> puebla las tres bases
#   python populate.py mongo              -> solo MongoDB
#   python populate.py cassandra dgraph   -> solo esas dos
# Si una base no tiene conexión, se avisa y se sigue con las demás.

# 1. DATOS BASE COMPARTIDOS (Data/base_data.py)
# - 60 usuarios (USERS) con user_id fijo, nombre, email y budget_category. El primero es el usuario demo.
# - 12 destinos (DESTINATIONS) con id DEST-XXX, categoría, coordenadas, tags, aeropuerto y precio base.
# - TODAY: fecha de referencia del proyecto (2026-11-29).
# Las tres bases usan estos mismos usuarios y destinos, para hacer las 24 consultas con un solo usuario.

# 2. POBLADO DE MONGODB (Catálogos y Transacciones Activas)  -> implementado en Mongo/model.py (bulk_insert)
# - Conectar a MongoDB (connect.py), crear las 4 colecciones y los 7 índices (init_mongo)
#   y vaciarlas (reset_data) para no duplicar datos.
# - Colección 'destinations': 12 documentos a partir de DESTINATIONS (con palabras clave en la descripción).
# - Colección 'hotels': ~100 hoteles en las 12 ciudades, con nombre único.
# - Colección 'flights': ~300 vuelos de ida y vuelta entre ciudades, con y sin escalas (jun-2026 a jun-2027).
# - Colección 'reservations': 500 reservaciones de los USERS, con customer_info, vuelos y hospedaje embebidos.
# - Los datos salen de random.Random y una instancia propia de Faker con semilla fija (iguales en cada corrida,
#   salvo los ObjectId). El usuario demo y algunos escenarios tienen datos garantizados para las 8 consultas.

# 3. POBLADO DE CASSANDRA (Registro Histórico)  -> implementado en Cassandra/model.py (bulk_insert)
# - Conectar al cluster local de Cassandra (connect.py), crear el keyspace y las 6 tablas (init_cassandra)
#   y vaciarlas (reset_data) para no mezclar datos de corridas anteriores.
# - Generar con Faker (semilla fija) ~1,300 reservaciones (jun-2025 a oct-2026) y ~2,900 búsquedas
#   de 60 usuarios. El usuario demo tiene datos garantizados para las 8 consultas.
# - Cada reservación se inserta en reservations_by_user y reservations_by_destination;
#   si está Completada también en completed_trips_by_user y si está Cancelada en cancellations_by_user.
# - Cada búsqueda se inserta en searches_by_user y searches_by_destination.
# - Las inserciones usan sentencias preparadas y batches de 10 filas.

# 4. POBLADO DE DGRAPH (Motor de Recomendaciones)  -> pendiente (fase 2)
# - Nodos Usuario a partir de USERS (user_id como texto y budget_category).
# - Nodos Destino a partir de DESTINATIONS (categoría, coordenadas) y nodos Interés a partir de sus tags.
# - Aristas aleatorias como 'VISITED' o 'FRIENDS_WITH' para asegurar conexiones de 2do y 3er grado.

import sys

from connect import get_cassandra_session, get_mongo_database, get_dgraph_client
from Cassandra import model as cassandra_model
from Mongo import model as mongo_model
from Dgraph import model_dgraph as dgraph_model


def populate_mongo():
    db = get_mongo_database()
    if db is None:
        print("[MongoDB] No se pudo conectar. ¿Está prendido el contenedor?")
        return
    mongo_model.init_mongo(db) #Creo colecciones e indices
    mongo_model.reset_data(db) #Vacio las colecciobnes
    mongo_model.bulk_insert(db) #Genera e inserta los datos de prueba
    print("[MongoDB] Poblada.")


def populate_cassandra():
    session = get_cassandra_session()
    if session is None:
        print("[Cassandra] No se pudo conectar. ¿Está prendido el contenedor?")
        return
    cassandra_model.init_cassandra(session)
    cassandra_model.reset_data(session)
    cassandra_model.bulk_insert(session)
    print("[Cassandra] Poblada.")


def populate_dgraph():
    # Fase 2: conectar con get_dgraph_client(), crear el esquema y los nodos Usuario, Destino e Interés
    client = get_dgraph_client()
    if client is None:
        print("[Dgraph] No se pudo conectar. ¿Está prendido el contenedor?")
        return
    dgraph_model.init_dgraph(client)
    dgraph_model.reset_data(client)
    dgraph_model.bulk_insert(client)
    print("[Dgraph] Poblada.")


# Siempre se pueblan en este orden, sin importar el orden de los argumentos
POPULATORS = {
    "mongo": populate_mongo,
    "cassandra": populate_cassandra,
    "dgraph": populate_dgraph,
}


def main(args):
    selected = [a.lower() for a in args] or list(POPULATORS) #Si no hay argumentos, se pueblan todas las bases
    unknown = [a for a in selected if a not in POPULATORS] #Si hay argumentos desconocidos, los guardo para avisar al usuario
    if unknown:
        print(f"Base(s) no reconocida(s): {', '.join(unknown)}")
        print(f"Uso: python populate.py [{' | '.join(POPULATORS)}] ...")
        sys.exit(1)

    for name, populate in POPULATORS.items(): # Recorro las bases en el orden de POPULATORS 
        if name not in selected:
            continue
        print(f"\n=== Poblando {name} ===")
        # Si hay error al poblar una base, se sigue con las demás
        try:
            populate()
        except Exception as e:
            print(f"[{name}] Error al poblar, se sigue con las demás: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
