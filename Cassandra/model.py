#!/usr/bin/env python3
import datetime
import logging
import uuid

from cassandra.query import BatchStatement
from faker import Faker

# Set logger
log = logging.getLogger()

KEYSPACE = "viajes_masamadre"
REPLICATION_FACTOR = "1"

CREATE_KEYSPACE = """
        CREATE KEYSPACE IF NOT EXISTS {}
        WITH replication = {{ 'class': 'SimpleStrategy', 'replication_factor': {} }}
"""

# Req 1 y 2: reservations_by_user
CREATE_RESERVATIONS_BY_USER_TABLE = """
    CREATE TABLE IF NOT EXISTS reservations_by_user (
        user_id UUID,
        reservation_date TIMESTAMP,
        reservation_id UUID,
        destination_city TEXT,
        total_amount FLOAT,
        status TEXT,
        PRIMARY KEY ((user_id), reservation_date, reservation_id)
    ) WITH CLUSTERING ORDER BY (reservation_date DESC, reservation_id ASC)
"""

# Req 3 y 4: searches_by_user
CREATE_SEARCHES_BY_USER_TABLE = """
    CREATE TABLE IF NOT EXISTS searches_by_user (
        user_id UUID,
        search_timestamp TIMESTAMP,
        search_id UUID,
        search_type TEXT,
        origin TEXT,
        destination TEXT,
        travel_date TIMESTAMP,
        filters_used TEXT,
        PRIMARY KEY ((user_id), search_timestamp, search_id)
    ) WITH CLUSTERING ORDER BY (search_timestamp DESC, search_id ASC)
"""

# Req 5: reservations_by_destination
CREATE_RESERVATIONS_BY_DESTINATION_TABLE = """
    CREATE TABLE IF NOT EXISTS reservations_by_destination (
        destination_city TEXT,
        month TEXT,
        reservation_date TIMESTAMP,
        reservation_id UUID,
        user_id UUID,
        total_amount FLOAT,
        PRIMARY KEY ((destination_city, month), reservation_date, reservation_id)
    ) WITH CLUSTERING ORDER BY (reservation_date ASC, reservation_id ASC)
"""

# Req 6: searches_by_destination
CREATE_SEARCHES_BY_DESTINATION_TABLE = """
    CREATE TABLE IF NOT EXISTS searches_by_destination (
        destination TEXT,
        search_timestamp TIMESTAMP,
        user_id UUID,
        search_type TEXT,
        travel_date TIMESTAMP,
        PRIMARY KEY ((destination), search_timestamp, user_id)
    ) WITH CLUSTERING ORDER BY (search_timestamp DESC, user_id ASC)
"""

# Req 7: completed_trips_by_user
CREATE_COMPLETED_TRIPS_BY_USER_TABLE = """
    CREATE TABLE IF NOT EXISTS completed_trips_by_user (
        user_id UUID,
        trip_end_date TIMESTAMP,
        reservation_id UUID,
        destination_city TEXT,
        trip_type TEXT,
        total_amount FLOAT,
        PRIMARY KEY ((user_id), trip_end_date, reservation_id)
    ) WITH CLUSTERING ORDER BY (trip_end_date DESC, reservation_id ASC)
"""

# Req 8: cancellations_by_user
CREATE_CANCELLATIONS_BY_USER_TABLE = """
    CREATE TABLE IF NOT EXISTS cancellations_by_user (
        user_id UUID,
        cancellation_date TIMESTAMP,
        reservation_id UUID,
        destination_city TEXT,
        cancellation_reason TEXT,
        PRIMARY KEY ((user_id), cancellation_date, reservation_id)
    ) WITH CLUSTERING ORDER BY (cancellation_date DESC, reservation_id ASC)
"""

# Query statements
# Req 1: las 20 reservaciones más recientes de un usuario
SELECT_RESERVATIONS_BY_USER = """
    SELECT user_id, reservation_date, reservation_id, destination_city, total_amount
    FROM reservations_by_user
    WHERE user_id = ?
    LIMIT 20
"""

# Req 2: reservaciones de un usuario en un rango de fechas (ascendente)
SELECT_RESERVATIONS_BY_USER_DATE_RANGE = """
    SELECT user_id, reservation_date, reservation_id, destination_city, status
    FROM reservations_by_user
    WHERE user_id = ?
      AND reservation_date >= ?
      AND reservation_date < ?
    ORDER BY reservation_date ASC, reservation_id DESC
"""

