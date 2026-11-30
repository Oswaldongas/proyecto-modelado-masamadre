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

# Sample data
USERS = [
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000001"), "Usuario demo"),
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000002"), "Usuario 2"),
    (uuid.UUID("a1b2c3d4-0000-4000-8000-000000000003"), "Usuario 3"),
]
DEMO_USER_ID = USERS[0][0]

CITIES = [
    'Cancún', 'Ciudad de México', 'Guadalajara', 'Monterrey', 'Puerto Vallarta', 'Los Cabos',
    'Mérida', 'Oaxaca', 'Tulum', 'Playa del Carmen', 'San Miguel de Allende', 'Querétaro'
]
RESERVATION_STATUSES = ['Confirmado', 'Completado', 'Cancelado']

fake = Faker("es_MX")
Faker.seed(2026)

DATA_START = datetime.datetime(2025, 6, 1)
RESERVATIONS_END = datetime.datetime(2026, 10, 31)


# Get date range from user input
def get_date_range(inicio_defecto=None, fin_defecto=None):
    """
    Pide fecha de inicio y de fin (AAAA-MM-DD). Si se deja vacío usa los valores
    por defecto que se manden. La fecha de fin incluye todo ese día.
    """
    while True:
        inicio_txt = input(f"Fecha de inicio AAAA-MM-DD (vacío = {inicio_defecto}): ").strip() or inicio_defecto
        fin_txt = input(f"Fecha de fin AAAA-MM-DD (vacío = {fin_defecto}): ").strip() or fin_defecto

        try:
            inicio = datetime.datetime.strptime(inicio_txt, "%Y-%m-%d")
            fin = datetime.datetime.strptime(fin_txt, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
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
            return uuid.UUID(text)
        except ValueError:
            print("user_id no válido, debe ser un UUID.")


def execute_batch(session, stmt, data):
    batch_size = 10
    for i in range(0, len(data), batch_size):
        batch = BatchStatement()
        for item in data[i : i+batch_size]:
            batch.add(stmt, item)
        session.execute(batch)


# Generación de datos con Faker
def new_reservation(user_id, start_date, end_date):
    reservation_date = fake.date_time_between(start_date=start_date, end_date=end_date).replace(microsecond=0)
    return (
        user_id,
        reservation_date,
        fake.uuid4(cast_to=None),
        fake.random_element(CITIES),
        fake.random_int(150000, 4500000) / 100,
        fake.random_element(RESERVATION_STATUSES),
    )


def bulk_insert(session):
    stmt = session.prepare("INSERT INTO reservations_by_user (user_id, reservation_date, reservation_id, destination_city, total_amount, status) VALUES (?, ?, ?, ?, ?, ?)")

    users = [u for u, _ in USERS] + [fake.uuid4(cast_to=None) for _ in range(20)]
    data = []
    for user_id in users:
        for _ in range(fake.random_int(8, 30)):
            data.append(new_reservation(user_id, DATA_START, RESERVATIONS_END))

    # El usuario demo siempre tiene reservaciones de enero a junio de 2026
    for _ in range(8):
        data.append(new_reservation(DEMO_USER_ID, datetime.datetime(2026, 1, 1), datetime.datetime(2026, 6, 30)))

    execute_batch(session, stmt, data)
    print(f"Filas insertadas en reservations_by_user: {len(data)}")


def create_keyspace(session, keyspace, replication_factor):
    log.info(f"Creating keyspace: {keyspace} with replication factor {replication_factor}")
    session.execute(CREATE_KEYSPACE.format(keyspace, replication_factor))


def create_schema(session):
    log.info("Creating viajes schema")
    session.execute(CREATE_RESERVATIONS_BY_USER_TABLE)


def init_cassandra(session, keyspace=KEYSPACE, replication_factor=REPLICATION_FACTOR):
    create_keyspace(session, keyspace, replication_factor)
    session.set_keyspace(keyspace)
    create_schema(session)


def reset_data(session):
    session.execute("TRUNCATE reservations_by_user")
    print("Tabla vaciada.")


# Impresión de resultados
def format_value(value):
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, float):
        return f"${value:,.2f}"
    return str(value)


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
