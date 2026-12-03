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

# 2. POBLADO DE MONGODB (Catálogos y Transacciones Activas)  -> pendiente (fase 2)
# - Colección 'destinations': 12 documentos a partir de DESTINATIONS (con palabras clave en la descripción).
# - Colección 'hotels': ~100 hoteles en las 12 ciudades.
# - Colección 'flights': ~300 vuelos variando rutas, fechas y escalas (usando airport_code).
# - Colección 'reservations': ~500 reservaciones de los USERS, con customer_info, vuelos y hospedaje embebidos.

# 3. POBLADO DE CASSANDRA (Registro Histórico)  -> en proceso, implementado en Cassandra/model.py
# - Conectar al cluster local de Cassandra (connect.py), crear el keyspace y 3 tablas: reservations_by_user,
#   searches_by_user y reservations_by_destination (init_cassandra), y vaciarlas (reset_data).
# - Generar con Faker (semilla fija) reservaciones y búsquedas de unos 60 usuarios (bulk_insert).
# - Cada reservación se inserta en reservations_by_user y reservations_by_destination;
#   cada búsqueda en searches_by_user. Se usan sentencias preparadas y batches de 10 filas.
# - Pendiente: searches_by_destination, completed_trips_by_user y cancellations_by_user.

# 4. POBLADO DE DGRAPH (Motor de Recomendaciones)  -> pendiente (fase 2)
# - Nodos Usuario a partir de USERS (user_id como texto y budget_category).
# - Nodos Destino a partir de DESTINATIONS (categoría, coordenadas) y nodos Interés a partir de sus tags.
# - Aristas aleatorias como 'VISITED' o 'FRIENDS_WITH' para asegurar conexiones de 2do y 3er grado.

import sys

from connect import get_cassandra_session
from Cassandra import model as cassandra_model
from connect import get_cassandra_session, get_dgraph_client
from Dgraph import model_dgraph as dgraph_model

def populate_mongo():
    # Fase 2: conectar con get_mongo_database() y llenar destinations, hotels, flights y reservations
    print("[MongoDB] Pendiente: el poblado de Mongo se implementa en la fase 2.")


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
    selected = [a.lower() for a in args] or list(POPULATORS)
    unknown = [a for a in selected if a not in POPULATORS]
    if unknown:
        print(f"Base(s) no reconocida(s): {', '.join(unknown)}")
        print(f"Uso: python populate.py [{' | '.join(POPULATORS)}] ...")
        sys.exit(1)

    for name, populate in POPULATORS.items():
        if name not in selected:
            continue
        print(f"\n=== Poblando {name} ===")
        try:
            populate()
        except Exception as e:
            print(f"[{name}] Error al poblar, se sigue con las demás: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