# Req 3: las últimas 30 búsquedas de un usuario
SELECT_SEARCHES_BY_USER = """
    SELECT user_id, search_timestamp, search_type, origin, destination, travel_date
    FROM searches_by_user
    WHERE user_id = ?
    LIMIT 30
"""

# Req 4: búsquedas de un usuario en un día (máximo 100)
SELECT_SEARCHES_BY_USER_DAY = """
    SELECT user_id, search_timestamp, search_type, destination, filters_used
    FROM searches_by_user
    WHERE user_id = ?
      AND search_timestamp >= ?
      AND search_timestamp < ?
    LIMIT 100
"""

# Req 5: reservaciones hacia un destino en un mes (máximo 100)
SELECT_RESERVATIONS_BY_DESTINATION_MONTH = """
    SELECT destination_city, month, reservation_date, reservation_id, user_id, total_amount
    FROM reservations_by_destination
    WHERE destination_city = ?
      AND month = ?
    LIMIT 100
"""

# Req 6: las últimas 50 búsquedas hacia un destino (de cualquier usuario)
SELECT_SEARCHES_BY_DESTINATION = """
    SELECT destination, search_timestamp, user_id, search_type, travel_date
    FROM searches_by_destination
    WHERE destination = ?
    LIMIT 50
"""

# Req 7: los últimos 10 viajes completados de un usuario
SELECT_COMPLETED_TRIPS_BY_USER = """
    SELECT user_id, trip_end_date, reservation_id, destination_city, trip_type, total_amount
    FROM completed_trips_by_user
    WHERE user_id = ?
    LIMIT 10
"""

# Req 8: cancelaciones de un usuario en un rango de fechas
SELECT_CANCELLATIONS_BY_USER_DATE_RANGE = """
    SELECT user_id, cancellation_date, reservation_id, destination_city, cancellation_reason
    FROM cancellations_by_user
    WHERE user_id = ?
      AND cancellation_date >= ?
      AND cancellation_date < ?
"""

# Sample data
USERS = [
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000001"), "Usuario demo (datos para los 8 requerimientos)"),
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000002"), "Usuario 2"),
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000003"), "Usuario 3"),
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000004"), "Usuario 4"),
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000005"), "Usuario 5"),
]
DEMO_USER_ID = USERS[0][0]

CITIES = [
    'Cancún', 'Ciudad de México', 'Guadalajara', 'Monterrey', 'Puerto Vallarta', 'Los Cabos',
    'Mérida', 'Oaxaca', 'Tulum', 'Playa del Carmen', 'San Miguel de Allende', 'Querétaro'
]
ORIGINS = ['Guadalajara', 'Ciudad de México', 'Monterrey', 'Tijuana', 'Puebla']
SEARCH_TYPES = ['vuelo', 'hotel']
TRIP_TYPES = ['vuelo', 'hotel', 'ambos']
RESERVATION_STATUSES = ['Confirmado', 'Completado', 'Cancelado']
CANCELLATION_REASONS = [
    'Cambio de planes', 'Problemas de salud', 'Encontró un mejor precio',
    'Vuelo reprogramado', 'Motivos de trabajo', 'Error al reservar'
]
FLIGHT_FILTERS = ['{"escalas": 0}', '{"precio_max": 5000}', '{"aerolinea": "Volaris"}', '{"clase": "turista"}']
HOTEL_FILTERS = ['{"rating_min": 4}', '{"amenidades": ["Wi-Fi gratuito"]}', '{"precio_max": 2500}', '{"desayuno": true}']

fake = Faker("es_MX")
Faker.seed(2026)

# Fecha de hoy para los datos de prueba
TODAY = datetime.datetime(2026, 11, 29)
DATA_START = datetime.datetime(2025, 6, 1)
RESERVATIONS_END = datetime.datetime(2026, 10, 31)


