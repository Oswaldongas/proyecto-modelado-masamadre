from connect import get_cassandra_session
from Cassandra import model as cassandra_model


cassandra_session = None
cassandra_user_id = cassandra_model.DEMO_USER_ID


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
        elif opcion in [str(n) for n in range(9, 17)]:
            run_cassandra(int(opcion))
        elif opcion.lower() == "u":
            cassandra_user_id = cassandra_model.set_user_id()
        else:
            print(f"La opción {opcion} aún no tiene lógica implementada.\n")
