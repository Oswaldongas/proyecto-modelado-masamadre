import json
import logging

from faker import Faker
import pydgraph

from Data.base_data import DESTINATIONS, DEMO_USER_ID, TODAY, USERS

log = logging.getLogger(__name__)

schema = """
        # Usuario:
        user_id: string @index(hash) .
        name: string @index(exact, term) .
        mail: string .
        budget_category: string @index(exact) .
        follower_count: int @index(int) .
        created_at: datetime .

        # Destino:
        destination_id: string @index(hash) .
        country: string .
        category: string @index(exact) .
        latitude: float .
        longitude: float .

        # Publicacion:
        post_id: string .
        title: string .
        description: string .
        rating: float @index(float) .

        # Interes/Tag:
        tag_id: string .

        SIGUE_A: [uid] @reverse .
        VIAJO_CON: [uid] @reverse .
        INTERESADO_EN: [uid] @reverse .
        VISITO: [uid] @reverse .
        GUARDO_EN_DESEOS: [uid] @reverse .
        PUBLICO: [uid] @reverse .
        DIO_FAVORITO: [uid] @reverse .
        REFERENTE_A: [uid] @reverse .
        TIENE_TAG: [uid] @reverse .
        CERCANO_A: [uid] @reverse .
        CONECTA_CON: [uid] @reverse .

        type Usuario {
        user_id
        name
        mail
        budget_category
        follower_count
        created_at
        SIGUE_A
        VIAJO_CON
        INTERESADO_EN
        VISITO
        GUARDO_EN_DESEOS
        PUBLICO
        DIO_FAVORITO
        }

        type Destino {
            destination_id
            name
            country
            category
            latitude
            longitude
            TIENE_TAG
            CERCANO_A
            CONECTA_CON
        }

        type Publicacion {
            post_id
            title
            description
            rating
            created_at
            REFERENTE_A
        }

        type Interes {
            tag_id
            name
            category
        }
    """

# Req 1: Destinos visitados o guardados por usuarios con >= 2 intereses en común
QUERY_REQ1 = """
    query req1($user_id: string) {
      # Ubica al usuario base (índice hash) y guarda sus visitas e intereses en variables
      me as var(func: eq(user_id, $user_id)) {
        visited_by_me as VISITO          # Destinos ya visitados (para excluirlos después)
        my_interests as INTERESADO_EN    # Etiquetas de interés del usuario
      }
    
      # Parte desde sus intereses y navega en reversa (~) hacia otros usuarios
      var(func: uid(my_interests)) {
        ~INTERESADO_EN @filter(NOT uid(me)) {
          # Cuenta cuántos intereses de cada candidato coinciden con my_interests
          shared_cnt as count(INTERESADO_EN @filter(uid(my_interests)))
        }
      }
    
      # Filtra usuarios afines (>= 2 intereses en común) y recolecta destinos nuevos
      similar_users as var(func: uid(shared_cnt)) @filter(ge(val(shared_cnt), 2)) {
        rec_visito as VISITO @filter(NOT uid(visited_by_me))
        rec_deseos as GUARDO_EN_DESEOS @filter(NOT uid(visited_by_me))
      }
    
      # Bloque de salida: devuelve los destinos sugeridos y quiénes los respaldan
      recomendaciones(func: uid(rec_visito, rec_deseos)) {
        destination_id
        name
        country
        category
        users_visito: ~VISITO @filter(uid(similar_users)) { uid }
        users_deseos: ~GUARDO_EN_DESEOS @filter(uid(similar_users)) { uid }
      }
    }
    """

# Req 2: Influenciadores (> 100 seguidores) a >= 3 saltos con likes de 2do grado
QUERY_REQ2 = """
    query req2($user_id: string) {
      # Nodo origen: conexiones directas del usuario
      me as var(func: eq(user_id, $user_id)) {
        s1 as SIGUE_A
        v1 as VIAJO_CON
      }
      # 1er grado (1 salto): excluye al usuario base para evitar ciclos
      h1 as var(func: uid(s1, v1)) @filter(NOT uid(me)) {
        s2 as SIGUE_A
        v2 as VIAJO_CON
      }
      # 2do grado (2 saltos): captura publicaciones con like y avanza al 3er salto
      h2 as var(func: uid(s2, v2)) @filter(NOT uid(me, h1)) {
        liked_posts as DIO_FAVORITO
        s3 as SIGUE_A
        v3 as VIAJO_CON
      }
      # 3er grado (3 saltos)
      h3 as var(func: uid(s3, v3)) @filter(NOT uid(me, h1, h2)) {
        s4 as SIGUE_A
        v4 as VIAJO_CON
      }
      # 4to grado (4 saltos)
      h4 as var(func: uid(s4, v4)) @filter(NOT uid(me, h1, h2, h3))

      # Influenciadores (> 100 seguidores) a 3 saltos con posts likeados por h2
      hop3(func: uid(h3)) @filter(gt(follower_count, 100)) {
        user_id
        name
        follower_count
        PUBLICO @filter(uid(liked_posts)) {
          post_id
          title
          REFERENTE_A {
            destination_id
            name
          }
        }
      }

      # Influenciadores (> 100 seguidores) a 4 saltos con posts likeados por h2
      hop4(func: uid(h4)) @filter(gt(follower_count, 100)) {
        user_id
        name
        follower_count
        PUBLICO @filter(uid(liked_posts)) {
          post_id
          title
          REFERENTE_A {
            destination_id
            name
          }
        }
      }
    }
    """