# Get date range from user input
def get_date_range(permitir_vacio=False, inicio_defecto=None, fin_defecto=None):
    """
    Pide fecha de inicio y de fin (AAAA-MM-DD). Si se deja vacío usa los valores
    por defecto que se manden, o los últimos 30 días. La fecha de fin incluye todo ese día.
    """
    if permitir_vacio:
        print("Deja inicio y fin vacíos para NO filtrar por fecha.")

    while True:
        etiqueta_inicio = inicio_defecto or "30 días antes del fin"
        etiqueta_fin = fin_defecto or "hoy"
        inicio_txt = input(f"Fecha de inicio AAAA-MM-DD (vacío = {etiqueta_inicio}): ").strip()
        fin_txt = input(f"Fecha de fin AAAA-MM-DD (vacío = {etiqueta_fin}): ").strip()

        # Sin fechas: solo cuando se permite
        if permitir_vacio and not inicio_txt and not fin_txt:
            return None, None

        inicio_txt = inicio_txt or inicio_defecto or ""
        fin_txt = fin_txt or fin_defecto or ""

        try:
            if fin_txt:
                fin = datetime.datetime.strptime(fin_txt, "%Y-%m-%d")
                # Llegamos hasta el último segundo de ese día
                fin = fin.replace(hour=23, minute=59, second=59)
            else:
                fin = datetime.datetime.now()

            if inicio_txt:
                inicio = datetime.datetime.strptime(inicio_txt, "%Y-%m-%d")
            else:
                inicio = fin - datetime.timedelta(days=30)
        except ValueError:
            print("Fecha no válida. Usa el formato AAAA-MM-DD, por ejemplo 2026-03-15.")
            continue

        if inicio > fin:
            print("La fecha de inicio no puede ser después de la fecha de fin.")
            continue

        return inicio, fin


def next_day(end_date):
    return end_date.replace(hour=0, minute=0, second=0, microsecond=0) + datetime.timedelta(days=1)


def set_user_id():
    print("\nUsuarios de ejemplo:")
    for user_id, name in USERS:
        print(f"  - {user_id} ({name})")

    while True:
        text = input("\n**** user_id a usar (vacío = usuario demo): ").strip()
        if not text:
            return DEMO_USER_ID
        try:
            user_id = uuid.UUID(text)
        except ValueError:
            print("user_id no válido, debe ser un UUID.")
            continue
        log.info(f"User id set to {user_id}")
        return user_id


def execute_batch(session, stmt, data):
    batch_size = 10
    for i in range(0, len(data), batch_size):
        batch = BatchStatement()
        for item in data[i : i+batch_size]:
            batch.add(stmt, item)
        session.execute(batch)


# ---------------------------------------------------------------------------
# Generación de datos con Faker
# ---------------------------------------------------------------------------
def new_uuid():
    return fake.uuid4(cast_to=None)


def random_date(start_date, end_date):
    """Generate a random datetime between start_date and end_date"""
    return fake.date_time_between(start_date=start_date, end_date=end_date).replace(microsecond=0)


def random_amount():
    return fake.random_int(150000, 4500000) / 100  # de 1,500.00 a 45,000.00


def month_of(date):
    return date.strftime("%Y-%m")


def new_reservation(user_id, start_date, end_date, city=None, status=None):
    reservation_date = random_date(start_date, end_date)
    trip_start = reservation_date + datetime.timedelta(days=fake.random_int(10, 60))
    trip_end = trip_start + datetime.timedelta(days=fake.random_int(2, 10))

    if status is None:
        if trip_end < TODAY:
            status = 'Completado' if fake.random_int(1, 100) <= 75 else 'Cancelado'
        else:
            status = 'Cancelado' if fake.random_int(1, 100) <= 20 else 'Confirmado'

    cancellation_date, cancellation_reason = None, None
    if status == 'Cancelado':
        limit = max(min(trip_start, TODAY), reservation_date + datetime.timedelta(days=1))
        cancellation_date = random_date(reservation_date + datetime.timedelta(hours=1), limit)
        cancellation_reason = fake.random_element(CANCELLATION_REASONS)

    return {
        "user_id": user_id,
        "reservation_id": new_uuid(),
        "reservation_date": reservation_date,
        "destination_city": city or fake.random_element(CITIES),
        "total_amount": random_amount(),
        "status": status,
        "trip_end_date": trip_end,
        "trip_type": fake.random_element(TRIP_TYPES),
        "cancellation_date": cancellation_date,
        "cancellation_reason": cancellation_reason,
    }


def new_search(user_id, start_date, end_date, moment=None):
    moment = moment or random_date(start_date, end_date)
    search_type = fake.random_element(SEARCH_TYPES)
    destination = fake.random_element(CITIES)
    if search_type == 'vuelo':
        origin = fake.random_element([o for o in ORIGINS if o != destination])
        filters = fake.random_element(FLIGHT_FILTERS)
    else:
        origin = 'N/A'
        filters = fake.random_element(HOTEL_FILTERS)

    return {
        "user_id": user_id,
        "search_id": new_uuid(),
        "search_timestamp": moment,
        "search_type": search_type,
        "origin": origin,
        "destination": destination,
        "travel_date": moment + datetime.timedelta(days=fake.random_int(7, 120)),
        "filters_used": filters,
    }


