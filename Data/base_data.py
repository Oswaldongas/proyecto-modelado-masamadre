"""
Datos base que comparten las tres bases de datos (MongoDB, Cassandra y Dgraph).

Aquí viven los usuarios y destinos para que la misma persona y el mismo destino
existan en las tres bases, y así hacer las 24 consultas con un solo usuario demo.
Cada base genera aparte los datos que son solo suyos (hoteles, historial, aristas...).

Todo sale idéntico en cada ejecución:
- Los user_id son UUID secuenciales fijos, no dependen de Faker.
- Los nombres, emails y presupuestos de los usuarios 6 a 60 salen de una instancia
  propia de Faker con seed_instance, así que no les afecta el Faker.seed() global
  que usa Cassandra ni el orden en que se importen los módulos.
  (La versión de Faker está fijada en requirements.txt: otra versión daría otros nombres.)
"""
import datetime
import unicodedata
import uuid

from faker import Faker

# Fecha de referencia del proyecto ("hoy" para todas las bases)
TODAY = datetime.datetime(2026, 11, 29)

BUDGET_CATEGORIES = ["mochilero", "intermedio", "lujo"]

# Usuarios
TOTAL_USERS = 60
SEED = 2026

# Los 5 primeros son fijos para usarlos en pantalla y en el video. El primero es el usuario demo.
FIXED_USERS = [
    ("Valeria Ramírez Ortega", "valeria.ramirez@example.com", "intermedio"),
    ("Diego Hernández Castillo", "diego.hernandez@example.com", "mochilero"),
    ("Sofía Martínez Aguilar", "sofia.martinez@example.com", "lujo"),
    ("Andrés Gutiérrez Navarro", "andres.gutierrez@example.com", "intermedio"),
    ("Camila Torres Mendoza", "camila.torres@example.com", "mochilero"),
]


def user_uuid(n):
    """UUID fijo del usuario n (1 a 60): a1b2c3d4-0000-4000-8000-0000000000NN."""
    return uuid.UUID(f"a1b2c3d4-0000-4000-8000-{n:012d}")


def to_email_part(text):
    """'José María' -> 'josemaria' (sin acentos, espacios ni mayúsculas)."""
    sin_acentos = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return "".join(c for c in sin_acentos.lower() if c.isalnum())


def build_users():
    # Construye la lista de usuarios con user_id fijo, nombre, email y budget_category.
    users = [
        {"user_id": user_uuid(n), "name": name, "email": email, "budget_category": budget}
        for n, (name, email, budget) in enumerate(FIXED_USERS, start=1)
    ]

    # Instancia propia de Faker: su semilla no se mezcla con la de Cassandra
    fake = Faker("es_MX")
    fake.seed_instance(SEED)

    for n in range(len(FIXED_USERS) + 1, TOTAL_USERS + 1):
        first_name = fake.first_name()
        last_name_1 = fake.last_name()
        last_name_2 = fake.last_name()
        users.append({
            "user_id": user_uuid(n),
            "name": f"{first_name} {last_name_1} {last_name_2}",
            # El número del usuario hace que el email sea único
            "email": f"{to_email_part(first_name)}.{to_email_part(last_name_1)}{n}@example.com",
            "budget_category": fake.random_element(BUDGET_CATEGORIES),
        })
    return users

# Se construye la lista de usuarios al importar este módulo, para que las tres bases la compartan.
USERS = build_users()
DEMO_USER_ID = USERS[0]["user_id"] # El user_id del usuario demo (el primero de la lista)

