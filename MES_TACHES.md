# MES_TACHES — Partie B à implémenter

Les signatures et docstrings sont déjà en place dans `events/services/`. Ne pas
modifier les signatures sans le noter dans `QUESTIONS.md`. Tous les tests ci-dessous
portent le marqueur `core` et échouent tant que la fonction n'est pas codée.

Commandes à lancer depuis la racine du projet, avec PostgreSQL démarré
(`docker compose up -d db`). Sans PostgreSQL, préfixer par `DB_ENGINE=sqlite`
(non valable pour le test de concurrence RG11).

## Ordre conseillé

1. **`events.services.overlap.intervals_overlap(start_a, end_a, start_b, end_b)`**
   - Règle : RG17 — vrai si `début_A < fin_B` et `début_B < fin_A` ; deux événements
     qui s'enchaînent (fin de l'un = début de l'autre) ne se chevauchent pas.
   - Tests : `pytest -m core -k intervals_overlap`

2. **`events.services.overlap.user_has_conflict_as_organizer(user, start, end, exclude_event=None)`**
   - Règles : RG17 (sens création/modification d'un événement), utilisé par UC8 et
     UC9. Vrai si une inscription confirmée de `user` porte sur un événement non
     annulé dont l'intervalle chevauche `[start, end)` ; ignorer `exclude_event`.
   - Tests : `pytest -m core -k "organizer_conflict or create_event_overlap or create_event_back_to_back or update_event_overlap or update_event_dates_back_to_back"`

3. **`events.services.overlap.user_has_conflict_as_participant(user, event)`**
   - Règle : RG17 (sens inscription, UC5). Vrai si `user` organise un événement non
     annulé (brouillons inclus) dont l'intervalle chevauche celui de `event`.
   - Tests : `pytest -m core -k "participant_conflict or register_overlap"`

4. **`events.services.registrations.register_for_event(user, event)`**
   - Règles : UC5. La vue a déjà renvoyé 404 si l'événement n'existe pas ou est un
     brouillon non visible (RG7). Ordre dans le service : RG10 (événement publié,
     non annulé, non commencé, H2) -> RG9 (déjà confirmé) -> RG11 (capacité, verrou
     sur la ligne de l'événement dans une transaction atomique) -> RG17 (conflit
     participant).
   - Effet : crée une **nouvelle** inscription confirmée (RG12) ; une ancienne
     inscription annulée n'empêche pas la réinscription (RG15, RG21).
   - Exceptions : `EventNotOpen`, `AlreadyRegistered`, `EventFull`, `OverlapConflict`.
   - Tests : `pytest -m core -k "test_registration_flow or concurrency"` (le fichier
     `test_registration_flow.py` couvre UC5, UC7 et UC13 ; le test de concurrence
     RG11 est `events/tests/test_concurrency.py`, à lancer sur PostgreSQL).

5. **`events.services.registrations.cancel_registration(registration, actor)`**
   - Règles : UC7 et UC13. Les droits (RG13, RG16, RG20) sont déjà vérifiés par les
     permissions. Ordre : RG12 (déjà annulée) -> RG23 (événement déjà commencé).
   - Effet : `status=cancelled`, `cancelled_by=actor`, `cancelled_at=maintenant`
     (RG14, RG20). La réinscription reste possible (RG21).
   - Exceptions : `RegistrationAlreadyCancelled`, `EventAlreadyStarted`.
   - Tests : `pytest -m core -k "cancel or re_registration"`

6. **`events.services.event_status.change_event_status(event, target_status, actor)`**
   - Règles : UC10. Les droits (RG4) sont déjà vérifiés. RG24 : publier seulement si
     le début est encore futur ; annuler seulement avant le début (H1) ; un événement
     annulé ne change plus. RG22 : annuler l'événement annule en cascade ses
     inscriptions confirmées avec `cancelled_by=actor`, dans la même transaction.
   - Exception : `InvalidStatusTransition`.
   - Tests : `pytest -m core -k event_status`

## Vérification finale

```bash
pytest -m "not core"   # doit rester vert
pytest                 # doit devenir entièrement vert une fois la partie B codée
```