# Req 3: Rutas indirectas con escala entre origen y destino (rating >= 4.0)
QUERY_REQ3 = """
    query req3($origin_id: string, $dest_id: string) {
      # Ubica la ciudad de salida
      origen(func: eq(destination_id, $origin_id)) {
        destination_id
        name
        # Primer salto: ciudades escala + facetas de transporte y calificación
        CONECTA_CON @facets(transport_type, rating) {
          destination_id
          name
          # Segundo salto: conexiones desde la escala que llegan al destino final
          CONECTA_CON @facets(transport_type, rating) @filter(eq(destination_id, $dest_id)) {
            destination_id
            name
          }
        }
      }
    }
    """

# Req 4: Sugerencias de compañeros (no amigos directos, mismo destino/mes o >= 2 amigos en común)
QUERY_REQ4 = """
    query req4($user_id: string) {
      # Obtiene contactos directos y destinos visitados (con la faceta month) del usuario
      me(func: eq(user_id, $user_id)) {
        uid
        f1 as SIGUE_A
        f2 as VIAJO_CON
        f3 as ~VIAJO_CON
        my_visits as VISITO @facets(month) {
          destination_id
          name
        }
      }

      # Unifica todo el círculo directo en una sola variable
      direct as var(func: uid(f1, f2, f3))

      # Evalúa al resto de usuarios excluyendo a me y a sus contactos directos
      candidates(func: type(Usuario)) @filter(NOT uid(me, direct)) {
        user_id
        name
        # Conexiones compartidas con el círculo directo (para contar amigos en común)
        sigue_direct: SIGUE_A @filter(uid(direct)) { uid }
        seguido_por_direct: ~SIGUE_A @filter(uid(direct)) { uid }
        viajo_direct: VIAJO_CON @filter(uid(direct)) { uid }
        # Filtra solo los destinos que también visitó me, trayendo su faceta month
        VISITO @facets(month) @filter(uid(my_visits)) {
          destination_id
          name
        }
      }
    }
    """

# Req 5: Destinos cercanos (< 100 km), misma categoría y al menos 1 interés en común
QUERY_REQ5 = """
    query req5($dest_id: string) {
      # Ubica el destino de referencia, su categoría y sus etiquetas
      base(func: eq(destination_id, $dest_id)) {
        destination_id
        name
        category
        TIENE_TAG {
          name
        }
        # Recorre destinos vecinos leyendo la distancia_km guardada en la arista
        CERCANO_A @facets(distancia_km) {
          destination_id
          name
          category
          TIENE_TAG {
            name
          }
        }
      }
    }
    """

# Req 6: Camino más corto entre dos usuarios por SIGUE_A o VIAJO_CON
QUERY_REQ6 = """
    query req6($from_id: string, $to_id: string) {
      # Localiza ambos extremos de la búsqueda
      A as var(func: eq(user_id, $from_id))
      B as var(func: eq(user_id, $to_id))

      # Algoritmo nativo shortestPath recorriendo únicamente SIGUE_A o VIAJO_CON
      path as shortest(from: uid(A), to: uid(B)) {
        SIGUE_A
        VIAJO_CON
      }

      # Recupera los datos de cada viajero que forma parte de la ruta encontrada
      route(func: uid(path)) {
        uid
        user_id
        name
      }
    }
    """

# Req 7: Destinos en tendencia en la red de 1er y 2do grado
QUERY_REQ7 = """
    query req7($user_id: string) {
      # Usuario base y sus conexiones directas
      me as var(func: eq(user_id, $user_id)) {
        f1 as SIGUE_A
        f2 as VIAJO_CON
      }
      # 1er grado (h1): captura sus destinos visitados/deseados y avanza un salto
      h1 as var(func: uid(f1, f2)) @filter(NOT uid(me)) {
        d1_v as VISITO
        d1_w as GUARDO_EN_DESEOS
        s1 as SIGUE_A
        s2 as VIAJO_CON
      }
      # 2do grado (h2): amigos de amigos (sin repetir me ni h1) y sus destinos
      h2 as var(func: uid(s1, s2)) @filter(NOT uid(me, h1)) {
        d2_v as VISITO
        d2_w as GUARDO_EN_DESEOS
      }

      # Reúne todos los destinos con actividad y desglosa interacciones por grado (~)
      trending(func: uid(d1_v, d1_w, d2_v, d2_w)) {
        destination_id
        name
        country
        h1_v: ~VISITO @filter(uid(h1)) { uid }
        h1_w: ~GUARDO_EN_DESEOS @filter(uid(h1)) { uid }
        h2_v: ~VISITO @filter(uid(h2)) { uid }
        h2_w: ~GUARDO_EN_DESEOS @filter(uid(h2)) { uid }
      }
    }
    """

