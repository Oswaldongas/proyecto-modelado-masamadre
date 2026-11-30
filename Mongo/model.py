#!/usr/bin/env python3
import datetime
import logging
import random
import uuid
from math import asin, cos, radians, sin, sqrt
import unicodedata

from bson import ObjectId
from faker import Faker
from pymongo import ASCENDING, TEXT

# Usuarios, destinos y fecha de referencia compartidos con Cassandra y Dgraph
from Data.base_data import USERS, DEMO_USER_ID, DESTINATIONS, TODAY

log = logging.getLogger()

# init_mongo y reset_data se llaman desde populate.py, antes de bulk_insert, para crear las colecciones e índices y vaciarlas.
COLLECTIONS = ["destinations", "hotels", "flights", "reservations"]

# Índices (colección, llaves, opciones)
INDEXES = [
    # Req 6: búsqueda de texto en español ("playas" encuentra "playa")
    ("destinations", [("title", TEXT), ("description", TEXT)], {"default_language": "spanish"}),
    # Req 2
    ("flights", [("origin_city", ASCENDING), ("destination_city", ASCENDING),
                 ("stops", ASCENDING), ("departure_time", ASCENDING)], {}),
    # Req 3
    ("hotels", [("city", ASCENDING), ("price_per_night", ASCENDING), ("rating", ASCENDING)], {}),
    # Req 4
    ("hotels", [("city", ASCENDING), ("amenities", ASCENDING)], {}),
    # Req 8
    ("reservations", [("country", ASCENDING), ("hotel_name", ASCENDING), ("stay_nights", ASCENDING)], {}),
    # Req 5
    ("reservations", [("customer_info.user_id", ASCENDING), ("payment_status.status", ASCENDING),
                      ("start_date", ASCENDING)], {}),
    # Req 7
    ("reservations", [("payment_status.status", ASCENDING), ("start_date", ASCENDING),
                      ("destination_city", ASCENDING), ("price", ASCENDING)], {}),
]


# Pipelines de las 8 consultas
# Cada consulta y su explain() usan la misma función, así se analiza exactamente lo que se ejecuta.

# Req 1: itinerario completo de una reservación
def pipeline_itinerary(reservation_id):
    return [
        {"$match": {"_id": reservation_id}},
        {"$project": {"_id": 0, "reservation_id": "$_id", "customer_info": 1, "flights": 1,
                      "accommodation": 1, "price": 1, "price_details": 1}},
    ]


# Req 2: vuelos directos entre dos ciudades en un día
def pipeline_direct_flights(origin, destination, day):
    return [
        {"$match": {"origin_city": origin, "destination_city": destination, "stops": 0,
                    "departure_time": {"$gte": day, "$lt": day + datetime.timedelta(days=1)}}},
        {"$project": {"_id": 0, "flight_number": 1, "airline": 1, "departure_time": 1,
                      "arrival_time": 1, "price": 1}},
    ]

# Auxiliar del Req 2 (no es una de las 8 consultas): si no hay vuelos directos ese día,
# sugiere las próximas fechas con vuelos directos en la misma ruta
def pipeline_available_dates(origin, destination, day, limit=5):
    return [
        {"$match": {"origin_city": origin, "destination_city": destination, "stops": 0,
                    "departure_time": {"$gte": day}}},
        {"$group": {"_id": {"$dateToString": {"format": "%Y-%m-%d", "date": "$departure_time"}},
                    "flights": {"$sum": 1}}},
        {"$sort": {"_id": 1}},
        {"$limit": limit},
        {"$project": {"_id": 0, "date": "$_id", "flights": 1}},
    ]


# Req 3: hoteles de una ciudad con rating >= 4, del más barato al más caro
def pipeline_hotels_by_rating(city):
    return [
        {"$match": {"city": city, "rating": {"$gte": 4}}},
        {"$sort": {"price_per_night": 1}},
        {"$project": {"_id": 0, "hotel_name": 1, "rating": 1, "address": 1, "price_per_night": 1}},
    ]


# Req 4: hoteles de una ciudad que tienen todas las amenidades pedidas
REQ4_AMENITIES = ["Wi-Fi gratuito", "Desayuno incluido"]


def pipeline_hotels_by_amenities(city, amenities=REQ4_AMENITIES):
    return [
        {"$match": {"city": city, "amenities": {"$all": list(amenities)}}},
        {"$project": {"_id": 0, "hotel_id": "$_id", "hotel_name": 1, "amenities": 1}},
    ]


# Req 5: reservaciones pagadas de un usuario que todavía no empiezan
def pipeline_active_reservations(user_id):
    return [
        {"$match": {"customer_info.user_id": user_id, "payment_status.status": "Pagado",
                    "start_date": {"$gt": TODAY}}},
        {"$project": {"_id": 0, "reservation_id": "$_id", "destination_city": 1, "start_date": 1,
                      "payment_status": 1}},
    ]