# Destinos
# El orden es el mismo que usaba Cassandra en CITIES; cambiarlo cambiaría sus datos generados.
# - destination_id: formato del modelo de Dgraph.
# - category: Cancún, Playa del Carmen y Tulum son "playa" y están a menos de 100 km
#   entre vecinos; Querétaro y San Miguel de Allende son "cultural" y están a ~52 km.
# - tags: Dgraph crea los nodos de Interés a partir del conjunto de estas etiquetas.
# - airport_code: aeropuerto (IATA) para los vuelos; si la ciudad no tiene, el más cercano.
# - base_price: precio base de referencia del paquete por persona, en MXN.
DESTINATIONS = [
    {
        "destination_id": "DEST-CUN", "name": "Cancún", "country": "México",
        "category": "playa", "latitude": 21.1619, "longitude": -86.8515, "airport_code": "CUN",
        "tags": ["playa", "vida nocturna", "aventura"],
        "title": "Cancún, el Caribe mexicano",
        "description": "Playa de arena blanca, mar turquesa y vida nocturna. Ideal para la aventura "
                       "en parques acuáticos, esnórquel y nado con tiburón ballena.",
        "base_price": 9500,
    },
    {
        "destination_id": "DEST-MEX", "name": "Ciudad de México", "country": "México",
        "category": "ciudad", "latitude": 19.4326, "longitude": -99.1332, "airport_code": "MEX",
        "tags": ["cultural", "gastronomía", "vida nocturna", "historia"],
        "title": "Ciudad de México, capital de contrastes",
        "description": "Museos, centro histórico, mercados y una de las mejores escenas "
                       "gastronómicas del mundo.",
        "base_price": 5500,
    },
    {
        "destination_id": "DEST-GDL", "name": "Guadalajara", "country": "México",
        "category": "ciudad", "latitude": 20.6597, "longitude": -103.3496, "airport_code": "GDL",
        "tags": ["cultural", "gastronomía", "vida nocturna"],
        "title": "Guadalajara, cuna del mariachi",
        "description": "Tradición tapatía, tequila, tortas ahogadas y una vida nocturna muy activa.",
        "base_price": 4500,
    },
    {
        "destination_id": "DEST-MTY", "name": "Monterrey", "country": "México",
        "category": "ciudad", "latitude": 25.6866, "longitude": -100.3161, "airport_code": "MTY",
        "tags": ["aventura", "senderismo", "gastronomía"],
        "title": "Monterrey, la ciudad de las montañas",
        "description": "Ciudad moderna rodeada de montañas: senderismo, escalada y aventura en "
                       "el Cerro de la Silla y el Parque Chipinque.",
        "base_price": 4800,
    },
    {
        "destination_id": "DEST-PVR", "name": "Puerto Vallarta", "country": "México",
        "category": "playa", "latitude": 20.6534, "longitude": -105.2253, "airport_code": "PVR",
        "tags": ["playa", "gastronomía", "aventura"],
        "title": "Puerto Vallarta, la bahía del Pacífico",
        "description": "Playa, malecón y atardeceres en la Bahía de Banderas. Aventura con "
                       "tirolesas en la sierra y avistamiento de ballenas.",
        "base_price": 7500,
    },
    {
        "destination_id": "DEST-SJD", "name": "Los Cabos", "country": "México",
        "category": "playa", "latitude": 22.8905, "longitude": -109.9167, "airport_code": "SJD",
        "tags": ["playa", "aventura", "naturaleza"],
        "title": "Los Cabos, donde el desierto se une al mar",
        "description": "Playa y desierto en la punta de Baja California. Aventura en cuatrimoto, "
                       "buceo y pesca deportiva junto al Arco.",
        "base_price": 11000,
    },
    {
        "destination_id": "DEST-MID", "name": "Mérida", "country": "México",
        "category": "cultural", "latitude": 20.9674, "longitude": -89.5926, "airport_code": "MID",
        "tags": ["cultural", "gastronomía", "historia"],
        "title": "Mérida, la ciudad blanca",
        "description": "Capital yucateca con arquitectura colonial, cocina tradicional y "
                       "zonas arqueológicas mayas cercanas.",
        "base_price": 6000,
    },
    {
        "destination_id": "DEST-OAX", "name": "Oaxaca", "country": "México",
        "category": "cultural", "latitude": 17.0732, "longitude": -96.7266, "airport_code": "OAX",
        "tags": ["cultural", "gastronomía", "naturaleza"],
        "title": "Oaxaca, sabor y tradición",
        "description": "Mole, mezcal, artesanías y la Guelaguetza. Cerca están Monte Albán "
                       "y las cascadas petrificadas de Hierve el Agua.",
        "base_price": 5000,
    },
    {
        "destination_id": "DEST-TQO", "name": "Tulum", "country": "México",
        "category": "playa", "latitude": 20.2114, "longitude": -87.4654, "airport_code": "TQO",
        "tags": ["playa", "naturaleza", "aventura", "cultural"],
        "title": "Tulum, ruinas frente al mar",
        "description": "Playa con zona arqueológica maya frente al Caribe. Aventura en cenotes, "
                       "selva y la reserva de Sian Ka'an.",
        "base_price": 9000,
    },
    {
        "destination_id": "DEST-PCM", "name": "Playa del Carmen", "country": "México",
        "category": "playa", "latitude": 20.6296, "longitude": -87.0739, "airport_code": "CUN",
        "tags": ["playa", "vida nocturna", "gastronomía"],
        "title": "Playa del Carmen, el corazón de la Riviera Maya",
        "description": "Playa, la Quinta Avenida y ferry a Cozumel. Restaurantes y bares "
                       "a unos pasos del mar.",
        "base_price": 8500,
    },
    {
        "destination_id": "DEST-SMA", "name": "San Miguel de Allende", "country": "México",
        "category": "cultural", "latitude": 20.9144, "longitude": -100.7452, "airport_code": "BJX",
        "tags": ["cultural", "historia", "gastronomía"],
        "title": "San Miguel de Allende, joya colonial",
        "description": "Calles empedradas, la Parroquia de San Miguel Arcángel, galerías de arte "
                       "y viñedos en los alrededores.",
        "base_price": 6500,
    },
    {
        "destination_id": "DEST-QRO", "name": "Querétaro", "country": "México",
        "category": "cultural", "latitude": 20.5888, "longitude": -100.3899, "airport_code": "QRO",
        "tags": ["cultural", "historia", "gastronomía"],
        "title": "Querétaro, historia y vino",
        "description": "Centro histórico Patrimonio de la Humanidad, acueducto y la ruta "
                       "del queso y el vino.",
        "base_price": 4000,
    },
]

# Nombres de los destinos, en el mismo orden (Cassandra los usa como CITIES)
CITY_NAMES = [d["name"] for d in DESTINATIONS]