# Req 8: Comunidades con mismo presupuesto y >= 3 destinos en común con el mismo estilo
QUERY_REQ8 = """
    query req8($user_id: string) {
      # Obtiene el presupuesto del usuario y guarda sus destinos visitados
      me(func: eq(user_id, $user_id)) {
        uid
        budget_category
        my_dests as VISITO
      }

      # Recorre todos los demás usuarios y trae solo los destinos en común con sus tags
      users(func: type(Usuario)) @filter(NOT uid(me)) {
        user_id
        name
        budget_category
        VISITO @filter(uid(my_dests)) {
          destination_id
          name
          TIENE_TAG {
            name
          }
        }
      }
    }
    """

def create_schema(client):
    log.info("Aplicando esquema e índices en Dgraph...")
    client.alter(pydgraph.Operation(schema= schema))


def init_dgraph(client):
    create_schema(client)


def reset_data(client):
    log.info("Limpiando datos y esquema previo en Dgraph...")
    client.alter(pydgraph.Operation(drop_all=True))
    create_schema(client)
    print("Grafo limpiado y esquema recreado.")


# Población de datos
def bulk_insert(client):
    fake = Faker("es_MX")
    fake.seed_instance(2026)

    nodes = []

    # Nodos Interes / Tag
    tag_categories = {
        "playa": "ambiente",
        "vida nocturna": "ambiente",
        "aventura": "actividad",
        "cultural": "estilo",
        "gastronomía": "estilo",
        "historia": "estilo",
        "senderismo": "actividad",
        "naturaleza": "ambiente",
    }
    all_tags = sorted({tag for d in DESTINATIONS for tag in d["tags"]})
    tag_blank = {}
    for idx, tag_name in enumerate(all_tags, start=1):
        bnode = f"_:tag_{idx}"
        tag_blank[tag_name] = bnode
        nodes.append({
            "uid": bnode,
            "dgraph.type": "Interes",
            "tag_id": f"TAG-{idx:02d}",
            "name": tag_name,
            "category": tag_categories.get(tag_name, "estilo"),
        })

    # Nodos Destino + aristas TIENE_TAG, CERCANO_A y CONECTA_CON
    dest_blank = {d["destination_id"]: f"_:dest_{d['destination_id']}" for d in DESTINATIONS}

    nearby_edges = {
        "DEST-CUN": [("DEST-PCM", 68.0), ("DEST-MID", 308.0)],
        "DEST-PCM": [("DEST-CUN", 68.0), ("DEST-TQO", 65.0)],
        "DEST-TQO": [("DEST-PCM", 65.0)],
        "DEST-QRO": [("DEST-SMA", 52.0), ("DEST-MEX", 215.0)],
        "DEST-SMA": [("DEST-QRO", 52.0), ("DEST-GDL", 285.0)],
        "DEST-GDL": [("DEST-PVR", 325.0), ("DEST-SMA", 285.0)],
        "DEST-PVR": [("DEST-GDL", 325.0)],
        "DEST-MID": [("DEST-CUN", 308.0)],
        "DEST-MEX": [("DEST-QRO", 215.0)],
    }

    route_edges = {
        "DEST-GDL": [
            ("DEST-MEX", "Avión", 4.7),
            ("DEST-QRO", "Autobús", 4.3),
            ("DEST-MTY", "Avión", 3.5),  # Calificación < 4.0
        ],
        "DEST-MEX": [
            ("DEST-GDL", "Avión", 4.7),
            ("DEST-CUN", "Avión", 4.8),
            ("DEST-OAX", "Autobús", 4.5),
            ("DEST-MID", "Avión", 4.6),
            ("DEST-PVR", "Avión", 4.4),
        ],
        "DEST-QRO": [
            ("DEST-GDL", "Autobús", 4.3),
            ("DEST-CUN", "Avión", 4.2),
            ("DEST-SMA", "Automóvil", 4.9),
        ],
        "DEST-MTY": [
            ("DEST-GDL", "Avión", 3.5),
            ("DEST-CUN", "Avión", 3.8),  # Calificación < 4.0
            ("DEST-SJD", "Avión", 4.5),
        ],
        "DEST-CUN": [
            ("DEST-MEX", "Avión", 4.8),
            ("DEST-QRO", "Avión", 4.2),
            ("DEST-PCM", "Van / Colectivo", 4.6),
            ("DEST-TQO", "Autobús", 4.5),
        ],
        "DEST-OAX": [("DEST-MEX", "Autobús", 4.5)],
        "DEST-MID": [("DEST-MEX", "Avión", 4.6)],
        "DEST-PVR": [("DEST-MEX", "Avión", 4.4)],
        "DEST-SMA": [("DEST-QRO", "Automóvil", 4.9)],
        "DEST-SJD": [("DEST-MTY", "Avión", 4.5)],
        "DEST-PCM": [("DEST-CUN", "Van / Colectivo", 4.6)],
        "DEST-TQO": [("DEST-CUN", "Autobús", 4.5)],
    }

    for d in DESTINATIONS:
        did = d["destination_id"]
        dest_node = {
            "uid": dest_blank[did],
            "dgraph.type": "Destino",
            "destination_id": did,
            "name": d["name"],
            "country": d["country"],
            "category": d["category"],
            "latitude": float(d["latitude"]),
            "longitude": float(d["longitude"]),
            "TIENE_TAG": [{"uid": tag_blank[t]} for t in d["tags"]],
        }

        if did in nearby_edges:
            dest_node["CERCANO_A"] = [
                {"uid": dest_blank[target], "CERCANO_A|distancia_km": dist}
                for target, dist in nearby_edges[did]
            ]

        if did in route_edges:
            dest_node["CONECTA_CON"] = [
                {
                    "uid": dest_blank[target],
                    "CONECTA_CON|transport_type": transport,
                    "CONECTA_CON|rating": rating,
                }
                for target, transport, rating in route_edges[did]
            ]

        nodes.append(dest_node)

    # 3. Nodos Usuario + relaciones
    user_ids = [str(u["user_id"]) for u in USERS]
    user_blank = {uid: f"_:user_{i}" for i, uid in enumerate(user_ids, start=1)}
    dest_ids = [d["destination_id"] for d in DESTINATIONS]

    fixed_interests = {
        user_ids[0]: ["playa", "gastronomía", "cultural"],       # Valeria (demo)
        user_ids[1]: ["playa", "aventura", "vida nocturna"],     # Diego (1er grado)
        user_ids[2]: ["cultural", "gastronomía", "historia"],    # Sofía (2do grado)
        user_ids[3]: ["playa", "gastronomía", "cultural"],       # Andrés (comunidad Req 8)
        user_ids[4]: ["aventura", "naturaleza", "playa"],        # Camila (influenciadora 4 saltos)
        user_ids[5]: ["playa", "gastronomía", "aventura"],       # Usuario 6
        user_ids[6]: ["cultural", "gastronomía", "playa"],       # Usuario 7
        user_ids[7]: ["playa", "cultural", "historia"],          # Usuario 8 (sugerido Req 4)
    }

    fixed_visits = {
        user_ids[0]: [("DEST-CUN", "2026-07"), ("DEST-MEX", "2026-03"), ("DEST-GDL", "2026-05")],
        user_ids[1]: [("DEST-PVR", "2026-08"), ("DEST-TQO", "2026-09")],
        user_ids[2]: [("DEST-OAX", "2026-04"), ("DEST-MID", "2026-10")],
        user_ids[3]: [("DEST-CUN", "2026-02"), ("DEST-MEX", "2026-06"), ("DEST-GDL", "2026-08"), ("DEST-SJD", "2026-09")],
        user_ids[4]: [("DEST-SJD", "2026-05"), ("DEST-TQO", "2026-07")],
        user_ids[5]: [("DEST-SJD", "2026-06"), ("DEST-TQO", "2026-08")],
        user_ids[6]: [("DEST-MID", "2026-03"), ("DEST-SJD", "2026-10")],
        user_ids[7]: [("DEST-CUN", "2026-07"), ("DEST-SMA", "2026-09")],
    }

    fixed_wishlist = {
        user_ids[0]: ["DEST-OAX", "DEST-SMA"],
        user_ids[1]: ["DEST-SJD", "DEST-MID", "DEST-TQO"],
        user_ids[2]: ["DEST-TQO", "DEST-SMA", "DEST-SJD"],
        user_ids[3]: ["DEST-PVR"],
        user_ids[5]: ["DEST-OAX", "DEST-PCM"],
        user_ids[6]: ["DEST-TQO"],
    }

    # Red de saltos: User 1 -> User 2 -> User 3 -> User 9 -> User 5
    fixed_follows = {
        user_ids[0]: [user_ids[1], user_ids[10]],
        user_ids[1]: [user_ids[2], user_ids[7]],
        user_ids[2]: [user_ids[8], user_ids[7]],
        user_ids[8]: [user_ids[4]],
        user_ids[10]: [user_ids[7]],
    }

    fixed_traveled_with = {
        user_ids[0]: [user_ids[1]],
        user_ids[1]: [user_ids[0], user_ids[2]],
        user_ids[2]: [user_ids[1]],
    }

    # Nodos Publicacion
    posts_data = [
        {
            "bnode": "_:post_1",
            "post_id": "POST-001",
            "author": user_ids[4],
            "dest": "DEST-TQO",
            "title": "Cenotes escondidos y selva en Tulum",
            "description": "Guía completa para recorrer la reserva de Sian Ka'an y los cenotes menos concurridos.",
            "rating": 4.9,
            "liked_by": [user_ids[2], user_ids[11], user_ids[12]],
        },
        {
            "bnode": "_:post_2",
            "post_id": "POST-002",
            "author": user_ids[4],
            "dest": "DEST-SJD",
            "title": "Ruta de aventura en Los Cabos",
            "description": "Buceo en Cabo Pulmo y recorrido en cuatrimoto por el desierto.",
            "rating": 4.8,
            "liked_by": [user_ids[2], user_ids[13]],
        },
        {
            "bnode": "_:post_3",
            "post_id": "POST-003",
            "author": user_ids[8],
            "dest": "DEST-OAX",
            "title": "Ruta del mezcal y gastronomía oaxaqueña",
            "description": "Los mejores mercados tradicionales y talleres de barro negro en Oaxaca.",
            "rating": 4.7,
            "liked_by": [user_ids[2], user_ids[14]],
        },
    ]

    for p in posts_data:
        nodes.append({
            "uid": p["bnode"],
            "dgraph.type": "Publicacion",
            "post_id": p["post_id"],
            "title": p["title"],
            "description": p["description"],
            "rating": p["rating"],
            "created_at": fake.date_time_between(start_date="-180d", end_date=TODAY).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "REFERENTE_A": [{"uid": dest_blank[p["dest"]]}],
        })

    user_posts = {}
    user_favorites = {}
    for p in posts_data:
        user_posts.setdefault(p["author"], []).append({"uid": p["bnode"]})
        for liker in p["liked_by"]:
            user_favorites.setdefault(liker, []).append({"uid": p["bnode"]})

    post_counter = len(posts_data) + 1
    for uid in user_ids[12:35]:
        p_bnode = f"_:post_{post_counter}"
        dest_pick = fake.random_element(dest_ids)
        nodes.append({
            "uid": p_bnode,
            "dgraph.type": "Publicacion",
            "post_id": f"POST-{post_counter:03d}",
            "title": f"Experiencia inolvidable en {dest_pick}",
            "description": fake.sentence(nb_words=12),
            "rating": round(fake.random_int(35, 50) / 10, 1),
            "created_at": fake.date_time_between(start_date="-300d", end_date=TODAY).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "REFERENTE_A": [{"uid": dest_blank[dest_pick]}],
        })
        user_posts.setdefault(uid, []).append({"uid": p_bnode})
        for liker in fake.random_elements(elements=user_ids[10:], length=2, unique=True):
            if liker != uid:
                user_favorites.setdefault(liker, []).append({"uid": p_bnode})
        post_counter += 1

    months_pool = [f"2026-{m:02d}" for m in range(1, 12)]

    for idx, u in enumerate(USERS):
        uid = str(u["user_id"])

        if idx in (4, 8):
            followers = 340 if idx == 4 else 185
        elif idx < 10:
            followers = fake.random_int(25, 95)
        else:
            followers = fake.random_int(15, 250)

        interests = fixed_interests.get(
            uid, fake.random_elements(elements=all_tags, length=3, unique=True)
        )

        if uid in fixed_visits:
            visits = fixed_visits[uid]
        else:
            chosen_dests = fake.random_elements(elements=dest_ids, length=fake.random_int(2, 4), unique=True)
            visits = [(d_id, fake.random_element(months_pool)) for d_id in chosen_dests]

        visited_set = {d_id for d_id, _ in visits}

        if uid in fixed_wishlist:
            wishes = fixed_wishlist[uid]
        else:
            remaining = [d_id for d_id in dest_ids if d_id not in visited_set]
            wishes = fake.random_elements(elements=remaining, length=2, unique=True)

        if uid in fixed_follows:
            follows = fixed_follows[uid]
        else:
            others = [other for other in user_ids if other != uid and other != user_ids[0]]
            follows = fake.random_elements(elements=others, length=fake.random_int(2, 4), unique=True)

        traveled = list(fixed_traveled_with.get(uid, []))
        if not traveled and idx >= 12:
            partner = user_ids[(idx + 1) % len(user_ids)]
            if partner != uid and partner != user_ids[0]:
                traveled = [partner]

        u_node = {
            "uid": user_blank[uid],
            "dgraph.type": "Usuario",
            "user_id": uid,
            "name": u["name"],
            "mail": u["email"],
            "budget_category": u["budget_category"],
            "follower_count": followers,
            "created_at": fake.date_time_between(start_date="-400d", end_date="-30d").strftime("%Y-%m-%dT%H:%M:%SZ"),
            "INTERESADO_EN": [{"uid": tag_blank[t]} for t in interests],
            "VISITO": [
                {"uid": dest_blank[d_id], "VISITO|month": m}
                for d_id, m in visits
            ],
            "GUARDO_EN_DESEOS": [{"uid": dest_blank[d_id]} for d_id in wishes],
            "SIGUE_A": [{"uid": user_blank[f_id]} for f_id in follows],
        }

        if traveled:
            u_node["VIAJO_CON"] = [{"uid": user_blank[t_id]} for t_id in traveled]
        if uid in user_posts:
            u_node["PUBLICO"] = user_posts[uid]
        if uid in user_favorites:
            u_node["DIO_FAVORITO"] = user_favorites[uid]

        nodes.append(u_node)

    txn = client.txn()
    try:
        txn.mutate(set_obj=nodes, commit_now=True)
        print(
            f"Nodos insertados en Dgraph: {len(nodes)} "
            f"(Usuarios: {len(USERS)}, Destinos: {len(DESTINATIONS)}, Tags: {len(all_tags)})"
        )
    finally:
        txn.discard()