# Req 6: destinos que contienen una palabra clave
def pipeline_search_destinations(keyword):
    return [
        {"$match": {"$text": {"$search": keyword}}},
        {"$project": {"_id": 0, "destination_id": 1, "title": 1, "description": 1, "base_price": 1}},
    ]


# Req 7: ingresos (reservaciones pagadas) por destino en un mes
def pipeline_monthly_revenue(month_start):
    return [
        {"$match": {"payment_status.status": "Pagado",
                    "start_date": {"$gte": month_start, "$lt": next_month(month_start)}}},
        {"$group": {"_id": "$destination_city", "total_revenue": {"$sum": "$price"}}},
        {"$sort": {"total_revenue": -1}},
        {"$project": {"_id": 0, "destination_city": "$_id", "total_revenue": 1}},
    ]


# Req 8: top 5 de hoteles con más reservaciones en un país y su promedio de noches
def pipeline_top_hotels(country):
    return [
        {"$match": {"country": country}},
        {"$group": {"_id": "$hotel_name", "total_bookings": {"$sum": 1},
                    "average_stay_nights": {"$avg": "$stay_nights"}}},
        {"$sort": {"total_bookings": -1}},
        {"$limit": 5},
        {"$project": {"_id": 0, "hotel_name": "$_id", "total_bookings": 1, "average_stay_nights": 1}},
    ]


# Sample data
# USERS, DEMO_USER_ID, DESTINATIONS y TODAY vienen de Data/base_data.py
DEST_BY_NAME = {d["name"]: d for d in DESTINATIONS}

AMENITIES = [
    "Wi-Fi gratuito", "Desayuno incluido", "Alberca", "Gimnasio", "Spa", "Estacionamiento",
    "Pet friendly", "Room service", "Bar", "Vista al mar",
]
AIRLINES = [("Aeroméxico", "AM"), ("Volaris", "Y4"), ("Viva Aerobus", "VB")]
AIRLINE_PRICE_FACTOR = {"AM": 1.25, "Y4": 0.9, "VB": 0.85}
PAYMENT_METHODS = ["Tarjeta de crédito", "Tarjeta de débito", "PayPal", "Transferencia"]
ROOM_TYPES = ["Sencilla", "Doble", "Suite", "Familiar"]

# Con esto creo los nombres de hoteles
HOTEL_PREFIXES = ["Hotel", "Gran Hotel", "Posada", "Casa", "Suites", "Hacienda", "Villa", "Hostal"]
HOTEL_WORDS = [
    "del Sol", "Las Palmas", "Azul", "Real", "Colonial", "Los Arcos", "El Mirador", "La Fuente",
    "Paraíso", "Bugambilia", "Jacarandas", "Alameda", "San Carlos", "Los Pinos", "Luna", "Coral",
]

# Los datos se generan con random.Random y una instancia propia de Faker, con semilla fija
# (no se usa Faker.seed() global porque Cassandra ya lo usa)
SEED = 2026
TAX_RATE = 0.16          # IVA sobre vuelos + hotel
MIN_ROUTE_KM = 250       # no hay vuelos entre ciudades más cercanas (ni con el mismo aeropuerto)
DATA_START = datetime.datetime(2026, 6, 1)
DATA_END = datetime.datetime(2027, 6, 30)

HOTELS_PER_CITY = {"Cancún": 12, "Ciudad de México": 12}   # el resto de las ciudades: 8
POOL_PAIRS_PER_CITY = 10      # vuelos ida y vuelta generales hacia cada ciudad
RANDOM_RESERVATIONS = 456     # + 8 del usuario demo + 36 de octubre de 2026 = 500
ROUND_TRIP_RATE = 0.8         # 80 % ida y vuelta, 20 % solo ida

# Req 8: hoteles "estrella" (el primero de cada ciudad) con más peso, para que el top 5 sea claro
STAR_HOTEL_WEIGHTS = {"Cancún": 30, "Los Cabos": 24, "Ciudad de México": 19,
                      "Puerto Vallarta": 15, "Tulum": 12, "Oaxaca": 10}

# Req 7: reservaciones Pagado en octubre de 2026 por ciudad (+ Canceladas que no deben sumar)
OCTOBER_PAID = {"Cancún": 8, "Los Cabos": 7, "Puerto Vallarta": 6,
                "Ciudad de México": 5, "Mérida": 4, "Oaxaca": 3}
OCTOBER_CANCELLED = {"Cancún": 1, "Los Cabos": 1, "Puerto Vallarta": 1}

