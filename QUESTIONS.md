# QUESTIONS

La spécification `event-registration-spec.md` (v1) a été reçue et appliquée. Les
points ci-dessous sont les interprétations retenues là où la spec laisse un choix,
ou les ambiguïtés à confirmer. Aucune règle supplémentaire n'a été inventée.

## Points à confirmer

1. **UC5 : événement non publié entre 404 et 409.**
   La spec dit à la fois « événement existant et publié (404, RG7) » (UC5), « on ne
   s'inscrit pas à un événement non publié, annulé ou déjà commencé » (RG10) et
   « 409 : ... événement commencé ou annulé » (§5). Choix retenu :
   - événement inexistant ou **brouillon** non visible de l'acteur → **404** ;
   - événement **annulé** ou **déjà commencé** → **409 `event_not_open`** ;
   - un organisateur ou un admin qui s'inscrit à son propre brouillon → **409
     `event_not_open`** (RG10, non publié).
   À confirmer : un événement annulé doit-il renvoyer 404 (non publié) ou 409
   (RG10 / §5) pour un utilisateur quelconque ?

2. **Valeurs stockées des rôles.** `utilisateur`, `eventmanager`, `admin`
   (libellés de la spec). À adapter si un autre format est attendu.

3. **Codes d'erreur 409.** La spec impose des 409 sans imposer de nom de code. En
   plus des 7 exceptions du prompt initial, 6 exceptions filles de
   `BusinessRuleViolation` ont été ajoutées pour couvrir la spec :
   - UC3 / RG2 : `email_already_used` ;
   - UC9 / RG24 : `event_cancelled` ;
   - UC9 / RG26 : `capacity_below_registrations` ;
   - UC9 / RG27 : `dates_locked_by_registrations` ;
   - UC15 / RG18 : `last_admin_cannot_demote` ;
   - UC15 / RG28 : `organizer_has_unfinished_events`.
   Format : `{"code": "...", "detail": "..."}`.

4. **Routes choisies (non imposées par la spec).**
   - `POST /api/auth/register/`, `POST /api/auth/login/`,
     `POST /api/auth/token/refresh/`
   - `GET|POST /api/events/`, `GET /api/events/mine/` (UC11),
     `GET|PUT|PATCH /api/events/<id>/` (pas de DELETE, RG8),
     `POST /api/events/<id>/status/`
   - `GET|POST /api/events/<id>/registrations/` (GET = UC12, POST = UC5)
   - `GET /api/registrations/` (UC6),
     `POST /api/registrations/<id>/cancel/` (UC7 et UC13 partagent l'endpoint)
   - `GET /api/admin/users/`, `PATCH /api/admin/users/<id>/` (UC14, UC15)
   Il n'y a pas d'endpoint `/me` ni de détail d'inscription : aucun UC ne les demande.

5. **Pagination.** `PageNumberPagination` avec 20 éléments par page, paramètre
   `?page=N`, réponse `{"count", "next", "previous", "results"}`. Ordres retenus :
   UC1 et UC11 par `start_at` croissant ; UC6 et UC12 par création décroissante ;
   UC14 par email. Ces ordres ne sont pas précisés par la spec (seul UC1 l'impose).

6. **RG27 « les dates ne sont plus modifiables ».** Une date est considérée modifiée
   si `start_at` ou `end_at` est fourni avec une valeur différente de la valeur
   actuelle. Modifier le titre, la description, le lieu ou la capacité (soumise à
   RG26) reste possible avec des inscriptions confirmées. `PUT` et `PATCH` sont
   acceptés pour UC9 (`PUT` exige les champs titre, début, fin, capacité).

7. **RG6 en modification (UC9).** La règle « début futur » et « fin > début » est
   appliquée seulement quand les dates changent. Une modification de titre d'un
   événement commencé ou terminé reste donc possible tant qu'il n'est pas annulé
   (RG24) et que la capacité reste ≥ inscriptions confirmées (RG26).

8. **UC9 par un admin.** La vérification RG17 porte sur l'organisateur de
   l'événement (`event.organizer`), pas sur l'admin qui effectue la modification.

9. **RG18.** Interprété comme : impossible de rétrograder un admin quand il est le
   seul admin restant (ce qui couvre « le dernier admin ne peut pas retirer son
   propre rôle admin »). Un admin peut se rétrograder si un autre admin existe.

10. **RG28 / H3.** « Événements non terminés » = événements du compte non annulés
    avec `end_at > now` (brouillons inclus), au moment du changement de rôle. La
    règle s'applique à toute cible égale à `utilisateur` (depuis `eventmanager` ou
    `admin`).

11. **Emails et mots de passe.** L'unicité de l'email (RG2) est vérifiée sans tenir
    compte de la casse ; l'email est stocké tel que fourni. La connexion utilise
    l'email exact enregistré. Les validateurs de mot de passe Django par défaut
    sont appliqués (mot de passe faible → 400). Les jetons JWT ont une durée
    limitée (accès 30 min, rafraîchissement 7 jours).

12. **RG22.** Seules les inscriptions confirmées passent en annulée lors de
    l'annulation d'un événement ; les inscriptions déjà annulées conservent leur
    auteur et leur date d'annulation d'origine. Les inscriptions confirmées
    reçoivent `cancelled_by = acteur` et `cancelled_at = maintenant`.

13. **H1 à H4** sont traitées comme acceptées (elles figurent dans la spec v1).

14. **`DB_ENGINE=sqlite`** reste une option de dépannage pour lancer les tests sans
    PostgreSQL ; la cible reste PostgreSQL. Le test de concurrence RG11
    (`events/tests/test_concurrency.py`) doit être validé sur PostgreSQL.

15. **`remaining_seats`** (UC2) = `capacity - inscriptions confirmées`. Le champ est
    aussi présent dans les réponses de liste et de création/modification
    d'événement, sans effet de bord.
