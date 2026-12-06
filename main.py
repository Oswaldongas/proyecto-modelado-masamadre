from connect import get_cassandra_session, get_mongo_database, get_dgraph_client
from Cassandra import model as cassandra_model
from Mongo import model as mongo_model
from Dgraph import model_dgraph as dgraph_model


mongo_db = None
cassandra_session = None
cassandra_user_id = cassandra_model.DEMO_USER_ID

dgraph_client = None
dgraph_user_id = str(dgraph_model.DEMO_USER_ID)

def get_mongo():
    global mongo_db
    if mongo_db is None:
        mongo_db = get_mongo_database()
        if mongo_db is not None:
            mongo_model.init_mongo(mongo_db)
    return mongo_db


def run_mongo(opcion):
    """Opciones 1 a 8 del menú (requerimientos 1 a 8 de MongoDB) y 'e' (explain)."""
    db = get_mongo()
    if db is None:
        print("No hay conexión con MongoDB. ¿Está prendido el contenedor?\n")
        return

    if opcion == 1:
        user_id = mongo_model.ask_user_id()
        reservation_id = mongo_model.choose_reservation(db, user_id)
        if reservation_id is not None:
            mongo_model.get_itinerary(db, reservation_id)
    elif opcion == 2:
        origin = mongo_model.ask_city("Ciudad de origen", "Guadalajara")
        destination = mongo_model.ask_city("Ciudad de destino", "Monterrey")
        day = mongo_model.ask_date("Fecha de salida", "2026-12-15")
        mongo_model.get_direct_flights(db, origin, destination, day)
    elif opcion == 3:
        city = mongo_model.ask_city("Ciudad", "Cancún")
        mongo_model.get_hotels_by_rating(db, city)
    elif opcion == 4:
        city = mongo_model.ask_city("Ciudad", "Ciudad de México")
        amenities = mongo_model.ask_amenities(mongo_model.REQ4_AMENITIES)
        mongo_model.get_hotels_by_amenities(db, city, amenities)
    elif opcion == 5:
        user_id = mongo_model.ask_user_id()
        mongo_model.get_active_reservations(db, user_id)
    elif opcion == 6:
        keyword = mongo_model.ask_text("Palabra clave", "playa")
        mongo_model.search_destinations(db, keyword)
    elif opcion == 7:
        month_start = mongo_model.ask_month("2026-10")
        mongo_model.get_monthly_revenue(db, month_start)
    elif opcion == 8:
        country = mongo_model.ask_text("País", "México")
        mongo_model.get_top_hotels(db, country)
    elif opcion == "e":
        mongo_model.explain_queries(db)


def get_cassandra():
    global cassandra_session
    if cassandra_session is None:
        cassandra_session = get_cassandra_session()
        if cassandra_session is not None:
            cassandra_model.init_cassandra(cassandra_session) 
    return cassandra_session


def run_cassandra(opcion):
    """Opciones 9 a 16 del menú (requerimientos 1 a 8 de Cassandra)."""
    session = get_cassandra()
    if session is None:
        print("No hay conexión con Cassandra. ¿Está prendido el contenedor?\n")
        return

    if opcion == 9:
        cassandra_model.get_reservations_by_user(session, cassandra_user_id)
    elif opcion == 10:
        start_date, end_date = cassandra_model.get_date_range(inicio_defecto="2026-01-01", fin_defecto="2026-06-30")
        cassandra_model.get_reservations_by_user_date_range(session, cassandra_user_id, start_date, end_date)
    elif opcion == 11:
        cassandra_model.get_searches_by_user(session, cassandra_user_id)
    elif opcion == 12:
        start_date, end_date = cassandra_model.get_date_range(inicio_defecto="2026-03-15", fin_defecto="2026-03-15")
        cassandra_model.get_searches_by_user_day(session, cassandra_user_id, start_date, end_date)
    elif opcion == 13:
        city = input("Ciudad (vacío = Cancún): ").strip() or "Cancún"
        month = input("Mes AAAA-MM (vacío = 2025-12): ").strip() or "2025-12"
        cassandra_model.get_reservations_by_destination_month(session, city, month)
    elif opcion == 14:
        destination = input("Destino (vacío = Cancún): ").strip() or "Cancún"
        cassandra_model.get_searches_by_destination(session, destination)
    elif opcion == 15:
        cassandra_model.get_completed_trips_by_user(session, cassandra_user_id)
    elif opcion == 16:
        start_date, end_date = cassandra_model.get_date_range(inicio_defecto="2026-01-01", fin_defecto="2026-12-31")
        cassandra_model.get_cancellations_by_user(session, cassandra_user_id, start_date, end_date)