# Req 1 y 5: las 8 reservaciones del usuario demo (origen Guadalajara)
# (destino, salida, noches, estado, ida y vuelta)
DEMO_TRIPS = [
    ("Monterrey", datetime.datetime(2026, 7, 10, 8, 30), 3, "Pagado", True),         # pasada
    ("Playa del Carmen", datetime.datetime(2026, 9, 5, 7, 15), 5, "Pagado", True),   # pasada
    ("Mérida", datetime.datetime(2026, 12, 20, 9, 0), 4, "Pendiente", False),        # futura, no pagada
    ("Cancún", datetime.datetime(2027, 1, 14, 10, 45), 6, "Pagado", True),
    ("Ciudad de México", datetime.datetime(2027, 1, 22, 6, 30), 2, "Cancelado", True),
    ("Los Cabos", datetime.datetime(2027, 2, 11, 12, 0), 5, "Pagado", True),
    ("Oaxaca", datetime.datetime(2027, 3, 18, 7, 45), 4, "Pagado", True),
    ("Tulum", datetime.datetime(2027, 4, 8, 11, 20), 7, "Pagado", True),
]
DEMO_ORIGIN = "Guadalajara"


def next_month(month_start):
    """Primer día del mes siguiente."""
    return (month_start.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)


def midnight(date):
    return date.replace(hour=0, minute=0, second=0, microsecond=0)


def distance_km(city_a, city_b):
    """Distancia en línea recta (haversine) entre dos ciudades de DESTINATIONS."""
    a, b = DEST_BY_NAME[city_a], DEST_BY_NAME[city_b]
    la1, lo1, la2, lo2 = map(radians, (a["latitude"], a["longitude"], b["latitude"], b["longitude"]))
    d = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * asin(sqrt(d))


def valid_route(origin, destination):
    """Hay vuelo si las ciudades usan aeropuertos distintos y están a más de MIN_ROUTE_KM."""
    return (DEST_BY_NAME[origin]["airport_code"] != DEST_BY_NAME[destination]["airport_code"]
            and distance_km(origin, destination) >= MIN_ROUTE_KM)


def random_time(rng, day):
    """Hora de salida entre 06:00 y 21:55 del día dado."""
    return midnight(day) + datetime.timedelta(hours=rng.randint(6, 21), minutes=rng.randrange(0, 60, 5))


def new_destinations():
    return [{
        "_id": ObjectId(),
        "destination_id": d["destination_id"],
        "title": d["title"],
        "description": d["description"],
        "base_price": float(d["base_price"]),
    } for d in DESTINATIONS]


def hotel_amenities(rng, dest, city_index):
    others = [a for a in AMENITIES if a not in REQ4_AMENITIES]
    if dest["category"] != "playa":
        others.remove("Vista al mar")
    extra = rng.sample(others, rng.randint(1, 4))

    if dest["name"] == "Ciudad de México":
        # Req 4: 4 hoteles con las dos amenidades, 4 con solo una y 4 con ninguna
        if city_index < 4:
            chosen = list(REQ4_AMENITIES)
        elif city_index < 8:
            chosen = [REQ4_AMENITIES[city_index % 2]]
        else:
            chosen = []
    else:
        chosen = [a for a in REQ4_AMENITIES if rng.random() < 0.5]
    return chosen + extra


def new_hotels(rng, fake):
    hotels = []
    for dest in DESTINATIONS:
        city = dest["name"]
        total = HOTELS_PER_CITY.get(city, 8)
        names = rng.sample([f"{p} {w}" for p in HOTEL_PREFIXES for w in HOTEL_WORDS], total)
        for i, name in enumerate(names):
            if city == "Cancún":
                # Req 3: 7 hoteles con rating >= 4 y 5 por debajo
                rating = round(rng.uniform(4.0, 5.0), 1) if i < 7 else round(rng.uniform(3.0, 3.9), 1)
            else:
                rating = round(rng.uniform(3.0, 5.0), 1)
            price = dest["base_price"] * 0.25 * (0.6 + 0.4 * (rating - 3)) * rng.uniform(0.85, 1.15)
            hotels.append({
                "_id": ObjectId(),
                "hotel_name": f"{name} {city}",   # incluir la ciudad hace el nombre único
                "city": city,
                "rating": rating,
                "address": f"{fake.street_address()}, {city}",
                "price_per_night": float(round(price)),
                "amenities": hotel_amenities(rng, dest, i),
            })
    return hotels


def new_flight(rng, flights, origin, destination, departure, stops=None, airline=None):
    """Crea un vuelo, lo agrega a la lista flights y lo regresa."""
    stops = rng.choice([0, 0, 1]) if stops is None else stops
    airline_name, code = airline or rng.choice(AIRLINES)
    km = distance_km(origin, destination)
    minutes = round((km / 750 + 0.5 + 1.5 * stops) * 12) * 5   # múltiplo de 5 minutos
    price = (600 + km * 1.8) * AIRLINE_PRICE_FACTOR[code] * (0.85 ** stops) * rng.uniform(0.85, 1.2)
    flight = {
        "_id": ObjectId(),
        "flight_number": f"{code} {1000 + len(flights)}",   # ej. "Y4 1257"
        "airline": airline_name,
        "origin_city": origin,
        "destination_city": destination,
        "departure_time": departure,
        "arrival_time": departure + datetime.timedelta(minutes=minutes),
        "price": round(price, 2),
        "stops": stops,
    }
    flights.append(flight)
    return flight


