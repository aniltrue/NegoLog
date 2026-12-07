"""
    Routes of the NegoLog Web API, grouped as Flask blueprints:

    - components: GET /api/agents, /api/loggers, /api/opponent-models, /api/pairing-schemes and POST <list>/check
    - domains: /api/domains (list, create, generate, remove, profiles, bid space, preview, save)
    - tournaments: /api/configurations and /api/tournaments (list, create / start, remove / stop)
    - system: the Web UI page and /api/folders/open
"""
from api.routes import components, domains, system, tournaments

BLUEPRINTS = [components.blueprint, domains.blueprint, tournaments.blueprint, system.blueprint]