def bulk_insert(session):
    # Prepare statements
    res_user_stmt = session.prepare("INSERT INTO reservations_by_user (user_id, reservation_date, reservation_id, destination_city, total_amount, status) VALUES (?, ?, ?, ?, ?, ?)")
    res_dest_stmt = session.prepare("INSERT INTO reservations_by_destination (destination_city, month, reservation_date, reservation_id, user_id, total_amount) VALUES (?, ?, ?, ?, ?, ?)")
    completed_stmt = session.prepare("INSERT INTO completed_trips_by_user (user_id, trip_end_date, reservation_id, destination_city, trip_type, total_amount) VALUES (?, ?, ?, ?, ?, ?)")
    cancel_stmt = session.prepare("INSERT INTO cancellations_by_user (user_id, cancellation_date, reservation_id, destination_city, cancellation_reason) VALUES (?, ?, ?, ?, ?)")
    search_user_stmt = session.prepare("INSERT INTO searches_by_user (user_id, search_timestamp, search_id, search_type, origin, destination, travel_date, filters_used) VALUES (?, ?, ?, ?, ?, ?, ?, ?)")
    search_dest_stmt = session.prepare("INSERT INTO searches_by_destination (destination, search_timestamp, user_id, search_type, travel_date) VALUES (?, ?, ?, ?, ?)")

    random_users = 55
    users = [u for u, _ in USERS] + [new_uuid() for _ in range(random_users)]

    reservations = []
    searches = []

    for user_id in users:
        for _ in range(fake.random_int(8, 30)):
            reservations.append(new_reservation(user_id, DATA_START, RESERVATIONS_END))
        for _ in range(fake.random_int(20, 80)):
            searches.append(new_search(user_id, DATA_START, TODAY))

    # Reservaciones a Cancún en diciembre de 2025 para el Req 5
    for _ in range(130):
        reservations.append(new_reservation(
            fake.random_element(users), datetime.datetime(2025, 12, 1),
            datetime.datetime(2025, 12, 31, 23, 59, 59), city='Cancún'))

    # Datos fijos para que el usuario demo tenga resultados en todas las consultas
    for _ in range(12):
        reservations.append(new_reservation(
            DEMO_USER_ID, datetime.datetime(2025, 7, 1), datetime.datetime(2026, 6, 30), status='Completado'))
    for _ in range(8):
        reservations.append(new_reservation(
            DEMO_USER_ID, datetime.datetime(2026, 1, 1), datetime.datetime(2026, 6, 30)))
    for _ in range(4):
        reservations.append(new_reservation(
            DEMO_USER_ID, datetime.datetime(2026, 1, 5), datetime.datetime(2026, 6, 30), status='Cancelado'))
    minutes = set()
    while len(minutes) < 8:
        minutes.add(fake.random_int(0, 1439))
    for m in sorted(minutes):
        searches.append(new_search(
            DEMO_USER_ID, DATA_START, TODAY,
            moment=datetime.datetime(2026, 3, 15) + datetime.timedelta(minutes=m)))

    # Cada dato se guarda en todas las tablas que lo consultan
    res_user_data = []
    res_dest_data = []
    completed_data = []
    cancel_data = []
    for r in reservations:
        res_user_data.append((r["user_id"], r["reservation_date"], r["reservation_id"],
                              r["destination_city"], r["total_amount"], r["status"]))
        res_dest_data.append((r["destination_city"], month_of(r["reservation_date"]), r["reservation_date"],
                              r["reservation_id"], r["user_id"], r["total_amount"]))
        if r["status"] == 'Completado':
            completed_data.append((r["user_id"], r["trip_end_date"], r["reservation_id"],
                                   r["destination_city"], r["trip_type"], r["total_amount"]))
        elif r["status"] == 'Cancelado':
            cancel_data.append((r["user_id"], r["cancellation_date"], r["reservation_id"],
                                r["destination_city"], r["cancellation_reason"]))

    search_user_data = []
    search_dest_data = []
    for s in searches:
        search_user_data.append((s["user_id"], s["search_timestamp"], s["search_id"], s["search_type"],
                                 s["origin"], s["destination"], s["travel_date"], s["filters_used"]))
        search_dest_data.append((s["destination"], s["search_timestamp"], s["user_id"],
                                 s["search_type"], s["travel_date"]))

    # Execute batch inserts
    execute_batch(session, res_user_stmt, res_user_data)
    execute_batch(session, res_dest_stmt, res_dest_data)
    execute_batch(session, completed_stmt, completed_data)
    execute_batch(session, cancel_stmt, cancel_data)
    execute_batch(session, search_user_stmt, search_user_data)
    execute_batch(session, search_dest_stmt, search_dest_data)

    print("Filas insertadas por tabla:")
    print(f"  reservations_by_user          {len(res_user_data)}")
    print(f"  reservations_by_destination   {len(res_dest_data)}")
    print(f"  completed_trips_by_user       {len(completed_data)}")
    print(f"  cancellations_by_user         {len(cancel_data)}")
    print(f"  searches_by_user              {len(search_user_data)}")
    print(f"  searches_by_destination       {len(search_dest_data)}")