def new_flight_pair(rng, flights, origin, destination, departure, nights, stops=None, airline=None):
    """Vuelo de ida y vuelo de regreso; el regreso sale 'nights' noches después de la llegada."""
    outbound = new_flight(rng, flights, origin, destination, departure, stops, airline)
    return_day = midnight(outbound["arrival_time"]) + datetime.timedelta(days=nights)
    inbound = new_flight(rng, flights, destination, origin, random_time(rng, return_day))
    return outbound, inbound


def pick_status(rng, start_date):
    """Viajes pasados: Pagado o Cancelado. Futuros: Pagado, Pendiente o Cancelado."""
    n = rng.random()
    if start_date < TODAY:
        return "Pagado" if n < 0.85 else "Cancelado"
    return "Pagado" if n < 0.6 else ("Pendiente" if n < 0.85 else "Cancelado")


def embedded_flight(flight):
    """Copia de los datos del vuelo que se guarda dentro de la reservación."""
    return {
        "flight_id": flight["_id"],
        "flight_number": flight["flight_number"],
        "airline": flight["airline"],
        "origin_city": flight["origin_city"],
        "destination_city": flight["destination_city"],
        "departure_time": flight["departure_time"],
        "arrival_time": flight["arrival_time"],
    }


def new_reservation(rng, user, hotel, outbound, inbound, round_trip, status):
    check_in = midnight(outbound["arrival_time"])
    check_out = midnight(inbound["departure_time"])   # mismo número de noches aunque sea solo ida
    stay_nights = (check_out - check_in).days
    trip = [outbound, inbound] if round_trip else [outbound]

    flights_price = round(sum(f["price"] for f in trip), 2)
    hotel_price = round(hotel["price_per_night"] * stay_nights, 2)
    taxes = round((flights_price + hotel_price) * TAX_RATE, 2)
    start_date = outbound["departure_time"]

    paid_at = None
    if status == "Pagado":
        # Se pagó entre 15 y 120 días antes de salir, y nunca después de TODAY
        paid_at = min(start_date - datetime.timedelta(days=rng.randint(15, 120)),
                      TODAY - datetime.timedelta(days=rng.randint(1, 30)))
        paid_at = random_time(rng, paid_at)

    return {
        "_id": ObjectId(),
        "customer_info": {"user_id": user["user_id"], "name": user["name"], "email": user["email"]},
        "flights": [embedded_flight(f) for f in trip],
        "accommodation": {"hotel_id": hotel["_id"], "check_in": check_in, "check_out": check_out,
                          "room_type": rng.choice(ROOM_TYPES)},
        "hotel_name": hotel["hotel_name"],
        "stay_nights": stay_nights,
        "price": round(flights_price + hotel_price + taxes, 2),
        "price_details": {"flights": flights_price, "hotel": hotel_price, "taxes": taxes},
        "destination_city": hotel["city"],
        "country": DEST_BY_NAME[hotel["city"]]["country"],
        "start_date": start_date,
        "payment_status": {"status": status, "method": rng.choice(PAYMENT_METHODS), "paid_at": paid_at},
    }