# Para usar en la terminal:
def set_user_id(prompt_label="user_id a usar (vacío = usuario demo)"):
    print("\nUsuarios de ejemplo:")
    for u in USERS[:6]:
        print(f"  - {u['user_id']} ({u['name']} | {u['budget_category']})")

    valid_ids = {str(u["user_id"]) for u in USERS}
    while True:
        text = input(f"\n**** {prompt_label}: ").strip()
        if not text:
            return str(DEMO_USER_ID)
        if text in valid_ids:
            return text
        print("user_id no encontrado en los usuarios registrados.")


def select_destination_id(default_id="DEST-CUN", prompt_label="destination_id"):
    print("\nDestinos disponibles:")
    for d in DESTINATIONS:
        print(f"  - {d['destination_id']}: {d['name']} ({d['category']})")

    valid_ids = {d["destination_id"] for d in DESTINATIONS}
    while True:
        text = input(f"\n**** {prompt_label} (vacío = {default_id}): ").strip().upper()
        if not text:
            return default_id
        if text in valid_ids:
            return text
        print("destination_id no válido. Usa un código como DEST-CUN o DEST-GDL.")


def run_query(client, query, variables=None):
    txn = client.txn(read_only=True)
    try:
        res = txn.query(query, variables=variables or {})
        return json.loads(res.json)
    finally:
        txn.discard()