def get_dgraph():
    global dgraph_client
    if dgraph_client is None:
        dgraph_client = get_dgraph_client()
        if dgraph_client is not None:
            dgraph_model.init_dgraph(dgraph_client)
    return dgraph_client

def run_dgraph(opcion):
    # Opciones 17 a 24 del menú (requerimientos 1 a 8 de Dgraph).
    client = get_dgraph()
    if client is None:
        print("No hay conexión con Dgraph. ¿Está prendido el contenedor?\n")
        return

    if opcion == 17:
        dgraph_model.get_travel_recommendations(client, dgraph_user_id)   # Cambiar nombres funciones
    elif opcion == 18:
        dgraph_model.get_travel_influencers(client, dgraph_user_id)
    elif opcion == 19:
        origen = dgraph_model.select_destination_id(default_id="DEST-GDL", prompt_label="Ciudad origen")
        destino = dgraph_model.select_destination_id(default_id="DEST-CUN", prompt_label="Ciudad destino")
        dgraph_model.get_route_connections(client, origen, destino)
    elif opcion == 20:
        dgraph_model.get_suggested_companions(client, dgraph_user_id)
    elif opcion == 21:
        destino = dgraph_model.select_destination_id(default_id="DEST-CUN", prompt_label="Destino base")
        dgraph_model.get_nearby_destinations(client, destino)
    elif opcion == 22:
        destino_user = dgraph_model.set_user_id(
            prompt_label="user_id destino (vacío = a1b2c3d4-0000-4000-8000-000000000005)"
        )
        if destino_user == str(dgraph_model.DEMO_USER_ID):
            destino_user = "a1b2c3d4-0000-4000-8000-000000000005"
        dgraph_model.get_shortest_connection(client, dgraph_user_id, destino_user)
    elif opcion == 23:
        dgraph_model.get_trending_destinations(client, dgraph_user_id)
    elif opcion == 24:
        dgraph_model.get_travel_communities(client, dgraph_user_id)

    

def print_menu():
    print("=== PLATAFORMA DE VIAJES: MASA MADRE ===")

    print("\n--- Consultas MongoDB (Catálogos y Transacciones) ---")
    print("1. Consulta de itinerario completo")
    print("2. Búsqueda de Vuelos Directos")
    print("3. Filtrado y Ordenamiento de Hoteles")
    print("4. Consulta por Coincidencias en Amenidades")
    print("5. Consulta de Reservaciones Activas")
    print("6. Búsqueda de Destinos por Palabra Clave")
    print("7. Reporte de Ingresos Mensuales por Destino (Agregación)")
    print("8. Top 5 de Hoteles Más Populares con Promedio de Estancia (Agregación)")
    print("e. Analizar consultas de MongoDB con explain()")

    print("\n--- Consultas Cassandra (Historial) ---")
    print("9. Ver las ultimas reservaciones de un usuario")
    print("10. Reservaciones de un usuario por rango de fechas")
    print("11. Búsquedas recientes del usuario")
    print("12. Búsquedas de un usuario en un día")
    print("13. Reservaciones por destino y mes")
    print("14. Búsquedas recientes hacia un destino")
    print("15. Últimos viajes completados de un usuario")
    print("16. Reservaciones canceladas de un usuario")
    print("u. Cambiar el usuario con el que se consulta Cassandra")

    print("\n--- Consultas Dgraph (Recomendaciones) ---")
    print("17. Recomendaciones de viajes")
    print("18. Identificación de Influenciadores de Viaje en la Red")
    print("19. Descubrimiento de Conexiones de Rutas y Escalas Populares")
    print("20. Amigos y Compañeros de Viaje en Común")
    print("21. Destinos Cercanos Recomendados por Categoría de Entorno")
    print("22. Camino de Conexión Más Corto entre Dos Viajeros")
    print("23. Destinos en Tendencia por Círculo Social Directo e Indirecto")
    print("24. Detección de Comunidades de Viaje por Estilo y Presupuesto")

    print("\n0. Salir")

if __name__ == "__main__":
    while True:
        print_menu()
        opcion = input("\nSelecciona una opción: ").strip()
        if opcion == "0":
            print("Saliendo del sistema...")
            break
        elif opcion in [str(n) for n in range(1, 9)]:
            run_mongo(int(opcion))
        elif opcion.lower() == "e":
            run_mongo("e")
        elif opcion in [str(n) for n in range(9, 17)]:
            run_cassandra(int(opcion))
        elif opcion.lower() == "u":
            cassandra_user_id = cassandra_model.set_user_id()
        elif opcion in [str(n) for n in range(17, 25)]:
            run_dgraph(int(opcion))
        elif opcion.lower() == "ud":
            dgraph_user_id = dgraph_model.set_user_id()
        else:
            print(f"La opción {opcion} aún no tiene lógica implementada.\n")