def bulk_insert(db):
    # Generadores propios: cada llamada produce exactamente los mismos datos (salvo los ObjectId)
    rng = random.Random(SEED)
    fake = Faker("es_MX")
    fake.seed_instance(SEED)

    destinations = new_destinations()
    hotels = new_hotels(rng, fake)
    hotels_by_city = {d["name"]: [h for h in hotels if h["city"] == d["name"]] for d in DESTINATIONS}

    # Req 8: el primer hotel de algunas ciudades es mucho más popular que el resto
    weights = {}
    for city, city_hotels in hotels_by_city.items():
        for i, h in enumerate(city_hotels):
            weights[h["_id"]] = STAR_HOTEL_WEIGHTS[city] if i == 0 and city in STAR_HOTEL_WEIGHTS  else rng.randint(1, 4)

    def pick_hotel(city=None):
        options = hotels_by_city[city] if city else hotels
        return rng.choices(options, weights=[weights[h["_id"]] for h in options])[0]

    flights = []
    pairs_by_city = {d["name"]: [] for d in DESTINATIONS}

    # Vuelos generales: pares ida y vuelta hacia cada ciudad, repartidos en todo el rango de fechas
    span_days = (DATA_END - DATA_START).days - 12
    for dest in DESTINATIONS:
        origins = [d["name"] for d in DESTINATIONS if valid_route(d["name"], dest["name"])]
        for _ in range(POOL_PAIRS_PER_CITY):
            day = DATA_START + datetime.timedelta(days=rng.randint(0, span_days))
            pairs_by_city[dest["name"]].append(new_flight_pair(
                rng, flights, rng.choice(origins), dest["name"], random_time(rng, day), rng.randint(2, 9)))

    # Req 2: Guadalajara -> Monterrey el 2026-12-15 (3 directos, 2 con escalas) y en otros días
    req2_day = datetime.datetime(2026, 12, 15)
    for airline in AIRLINES:
        pairs_by_city["Monterrey"].append(new_flight_pair(
            rng, flights, "Guadalajara", "Monterrey", random_time(rng, req2_day), rng.randint(2, 5), 0, airline))
    for stops in (1, 2):
        pairs_by_city["Monterrey"].append(new_flight_pair(
            rng, flights, "Guadalajara", "Monterrey", random_time(rng, req2_day), rng.randint(2, 5), stops))
    for day in (14, 16, 20):
        pairs_by_city["Monterrey"].append(new_flight_pair(
            rng, flights, "Guadalajara", "Monterrey", random_time(rng, datetime.datetime(2026, 12, day)),
            rng.randint(2, 5), 0))

    reservations = []
    other_users = USERS[1:]   # el usuario demo solo tiene sus 8 reservaciones de escenario

    # Req 1 y 5: reservaciones del usuario demo
    demo_user = USERS[0]
    for city, departure, nights, status, round_trip in DEMO_TRIPS:
        outbound, inbound = new_flight_pair(rng, flights, DEMO_ORIGIN, city, departure, nights)
        reservations.append(new_reservation(rng, demo_user, pick_hotel(city), outbound, inbound,
                                            round_trip, status))

    # Req 7: octubre de 2026, Pagado en 6 ciudades (+ algunas Canceladas que no deben sumar)
    for city, paid in OCTOBER_PAID.items():
        origins = [d["name"] for d in DESTINATIONS if valid_route(d["name"], city)]
        october_pairs = [new_flight_pair(
            rng, flights, rng.choice(origins), city,
            random_time(rng, datetime.datetime(2026, 10, rng.randint(1, 28))), rng.randint(2, 6))
            for _ in range(2)]
        pairs_by_city[city].extend(october_pairs)
        statuses = ["Pagado"] * paid + ["Cancelado"] * OCTOBER_CANCELLED.get(city, 0)
        for status in statuses:
            outbound, inbound = rng.choice(october_pairs)
            reservations.append(new_reservation(rng, rng.choice(other_users), pick_hotel(city),
                                                outbound, inbound, rng.random() < ROUND_TRIP_RATE, status))

    # Reservaciones generales: hotel según su popularidad y un vuelo hacia su ciudad
    for _ in range(RANDOM_RESERVATIONS):
        hotel = pick_hotel()
        outbound, inbound = rng.choice(pairs_by_city[hotel["city"]])
        reservations.append(new_reservation(
            rng, rng.choice(other_users), hotel, outbound, inbound,
            rng.random() < ROUND_TRIP_RATE, pick_status(rng, outbound["departure_time"])))

    db.destinations.insert_many(destinations)
    db.hotels.insert_many(hotels)
    db.flights.insert_many(flights)
    db.reservations.insert_many(reservations)

    print("Documentos insertados por colección:")
    print(f"  destinations   {len(destinations)}")
    print(f"  hotels         {len(hotels)}")
    print(f"  flights        {len(flights)}")
    print(f"  reservations   {len(reservations)}")


def init_mongo(db):
    """Crea las 4 colecciones y los 7 índices (si ya existen, no hace nada)."""
    log.info("Creating viajes collections and indexes")
    existing = db.list_collection_names()
    for name in COLLECTIONS:
        if name not in existing:
            db.create_collection(name)
    for collection, keys, options in INDEXES:
        db[collection].create_index(keys, **options)


def reset_data(db):
    """Vacía las 4 colecciones (conserva los índices) para volver a correr bulk_insert sin duplicar."""
    for name in COLLECTIONS:
        db[name].delete_many({})
    print("Colecciones vaciadas.")


# Entrada de datos (Enter = valor por defecto)

def ask_text(prompt, default):
    return input(f"{prompt} (vacío = {default}): ").strip() or default

def normalize(text):
    """'Cancún ' -> 'cancun' (sin acentos, minúsculas y sin espacios en los extremos)."""
    sin_acentos = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return sin_acentos.lower().strip()


# "cancun" -> "Cancún", "ciudad de mexico" -> "Ciudad de México", ...
CITY_LOOKUP = {normalize(d["name"]): d["name"] for d in DESTINATIONS}


def ask_city(prompt, default):
    """Pide una ciudad sin importar mayúsculas ni acentos y regresa su nombre exacto."""
    while True:
        city = CITY_LOOKUP.get(normalize(ask_text(prompt, default)))
        if city:
            return city
        print(f"Ciudad no reconocida. Opciones: {', '.join(d['name'] for d in DESTINATIONS)}")

AMENITY_LOOKUP = {normalize(a): a for a in AMENITIES}