# Impresión de resultados al estilo de Cassandra
def print_results(titulo, rows, fields, vacio):
    print(f"\n=== {titulo} ===")
    if not rows:
        print(vacio)
        return
    for row in rows:
        etiqueta, clave = fields[0]
        print(f"{etiqueta}: {row[clave]}")
        for etiqueta, clave in fields[1:]:
            print(f"  - {etiqueta}: {row[clave]}")
        print()
    print(f"Total de registros: {len(rows)}")


# Requerimientos

# Req 1 (Opción 17)
def get_travel_recommendations(client, user_id):
    # Ejecuta la consulta DQL en transacción de solo lectura
    data = run_query(client, QUERY_REQ1, {"$user_id": str(user_id)})
    rows = []

    for dest in data.get("recomendaciones", []):
        # Usa un conjunto (set) para unir UIDs y evitar contar doble si alguien visitó y también guardó el lugar
        uids = {u["uid"] for u in dest.get("users_visito", []) + dest.get("users_deseos", [])}
        if uids:
            rows.append({
                "destino": f"{dest['name']} ({dest['destination_id']})",
                "info": f"{dest['country']} | {dest['category']}",
                "total": len(uids),
            })

    # Ordena de mayor a menor cantidad de viajeros afines (y alfabéticamente en caso de empate)
    rows.sort(key=lambda r: (-r["total"], r["destino"]))
    print_results(
        f"Recomendaciones de Viaje para {user_id}", rows,
        [("Destino", "destino"), ("País / Categoría", "info"), ("Viajeros afines que lo recomiendan", "total")],
        "No se encontraron recomendaciones con al menos 2 intereses en común.",
    )