def create_keyspace(session, keyspace, replication_factor):
    log.info(f"Creating keyspace: {keyspace} with replication factor {replication_factor}")
    session.execute(CREATE_KEYSPACE.format(keyspace, replication_factor))


def create_schema(session):
    log.info("Creating viajes schema")
    session.execute(CREATE_RESERVATIONS_BY_USER_TABLE)
    session.execute(CREATE_SEARCHES_BY_USER_TABLE)
    session.execute(CREATE_RESERVATIONS_BY_DESTINATION_TABLE)
    session.execute(CREATE_SEARCHES_BY_DESTINATION_TABLE)
    session.execute(CREATE_COMPLETED_TRIPS_BY_USER_TABLE)
    session.execute(CREATE_CANCELLATIONS_BY_USER_TABLE)


def init_cassandra(session, keyspace=KEYSPACE, replication_factor=REPLICATION_FACTOR):
    create_keyspace(session, keyspace, replication_factor)
    session.set_keyspace(keyspace)
    create_schema(session)




def reset_data(session):
    for table in ("reservations_by_user", "searches_by_user", "reservations_by_destination",
                  "searches_by_destination", "completed_trips_by_user", "cancellations_by_user"):
        session.execute(f"TRUNCATE {table}")
    print("Tablas vaciadas.")


# ---------------------------------------------------------------------------
# Impresión de resultados
# ---------------------------------------------------------------------------
def format_value(value):
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, float):
        return f"${value:,.2f}"
    return str(value)


# Función de ayuda: imprime las filas de cualquier consulta
def print_rows(rows, titulo, fields, vacio):
    print(f"\n=== {titulo} ===")
    total = 0
    for row in rows:
        total += 1
        etiqueta, columna = fields[0]
        print(f"{etiqueta}: {format_value(getattr(row, columna))}")
        for etiqueta, columna in fields[1:]:
            print(f"  - {etiqueta}: {format_value(getattr(row, columna))}")
        print()
    if total == 0:
        print(vacio)
    else:
        print(f"Total de registros: {total}")


# Req 1: Get the 20 most recent reservations of a user
def get_reservations_by_user(session, user_id):
    log.info(f"Retrieving latest reservations for user: {user_id}")
    stmt = session.prepare(SELECT_RESERVATIONS_BY_USER)
    rows = session.execute(stmt, [user_id])
    print_rows(rows, f"Últimas 20 reservaciones del usuario: {user_id}",
               [("Reservación", "reservation_id"), ("Usuario", "user_id"), ("Fecha", "reservation_date"),
                ("Destino", "destination_city"), ("Monto", "total_amount")],
               "No se encontraron reservaciones para este usuario.")


# Req 2: Get reservations of a user in a date range (ascending)
def get_reservations_by_user_date_range(session, user_id, start_date, end_date):
    log.info(f"Retrieving reservations for user {user_id} from {start_date} to {end_date}")
    stmt = session.prepare(SELECT_RESERVATIONS_BY_USER_DATE_RANGE)
    rows = session.execute(stmt, [user_id, start_date, next_day(end_date)])
    print_rows(rows, f"Reservaciones del usuario: {user_id} (del {start_date:%Y-%m-%d} al {end_date:%Y-%m-%d})",
               [("Reservación", "reservation_id"), ("Usuario", "user_id"), ("Fecha", "reservation_date"),
                ("Destino", "destination_city"), ("Status", "status")],
               "No se encontraron reservaciones en ese rango.")