def ask_amenities(default):
    """Pide amenidades separadas por coma, sin importar mayúsculas ni acentos."""
    print(f"Amenidades disponibles: {', '.join(AMENITIES)}")
    while True:
        text = ask_text("Amenidades separadas por coma", ", ".join(default))
        parts = [p for p in text.split(",") if p.strip()]
        unknown = [p.strip() for p in parts if normalize(p) not in AMENITY_LOOKUP]
        if not unknown:
            return [AMENITY_LOOKUP[normalize(p)] for p in parts]
        print(f"Amenidad no reconocida: {', '.join(unknown)}")


def ask_date(prompt, default):
    """Pide una fecha AAAA-MM-DD y regresa la medianoche de ese día."""
    while True:
        text = ask_text(f"{prompt} AAAA-MM-DD", default)
        try:
            return datetime.datetime.strptime(text, "%Y-%m-%d")
        except ValueError:
            print("Fecha no válida. Usa el formato AAAA-MM-DD, por ejemplo 2026-12-15.")


def ask_month(default):
    """Pide un mes AAAA-MM y regresa su primer día."""
    while True:
        text = ask_text("Mes AAAA-MM", default)
        try:
            return datetime.datetime.strptime(text, "%Y-%m")
        except ValueError:
            print("Mes no válido. Usa el formato AAAA-MM, por ejemplo 2026-10.")


def ask_user_id():
    """Muestra los usuarios de ejemplo y pide uno (Enter = usuario demo)."""
    print("\nUsuarios de ejemplo:")
    for user in USERS[:5]:
        demo = ", usuario demo" if user["user_id"] == DEMO_USER_ID else ""
        print(f"  - {user['user_id']} ({user['name']}{demo})")

    while True:
        text = input("\n**** user_id a usar (vacío = usuario demo): ").strip()
        if not text:
            return DEMO_USER_ID
        try:
            return uuid.UUID(text)
        except ValueError:
            print("user_id no válido, debe ser un UUID.")


def choose_reservation(db, user_id):
    """Req 1: lista las reservaciones del usuario y deja elegir una por número (Enter = la 1)."""
    docs = list(db.reservations.find(
        {"customer_info.user_id": user_id},
        {"destination_city": 1, "start_date": 1, "payment_status.status": 1},
    ).sort("start_date", 1))
    if not docs:
        print("El usuario no tiene reservaciones.")
        return None

    print(f"\nReservaciones del usuario {user_id}:")
    for i, doc in enumerate(docs, start=1):
        print(f"  {i}. ...{str(doc['_id'])[-6:]}  {doc['destination_city']:<22} "
              f"{doc['start_date']:%Y-%m-%d}  {doc['payment_status']['status']}")

    while True:
        text = input("\nNúmero de reservación (vacío = 1): ").strip() or "1"
        if text.isdigit() and 1 <= int(text) <= len(docs):
            return docs[int(text) - 1]["_id"]
        print(f"Escribe un número del 1 al {len(docs)}.")


# Impresión de resultados

MONEY_FIELDS = {"price", "price_per_night", "base_price", "total_revenue", "flights", "hotel", "taxes"}


def format_value(value, key=None):
    if value is None:
        return "-"
    if isinstance(value, datetime.datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, float):
        if key in MONEY_FIELDS:
            return f"${value:,.2f}"
        return str(round(value, 2))
    if isinstance(value, list):
        return ", ".join(format_value(v) for v in value)
    return str(value)


def get_field(doc, path):
    """Lee un campo anidado con notación de punto, ej. 'payment_status.status'."""
    for part in path.split("."):
        doc = doc.get(part) if isinstance(doc, dict) else None
    return doc

# Es una impresora genérica para las Req 2-8, que imprime un título, los campos de cada documento y un mensaje si no hay resultados
def print_docs(docs, titulo, fields, vacio):
    print(f"\n=== {titulo} ===")
    total = 0
    for doc in docs:
        total += 1
        etiqueta, campo = fields[0]
        print(f"{etiqueta}: {format_value(get_field(doc, campo), campo.split('.')[-1])}")
        for etiqueta, campo in fields[1:]:
            print(f"  - {etiqueta}: {format_value(get_field(doc, campo), campo.split('.')[-1])}")
        print()
    if total == 0:
        print(vacio)
    else:
        print(f"Total de registros: {total}")