# Req 2 (Opción 18)
def get_travel_influencers(client, user_id):
    data = run_query(client, QUERY_REQ2, {"$user_id": str(user_id)})
    rows = []

    # Revisa tanto los influenciadores a 3 saltos (hop3) como a 4 saltos (hop4)
    for saltos, bloque in [(3, "hop3"), (4, "hop4")]:
        for inf in data.get(bloque, []):
            # Extrae sin duplicados los destinos mencionados en sus publicaciones likeadas por el 2do grado
            destinos = sorted({
                d["destination_id"]
                for p in inf.get("PUBLICO", [])
                for d in p.get("REFERENTE_A", [])
            })
            # Solo incluye al influenciador si tiene al menos una publicación validada con destino
            if destinos:
                rows.append({
                    "usuario": f"{inf['name']} ({inf['user_id']})",
                    "seguidores": inf["follower_count"],
                    "saltos": f"{saltos} saltos",
                    "destinos": ", ".join(destinos),
                })

    print_results(
        f"Influenciadores de Viaje (>= 3 saltos) para {user_id}", rows,
        [("Influenciador", "usuario"), ("Seguidores", "seguidores"),
         ("Distancia", "saltos"), ("Destinos destacados", "destinos")],
        "No se encontraron influenciadores que cumplan los criterios.",
    )


