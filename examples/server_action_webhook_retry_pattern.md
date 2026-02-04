# Exemple — Pattern “webhook fiable” (pending/sent/failed + retry cron)

## Idée

Sur ton modèle (ex: `sale.order`), ajoute 3–4 champs Studio :

- `x_webhook_state` (selection) : `pending`, `sent`, `failed`
- `x_webhook_attempts` (integer)
- `x_webhook_last_error` (text)
- `x_webhook_last_sent_at` (datetime)

Puis :

1) Une automatisation à la création/mise à jour met `x_webhook_state = pending`
2) Une automatisation planifiée (cron) traite les `pending/failed` et envoie le webhook

## Action serveur (cron) — pseudo-code copiable

> À coller dans une action serveur appelée par une automatisation planifiée sur le bon modèle.

```python
import json
from datetime import datetime

WEBHOOK_URL = "https://example.com/webhook/odoo"
WEBHOOK_TOKEN = "change-me"
MAX_ATTEMPTS = 5

def _post(url, payload, headers):
    try:
        import requests
        r = requests.post(url, json=payload, headers=headers, timeout=10)
        return r.status_code, r.text
    except Exception:
        from urllib.request import Request, urlopen
        data = json.dumps(payload).encode("utf-8")
        req = Request(url, data=data, headers=headers, method="POST")
        with urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, body

domain = [
    ("x_webhook_state", "in", ["pending", "failed"]),
    ("x_webhook_attempts", "<", MAX_ATTEMPTS),
]

batch = env[model._name].search(domain, limit=200)
for rec in batch:
    rec.x_webhook_attempts = (rec.x_webhook_attempts or 0) + 1

    payload = {
        "event": "%s.sync" % rec._name,
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "record": {"model": rec._name, "id": rec.id, "display_name": rec.display_name},
        "idempotency_key": "%s:%s:sync" % (rec._name, rec.id),
    }

    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer %s" % WEBHOOK_TOKEN,
    }

    try:
        status, body = _post(WEBHOOK_URL, payload, headers)
        if int(status) >= 200 and int(status) < 300:
            rec.write({
                "x_webhook_state": "sent",
                "x_webhook_last_error": False,
                "x_webhook_last_sent_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"),
            })
        else:
            rec.write({
                "x_webhook_state": "failed",
                "x_webhook_last_error": "HTTP %s: %s" % (status, (body or "")[:200]),
            })
    except Exception as e:
        rec.write({
            "x_webhook_state": "failed",
            "x_webhook_last_error": "EXC: %s" % (str(e)[:200]),
        })
```

## Bonnes pratiques

- Limite le batch (ex: 200) pour éviter un cron trop long
- Ajoute une “idempotency_key” et gère-la côté récepteur
- N’envoie pas de données sensibles par défaut