# Es una impresora para la Req 1, que tiene un formato más bonito que print_docs
def print_itinerary(doc):
    print(f"\n=== Itinerario de la reservación: {doc['reservation_id']} ===")
    customer = doc["customer_info"]
    print(f"Cliente: {customer['name']} ({customer['email']})")
    print(f"  - Usuario: {customer['user_id']}")
    print("Vuelos:")
    for i, f in enumerate(doc["flights"], start=1):
        print(f"  {i}. {f['flight_number']} {f['airline']}: {f['origin_city']} -> {f['destination_city']}")
        print(f"     Sale: {format_value(f['departure_time'])}   Llega: {format_value(f['arrival_time'])}")
        print(f"     flight_id: {f['flight_id']}")
    acc = doc["accommodation"]
    print("Hospedaje:")
    print(f"  - hotel_id: {acc['hotel_id']}")
    print(f"  - Check-in: {acc['check_in']:%Y-%m-%d}   Check-out: {acc['check_out']:%Y-%m-%d}")
    print(f"  - Habitación: {acc['room_type']}")
    details = doc["price_details"]
    print("Precio:")
    for etiqueta, campo in [("Vuelos", "flights"), ("Hotel", "hotel"), ("Impuestos", "taxes")]:
        print(f"  - {etiqueta}: {format_value(details[campo], campo)}")
    print(f"  - Total: {format_value(doc['price'], 'price')}")


# Consultas

# Req 1
def get_itinerary(db, reservation_id):
    log.info(f"Retrieving itinerary for reservation: {reservation_id}")
    docs = list(db.reservations.aggregate(pipeline_itinerary(reservation_id)))
    if not docs:
        print("No se encontró la reservación.")
        return
    print_itinerary(docs[0])


# Req 2
def get_direct_flights(db, origin, destination, day):
    log.info(f"Retrieving direct flights {origin} -> {destination} on {day:%Y-%m-%d}")
    docs = list(db.flights.aggregate(pipeline_direct_flights(origin, destination, day)))
    print_docs(docs, f"Vuelos directos {origin} -> {destination} el {day:%Y-%m-%d}",
               [("Vuelo", "flight_number"), ("Aerolínea", "airline"), ("Sale", "departure_time"),
                ("Llega", "arrival_time"), ("Precio", "price")],
               "No se encontraron vuelos directos para esa ruta y fecha.")
    if not docs:
        suggest_dates(db, origin, destination, day)


def suggest_dates(db, origin, destination, day):
    """Si no hubo vuelos ese día, muestra las próximas fechas con vuelos directos en la ruta."""
    dates = list(db.flights.aggregate(pipeline_available_dates(origin, destination, day)))
    if not dates:
        print(f"Tampoco hay vuelos directos {origin} -> {destination} después del {day:%Y-%m-%d}.")
        return
    print(f"\nPróximas fechas con vuelos directos {origin} -> {destination}:")
    for d in dates:
        print(f"  - {d['date']}  ({d['flights']} vuelo{'s' if d['flights'] > 1 else ''})")


# Req 3
def get_hotels_by_rating(db, city):
    log.info(f"Retrieving hotels with rating >= 4 in {city}")
    docs = db.hotels.aggregate(pipeline_hotels_by_rating(city))
    print_docs(docs, f"Hoteles en {city} con rating >= 4 (del más barato al más caro)",
               [("Hotel", "hotel_name"), ("Rating", "rating"), ("Dirección", "address"),
                ("Precio por noche", "price_per_night")],
               "No se encontraron hoteles con rating >= 4 en esa ciudad.")


# Req 4
def get_hotels_by_amenities(db, city, amenities=REQ4_AMENITIES):
    log.info(f"Retrieving hotels in {city} with amenities {amenities}")
    docs = db.hotels.aggregate(pipeline_hotels_by_amenities(city, amenities))
    print_docs(docs, f"Hoteles en {city} con: {', '.join(amenities)}",
               [("Hotel", "hotel_name"), ("hotel_id", "hotel_id"), ("Amenidades", "amenities")],
               "No se encontraron hoteles con todas esas amenidades.")


# Req 5
def get_active_reservations(db, user_id):
    log.info(f"Retrieving active reservations for user: {user_id}")
    docs = db.reservations.aggregate(pipeline_active_reservations(user_id))
    print_docs(docs, f"Reservaciones activas (pagadas, después del {TODAY:%Y-%m-%d}) del usuario: {user_id}",
               [("Reservación", "reservation_id"), ("Destino", "destination_city"), ("Inicio", "start_date"),
                ("Estado", "payment_status.status"), ("Método", "payment_status.method"),
                ("Pagado el", "payment_status.paid_at")],
               "No se encontraron reservaciones activas para este usuario.")


# Req 6
def search_destinations(db, keyword):
    log.info(f"Searching destinations with keyword: {keyword}")
    docs = db.destinations.aggregate(pipeline_search_destinations(keyword))
    print_docs(docs, f"Destinos que contienen: {keyword}",
               [("Destino", "destination_id"), ("Título", "title"), ("Descripción", "description"),
                ("Precio base", "base_price")],
               "No se encontraron destinos con esa palabra.")


# Req 7
def get_monthly_revenue(db, month_start):
    log.info(f"Retrieving revenue by destination for {month_start:%Y-%m}")
    docs = db.reservations.aggregate(pipeline_monthly_revenue(month_start))
    print_docs(docs, f"Ingresos por destino en {month_start:%Y-%m} (reservaciones pagadas)",
               [("Destino", "destination_city"), ("Ingresos", "total_revenue")],
               "No hay reservaciones pagadas en ese mes.")