# Req 3 (Opción 19)
def get_route_connections(client, origin_id="DEST-GDL", dest_id="DEST-CUN"):
    data = run_query(client, QUERY_REQ3, {"$origin_id": origin_id, "$dest_id": dest_id})
    rows = []

    # Recorre los dos niveles de salto: origen -> escala (stop) -> destino final (fin)
    for orig in data.get("origen", []):
        for stop in orig.get("CONECTA_CON", []):
            # Dgraph devuelve las facetas con el formato "NOMBRE_ARISTA|nombre_faceta"
            r1 = float(stop.get("CONECTA_CON|rating", 0))
            t1 = stop.get("CONECTA_CON|transport_type", "N/A")

            for fin in stop.get("CONECTA_CON", []):
                r2 = float(fin.get("CONECTA_CON|rating", 0))
                t2 = fin.get("CONECTA_CON|transport_type", "N/A")

                # Valida que ambos tramos de la ruta tengan calificación >= 4.0
                if r1 >= 4.0 and r2 >= 4.0:
                    rows.append({
                        "escala": f"{stop['destination_id']} - {stop['name']}",
                        "tramos": f"{t1} ({r1:.1f}) -> {t2} ({r2:.1f})",
                        "promedio": f"{(r1 + r2) / 2:.2f} / 5.0",
                    })

    print_results(
        f"Rutas con Escalas Populares: {origin_id} -> {dest_id}", rows,
        [("Escala", "escala"), ("Transporte y calificación", "tramos"), ("Promedio comunidad", "promedio")],
        "No se encontraron rutas indirectas con calificación >= 4.0 entre esos destinos.",
    )


# Req 4 (Opción 20)
def get_suggested_companions(client, user_id):
    data = run_query(client, QUERY_REQ4, {"$user_id": str(user_id)})
    me_list = data.get("me") or []
    if not me_list:
        print("Usuario no encontrado.")
        return
    me = me_list[0]

    # Crea un conjunto de tuplas (destino, mes) con los viajes del usuario base
    mis_viajes = {(v["destination_id"], v.get("VISITO|month")) for v in me.get("my_visits", [])}

    rows = []
    for cand in data.get("candidates", []):
        # Unifica en un set los amigos directos compartidos (evitando contar doble por distintas aristas)
        amigos = {
            u["uid"]
            for u in cand.get("sigue_direct", []) + cand.get("seguido_por_direct", []) + cand.get("viajo_direct", [])
        }
        # Detecta destinos visitados en exactamente el mismo mes que el usuario base
        coincidencias = sorted({
            v["destination_id"]
            for v in cand.get("VISITO", [])
            if (v["destination_id"], v.get("VISITO|month")) in mis_viajes
        })

        # Cumple si tiene >= 2 amigos en común O si coincidió en destino y mes
        if len(amigos) >= 2 or coincidencias:
            rows.append({
                "viajero": f"{cand['name']} ({cand['user_id']})",
                "amigos": len(amigos),
                "destinos": ", ".join(coincidencias) or "Ninguno",
            })

    # Prioriza candidatos con más amigos en común
    rows.sort(key=lambda r: (-r["amigos"], r["viajero"]))
    print_results(
        f"Sugerencias de Compañeros de Viaje para {user_id}", rows,
        [("Viajero", "viajero"), ("Amigos en común", "amigos"), ("Destinos mismo mes", "destinos")],
        "No se encontraron sugerencias de compañeros de viaje.",
    )


# Req 5 (Opción 21)
def get_nearby_destinations(client, dest_id="DEST-CUN"):
    data = run_query(client, QUERY_REQ5, {"$dest_id": dest_id})
    base_list = data.get("base", [])
    if not base_list:
        print("Destino no encontrado.")
        return

    base = base_list[0]
    tags_base = {t["name"] for t in base.get("TIENE_TAG", [])}
    rows = []

    for alt in base.get("CERCANO_A", []):
        # Lee la faceta distancia_km de la arista CERCANO_A
        dist = float(alt.get("CERCANO_A|distancia_km", 9999))
        tags_alt = [t["name"] for t in alt.get("TIENE_TAG", [])]

        # Filtra: distancia < 100 km, misma categoría y al menos 1 tag en común (intersección &)
        if dist < 100 and alt.get("category") == base.get("category") and (tags_base & set(tags_alt)):
            rows.append({
                "destino": f"{alt['name']} ({alt['destination_id']})",
                "categoria": alt["category"],
                "distancia": f"{dist:.1f} km",
                "tags": ", ".join(tags_alt),
            })

    print_results(
        f"Destinos Cercanos (< 100 km) a {base['name']}", rows,
        [("Destino alternativo", "destino"), ("Categoría", "categoria"),
         ("Distancia", "distancia"), ("Etiquetas", "tags")],
        "No hay destinos cercanos que compartan categoría y etiquetas.",
    )


