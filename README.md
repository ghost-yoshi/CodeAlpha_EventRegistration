# Event Registration API

API REST Django / Django REST Framework pour gérer des événements et des inscriptions.
Implémentation de la spécification `event-registration-spec.md` (v1).

Le cœur de la logique métier d'inscription (partie B) est **volontairement laissé en
stubs** dans `events/services/` : voir `MES_TACHES.md`. Les points tranchés et les
questions restantes sont listés dans `QUESTIONS.md`.

## Stack

- Python 3.12+, Django 6, Django REST Framework
- PostgreSQL (docker compose), configuration par variables d'environnement
- Authentification JWT (SimpleJWT)
- Documentation OpenAPI (drf-spectacular)
- Tests : pytest-django

## Structure

```
config/                 réglages, URLs, WSGI/ASGI, pagination
accounts/               User (email + rôle), auth JWT, permissions de rôle, administration des comptes
events/
  models.py             Event, Registration (contraintes RG9, fin > début, capacité >= 1)
  exceptions.py         BusinessRuleViolation + exceptions métier + handler DRF -> 409
  permissions.py        RG4 (organisateur propriétaire / admin), RG13, RG16, RG20
  services/
    event_management.py partie A : UC1, UC2, UC6, UC8, UC9, UC11, UC12
    overlap.py          partie B (stub) : RG17
    registrations.py    partie B (stub) : UC5, UC7, UC13
    event_status.py     partie B (stub) : UC10
  tests/                tests partie A (verts) et partie B (marqueur `core`, rouges)
conftest.py             fixtures de test
docs/openapi.yaml       schéma OpenAPI généré
MES_TACHES.md           fonctions de la partie B à implémenter
QUESTIONS.md            questions et décisions
```

## Installation et lancement

Prérequis : Python 3.12+, Docker et Docker Compose.

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

docker compose up -d db
python manage.py migrate
python manage.py createsuperuser        # email + mot de passe (rôle admin)
python manage.py runserver
```

- API : http://127.0.0.1:8000/api/
- Swagger UI : http://127.0.0.1:8000/api/docs/
- Schéma OpenAPI : http://127.0.0.1:8000/api/schema/
- Admin Django : http://127.0.0.1:8000/admin/ (les trois modèles sont enregistrés)

Variables d'environnement : voir `.env.example` (`DJANGO_SECRET_KEY`,
`DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DATABASE_URL`, `POSTGRES_*`).

## Tests

Avec PostgreSQL (recommandé, notamment pour le test de concurrence RG11) :

```bash
pytest -m "not core"    # partie A : doit être vert
pytest -m core          # partie B : échoue tant que les stubs ne sont pas codés
pytest                  # tout
```

Pour une vérification rapide sans PostgreSQL :

```bash
DB_ENGINE=sqlite pytest -m "not core"
```

Note : le test de concurrence RG11 (`events/tests/test_concurrency.py`) doit tourner
sur PostgreSQL pour valider réellement le verrou `select_for_update`.

## Rôles

Rôle stocké sur le compte, cumulatif (RG1) : `utilisateur` ⊂ `eventmanager` ⊂ `admin`.
Un compte créé par l'inscription publique est toujours `utilisateur` (UC3).

## Endpoints

| Méthode | URL | UC | Accès |
|---|---|---|---|
| POST | `/api/auth/register/` | UC3 | visiteur (email + mot de passe) |
| POST | `/api/auth/login/` | UC4 | visiteur (email + mot de passe -> `access`, `refresh`) |
| POST | `/api/auth/token/refresh/` | UC4 | visiteur |
| GET | `/api/events/` | UC1 | visiteur : publiés non terminés, tri début croissant, paginé |
| POST | `/api/events/` | UC8 | eventmanager ou admin |
| GET | `/api/events/mine/` | UC11 | eventmanager ou admin (admin : tous), paginé |
| GET | `/api/events/<id>/` | UC2 | visiteur si publié, sinon organisateur ou admin (404 sinon) ; inclut `remaining_seats` |
| PUT/PATCH | `/api/events/<id>/` | UC9 | organisateur ou admin (RG4) — pas de suppression (RG8) |
| POST | `/api/events/<id>/status/` | UC10 | organisateur ou admin (RG4) |
| POST | `/api/events/<id>/registrations/` | UC5 | connecté (rôle min. utilisateur) |
| GET | `/api/events/<id>/registrations/` | UC12 | organisateur ou admin (RG16), paginé |
| GET | `/api/registrations/` | UC6 | connecté : ses inscriptions, paginé |
| POST | `/api/registrations/<id>/cancel/` | UC7 / UC13 | propriétaire (RG13), organisateur de l'événement ou admin (RG16, RG20) |
| GET | `/api/admin/users/` | UC14 | admin (RG1), paginé |
| PATCH | `/api/admin/users/<id>/` | UC15 | admin (RG1), corps `{"role": "utilisateur\|eventmanager\|admin"}` |

Statuts d'événement : `draft` (brouillon), `published` (publié), `cancelled` (annulé).
Statuts d'inscription : `confirmed` (confirmée), `cancelled` (annulée).

Listes paginées (UC1, UC6, UC11, UC12, UC14) : format standard DRF
`{"count", "next", "previous", "results"}`, 20 éléments par page, paramètre `?page=N`.

## Format des erreurs

- Violation d'une règle de gestion (`BusinessRuleViolation`) : HTTP **409**
  ```json
  {"code": "event_full", "detail": "L'événement est complet."}
  ```
  Codes : `event_not_open`, `already_registered`, `event_full`, `overlap_conflict`,
  `registration_already_cancelled`, `event_already_started`,
  `invalid_status_transition`, `email_already_used`, `event_cancelled`,
  `capacity_below_registrations`, `dates_locked_by_registrations`,
  `last_admin_cannot_demote`, `organizer_has_unfinished_events`.
- Données invalides : HTTP **400** (format DRF standard).
- Non authentifié : **401** ; droits insuffisants : **403** ; ressource inexistante
  ou non visible : **404**.

## Partie B (réservée au propriétaire)

Ne pas implémenter dans la partie A. Les signatures et docstrings sont dans :

- `events/services/overlap.py` : `intervals_overlap`,
  `user_has_conflict_as_organizer`, `user_has_conflict_as_participant` (RG17)
- `events/services/registrations.py` : `register_for_event` (UC5),
  `cancel_registration` (UC7, UC13)
- `events/services/event_status.py` : `change_event_status` (UC10)

Voir `MES_TACHES.md` pour l'ordre, les règles et les commandes de test.