# Req 8
def get_top_hotels(db, country):
    log.info(f"Retrieving top 5 hotels in {country}")
    docs = db.reservations.aggregate(pipeline_top_hotels(country))
    print_docs(docs, f"Top 5 de hoteles más reservados en {country}",
               [("Hotel", "hotel_name"), ("Reservaciones", "total_bookings"),
                ("Promedio de noches", "average_stay_nights")],
               "No se encontraron reservaciones para ese país.")


# Análisis con explain()

def run_explain(db, collection, pipeline, hint=None):
    """explain del aggregate con executionStats; hint={'$natural': 1} fuerza a no usar índices."""
    command = {"aggregate": collection, "pipeline": pipeline, "cursor": {}}
    if hint is not None:
        command["hint"] = hint
    # db.command no hereda uuidRepresentation de la conexión; sin esto no puede codificar el UUID del Req 5
    return db.command({"explain": command, "verbosity": "executionStats"}, codec_options=db.codec_options)


def plan_stages(plan, stages, indexes):
    """Recorre el plan ganador (de arriba hacia abajo) y junta etapas e índices usados."""
    if not isinstance(plan, dict):
        return
    if "stage" in plan:
        stages.append(plan["stage"])
    if "indexName" in plan:
        indexes.append(plan["indexName"])
    for key in ("inputStage", "queryPlan"):
        plan_stages(plan.get(key), stages, indexes)
    for child in plan.get("inputStages", []):
        plan_stages(child, stages, indexes)


def summarize_plan(explain):
    """Saca del explain la etapa ganadora, el índice y las métricas de ejecución."""
    # Si todo el pipeline se resuelve en el motor de consultas el plan viene arriba;
    # si quedan etapas de agregación aparte, viene dentro de stages[0].$cursor
    cursor = explain
    pipeline_stages = []
    if "stages" in explain:
        cursor = explain["stages"][0]["$cursor"]
        pipeline_stages = [next(iter(s)) for s in explain["stages"][1:]]
    stages, indexes = [], []
    plan_stages(cursor["queryPlanner"]["winningPlan"], stages, indexes)
    stats = cursor["executionStats"]
    return {
        "plan": " > ".join(stages),
        "index": ", ".join(indexes) or "-",
        "memory_sort": "SORT" in stages or "$sort" in pipeline_stages,
        "nReturned": stats["nReturned"],
        "totalKeysExamined": stats["totalKeysExamined"],
        "totalDocsExamined": stats["totalDocsExamined"],
        "executionTimeMillis": stats["executionTimeMillis"],
    }


def explain_cases():
    """Consultas que se analizan, con los mismos valores por defecto del menú."""
    return [
        ("Req 2: Vuelos directos", "flights",
         pipeline_direct_flights("Guadalajara", "Monterrey", datetime.datetime(2026, 12, 15))),
        ("Req 3: Hoteles con rating >= 4 ordenados por precio", "hotels",
         pipeline_hotels_by_rating("Cancún")),
        ("Req 5: Reservaciones activas del usuario demo", "reservations",
         pipeline_active_reservations(DEMO_USER_ID)),
        ("Req 7: Ingresos por destino en 2026-10", "reservations",
         pipeline_monthly_revenue(datetime.datetime(2026, 10, 1))),
        ("Req 8: Top 5 de hoteles en México", "reservations",
         pipeline_top_hotels("México")),
    ]


def explain_queries(db):
    """Compara cada consulta con índice contra la misma consulta forzada a COLLSCAN."""
    rows = [("Plan", "plan"), ("Índice", "index"), ("SORT en memoria", "memory_sort"),
            ("nReturned", "nReturned"), ("totalKeysExamined", "totalKeysExamined"),
            ("totalDocsExamined", "totalDocsExamined"), ("executionTimeMillis", "executionTimeMillis")]
    for titulo, collection, pipeline in explain_cases():
        with_index = summarize_plan(run_explain(db, collection, pipeline))
        without_index = summarize_plan(run_explain(db, collection, pipeline, hint={"$natural": 1}))
        width = max(len(str(v)) for v in with_index.values()) + 3
        print(f"\n=== {titulo} ({collection}) ===")
        print(f"  {'':22}{'Con índice':<{width}}Sin índice ($natural)")
        for etiqueta, campo in rows:
            # Solo en el Req 3 se ordenan documentos; en el 7 y el 8 el $sort ordena los grupos
            if campo == "memory_sort" and not titulo.startswith("Req 3"):
                continue
            a, b = with_index[campo], without_index[campo]
            if isinstance(a, bool):
                a, b = ("Sí" if a else "No"), ("Sí" if b else "No")
            print(f"  {etiqueta:<22}{str(a):<{width}}{b}")
    print("\nCon pocos documentos executionTimeMillis casi no cambia; la diferencia se ve en "
          "totalKeysExamined y totalDocsExamined.")