# Req 6 (Opción 22)
def get_shortest_connection(client, from_id, to_id):
    data = run_query(client, QUERY_REQ6, {"$from_id": str(from_id), "$to_id": str(to_id)})
    # Diccionario auxiliar para traducir cada UID a su nombre y user_id
    nodos = {n["uid"]: n for n in data.get("route", [])}
    # Dgraph devuelve el orden exacto de la ruta en la llave especial "_path_"
    path_list = data.get("_path_") or []
    paso = path_list[0] if path_list else None

    rows = []
    # Recorre la cadena enlazada nodo por nodo hasta llegar al destino final
    while paso and paso["uid"] in nodos:
        info = nodos[paso["uid"]]
        if "VIAJO_CON" in paso:
            relacion, paso = "VIAJO_CON", paso["VIAJO_CON"][0]
        elif "SIGUE_A" in paso:
            relacion, paso = "SIGUE_A", paso["SIGUE_A"][0]
        else:
            relacion, paso = "DESTINO FINAL", None

        rows.append({
            "viajero": f"{info['name']} ({info['user_id']})",
            "relacion": relacion,
        })

    # El número de saltos es el total de nodos en la ruta menos 1
    print_results(
        f"Camino Más Corto ({max(len(rows) - 1, 0)} saltos): {from_id} -> {to_id}", rows,
        [("Viajero", "viajero"), ("Relación siguiente salto", "relacion")],
        "No existe una ruta de conexión entre ambos viajeros.",
    )


# Req 7 (Opción 23)
def get_trending_destinations(client, user_id):
    data = run_query(client, QUERY_REQ7, {"$user_id": str(user_id)})
    rows = []

    for d in data.get("trending", []):
        # Suma visitas + deseos de amigos directos (1er grado) y amigos de amigos (2do grado)
        g1 = len(d.get("h1_v", [])) + len(d.get("h1_w", []))
        g2 = len(d.get("h2_v", [])) + len(d.get("h2_w", []))
        if g1 + g2 > 0:
            rows.append({
                "destino": f"{d['name']} ({d['destination_id']}) - {d['country']}",
                "g1": g1,
                "g2": g2,
                "total": g1 + g2,
            })

    # Ordena por total acumulado y desempata dando prioridad a interacciones de 1er grado
    rows.sort(key=lambda r: (-r["total"], -r["g1"], r["destino"]))
    print_results(
        f"Destinos en Tendencia en la Red de {user_id}", rows,
        [("Destino", "destino"), ("Interacciones 1er grado", "g1"),
         ("Interacciones 2do grado", "g2"), ("Total acumulado", "total")],
        "No se encontraron interacciones en 1er y 2do grado.",
    )


# Req 8 (Opción 24)
def get_travel_communities(client, user_id):
    data = run_query(client, QUERY_REQ8, {"$user_id": str(user_id)})
    me_list = data.get("me") or []
    if not me_list:
        print("Usuario no encontrado.")
        return
    me = me_list[0]
    mi_presupuesto = me.get("budget_category")

    rows = []
    for peer in data.get("users", []):
        comunes = peer.get("VISITO", [])
        # Descarta rápido si tienen distinto presupuesto o menos de 3 destinos compartidos
        if peer.get("budget_category") != mi_presupuesto or len(comunes) < 3:
            continue

        # Cuenta cuántas veces aparece cada etiqueta entre los destinos visitados en común
        conteo_tags = {}
        for d in comunes:
            for t in d.get("TIENE_TAG", []):
                conteo_tags[t["name"]] = conteo_tags.get(t["name"], 0) + 1

        # Filtra las etiquetas que aparecen en al menos 3 destinos compartidos (mismo estilo)
        tags_estilo = sorted(t for t, c in conteo_tags.items() if c >= 3)
        if tags_estilo:
            # Conserva únicamente los destinos compartidos que pertenecen a ese estilo dominante
            destinos = [
                f"{d['destination_id']} ({d['name']})"
                for d in comunes
                if any(t["name"] in tags_estilo for t in d.get("TIENE_TAG", []))
            ]
            if len(destinos) >= 3:
                rows.append({
                    "viajero": f"{peer['name']} ({peer['user_id']})",
                    "presupuesto": peer["budget_category"],
                    "destinos": ", ".join(destinos),
                    "tags": ", ".join(tags_estilo),
                })

    print_results(
        f"Comunidades de Viaje Afines para {user_id}", rows,
        [("Viajero afín", "viajero"), ("Presupuesto", "presupuesto"),
         ("Destinos compartidos", "destinos"), ("Etiquetas coincidentes", "tags")],
        "No se encontraron usuarios afines con el mismo presupuesto y estilo.",
    )