# Req 3: Get the last 30 searches of a user
def get_searches_by_user(session, user_id):
    log.info(f"Retrieving latest searches for user: {user_id}")
    stmt = session.prepare(SELECT_SEARCHES_BY_USER)
    rows = session.execute(stmt, [user_id])
    print_rows(rows, f"Últimas 30 búsquedas del usuario: {user_id}",
               [("Búsqueda", "search_timestamp"), ("Usuario", "user_id"), ("Tipo", "search_type"),
                ("Origen", "origin"), ("Destino", "destination"), ("Fecha de viaje", "travel_date")],
               "No se encontraron búsquedas para este usuario.")


# Req 4: Get the searches of a user in a day (se manda el día como rango inicio-fin)
def get_searches_by_user_day(session, user_id, start_date, end_date):
    log.info(f"Retrieving searches for user {user_id} from {start_date} to {end_date}")
    stmt = session.prepare(SELECT_SEARCHES_BY_USER_DAY)
    rows = session.execute(stmt, [user_id, start_date, next_day(end_date)])
    print_rows(rows, f"Búsquedas del usuario: {user_id} (del {start_date:%Y-%m-%d} al {end_date:%Y-%m-%d})",
               [("Búsqueda", "search_timestamp"), ("Usuario", "user_id"), ("Tipo", "search_type"),
                ("Destino", "destination"), ("Filtros", "filters_used")],
               "No se encontraron búsquedas en ese día.")


# Req 5: Get reservations to a destination in a month
def get_reservations_by_destination_month(session, city, month):
    log.info(f"Retrieving reservations to {city} in {month}")
    stmt = session.prepare(SELECT_RESERVATIONS_BY_DESTINATION_MONTH)
    rows = session.execute(stmt, [city, month])
    print_rows(rows, f"Reservaciones hacia {city} en {month}",
               [("Reservación", "reservation_id"), ("Destino", "destination_city"), ("Mes", "month"),
                ("Fecha", "reservation_date"), ("Usuario", "user_id"), ("Monto", "total_amount")],
               "No se encontraron reservaciones para ese destino y mes.")


# Req 6: Get the last 50 searches to a destination
def get_searches_by_destination(session, destination):
    log.info(f"Retrieving latest searches to destination: {destination}")
    stmt = session.prepare(SELECT_SEARCHES_BY_DESTINATION)
    rows = session.execute(stmt, [destination])
    print_rows(rows, f"Últimas 50 búsquedas hacia: {destination}",
               [("Búsqueda", "search_timestamp"), ("Destino", "destination"), ("Usuario", "user_id"),
                ("Tipo", "search_type"), ("Fecha de viaje", "travel_date")],
               "No se encontraron búsquedas para ese destino.")


# Req 7: Get the last 10 completed trips of a user
def get_completed_trips_by_user(session, user_id):
    log.info(f"Retrieving completed trips for user: {user_id}")
    stmt = session.prepare(SELECT_COMPLETED_TRIPS_BY_USER)
    rows = session.execute(stmt, [user_id])
    print_rows(rows, f"Últimos 10 viajes completados del usuario: {user_id}",
               [("Reservación", "reservation_id"), ("Usuario", "user_id"), ("Fin del viaje", "trip_end_date"),
                ("Destino", "destination_city"), ("Tipo de viaje", "trip_type"), ("Monto", "total_amount")],
               "No se encontraron viajes completados para este usuario.")


# Req 8: Get the cancelled reservations of a user in a date range
def get_cancellations_by_user(session, user_id, start_date, end_date):
    log.info(f"Retrieving cancellations for user {user_id} from {start_date} to {end_date}")
    stmt = session.prepare(SELECT_CANCELLATIONS_BY_USER_DATE_RANGE)
    rows = session.execute(stmt, [user_id, start_date, next_day(end_date)])
    print_rows(rows, f"Cancelaciones del usuario: {user_id} (del {start_date:%Y-%m-%d} al {end_date:%Y-%m-%d})",
               [("Reservación", "reservation_id"), ("Usuario", "user_id"), ("Cancelada el", "cancellation_date"),
                ("Destino", "destination_city"), ("Motivo", "cancellation_reason")],
               "No se encontraron cancelaciones en ese rango.")
