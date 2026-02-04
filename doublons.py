import xmlrpc.client
import logging
import os
import argparse
from typing import Dict, List, Tuple, Any, Optional

# ======================
# LOGGING
# ======================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def _normalize_base_url(url: str) -> str:
    """
    Odoo XML-RPC endpoints are at:
      <base>/xmlrpc/2/common
      <base>/xmlrpc/2/object

    If the user passes ".../odoo", we strip it.
    """
    url = url.strip().rstrip("/")
    if url.endswith("/odoo"):
        url = url[:-5]
    return url


def _chunked(seq: List[int], size: int) -> List[List[int]]:
    return [seq[i:i + size] for i in range(0, len(seq), size)]


def _connect(base_url: str, db: str, username: str, api_key: str):
    common = xmlrpc.client.ServerProxy(f"{base_url}/xmlrpc/2/common")
    try:
        uid = common.authenticate(db, username, api_key, {})
    except xmlrpc.client.Fault as fault:
        msg = (fault.faultString or "").lower()
        # Odoo renvoie souvent "database '<db>' does not exist"
        if "does not exist" in msg and "database" in msg:
            hint = (
                f"La base '{db}' n'existe pas côté Odoo.\n"
                f"Sur Odoo Online, le nom de base est souvent le sous-domaine. "
                f"Essaie: ODOO_DB='senedoo-keba' (ou un nom très proche)."
            )
            dbs = _try_list_databases(base_url)
            if dbs:
                hint += f"\nBases visibles via XML-RPC db.list: {', '.join(dbs[:30])}"
                if len(dbs) > 30:
                    hint += " …"
            raise RuntimeError(hint) from fault
        raise

    if not uid:
        raise RuntimeError("Échec authentification Odoo (db/user/api_key).")
    models = xmlrpc.client.ServerProxy(f"{base_url}/xmlrpc/2/object")
    return uid, models


def _try_list_databases(base_url: str) -> List[str]:
    """
    Tentative d'auto-diagnostic: certaines instances autorisent /xmlrpc/2/db -> list.
    Sur Odoo Online, ça peut être désactivé; on renvoie [] dans ce cas.
    """
    try:
        db_proxy = xmlrpc.client.ServerProxy(f"{base_url}/xmlrpc/2/db")
        res = db_proxy.list()
        if isinstance(res, list):
            return [str(x) for x in res]
    except Exception:
        return []
    return []


def _fetch_leads(
    *,
    models,
    db: str,
    uid: int,
    api_key: str,
    stage_names: List[str],
    types: List[str],
    require_partner: bool,
    only_active: bool,
    exclude_won_probability: bool,
    fields: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    domain: List[Tuple[str, str, Any]] = []
    if require_partner:
        domain.append(("partner_id", "!=", False))
    if types:
        domain.append(("type", "in", types))
    if only_active:
        domain.append(("active", "=", True))
    if exclude_won_probability:
        # Heuristique safe: ne touche pas aux leads "gagnés"
        domain.append(("probability", "<", 100))
    if stage_names:
        domain.append(("stage_id.name", "in", stage_names))

    # Important: pour inclure les archivés, il faut désactiver active_test
    ctx = {}
    if not only_active:
        ctx["active_test"] = False

    if not fields:
        fields = ["id", "name", "partner_id", "create_date", "stage_id", "probability", "active", "type"]

    return models.execute_kw(
        db,
        uid,
        api_key,
        "crm.lead",
        "search_read",
        [domain],
        {
            "fields": fields,
            "order": "create_date desc, id desc",
            "context": ctx,
        },
    )


def _detect_duplicates_keep_latest(leads: List[Dict[str, Any]]) -> Tuple[Dict[int, int], List[int]]:
    """
    Règle: pour chaque contact (partner_id), garder le lead le plus récent
    (la liste est déjà triée par create_date desc), archiver les autres.
    """
    keep_per_partner: Dict[int, int] = {}
    to_archive: List[int] = []

    for lead in leads:
        partner_id = lead["partner_id"][0]
        lead_id = lead["id"]
        if partner_id not in keep_per_partner:
            keep_per_partner[partner_id] = lead_id
        else:
            to_archive.append(lead_id)

    return keep_per_partner, to_archive


def _format_partner(partner_field) -> str:
    try:
        return f"{partner_field[1]} (id={partner_field[0]})"
    except Exception:
        return str(partner_field)


def _normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def _sanitize_phone(phone: str) -> str:
    """
    Fallback simple (Odoo a souvent phone_sanitized côté serveur).
    On garde chiffres et '+'.
    """
    if not phone:
        return ""
    phone = phone.strip()
    out = []
    for ch in phone:
        if ch.isdigit() or ch == "+":
            out.append(ch)
    return "".join(out)


def _model_has_fields(*, models, db: str, uid: int, api_key: str, model: str, fields: List[str]) -> Dict[str, bool]:
    """
    Permet d'éviter les erreurs si un champ n'existe pas.
    """
    try:
        info = models.execute_kw(db, uid, api_key, model, "fields_get", [fields], {"attributes": ["string"]})
        return {f: (f in info) for f in fields}
    except Exception:
        # Si fields_get échoue, on suppose les champs absents (mode safe)
        return {f: False for f in fields}


def _domain_or(conds: List[Tuple[str, str, Any]]) -> List[Any]:
    """
    Construit un OR Odoo : ['|','|',c1,c2,c3] etc.
    """
    if not conds:
        return []
    if len(conds) == 1:
        return [conds[0]]
    domain: List[Any] = []
    for _ in range(len(conds) - 1):
        domain.append("|")
    domain.extend(conds)
    return domain


def _is_access_denied_fault(fault: xmlrpc.client.Fault) -> bool:
    msg = (fault.faultString or "").lower()
    return (
        "n'êtes pas autorisé" in msg
        or "not allowed" in msg
        or "access" in msg and "denied" in msg
        or "forbidden" in msg
    )


def _raise_delete_rights_hint(fault: xmlrpc.client.Fault) -> None:
    # Message Odoo typique: "autorisé pour les groupes suivants : - Sales/Administrator"
    raise RuntimeError(
        "Odoo refuse la suppression (unlink) par manque de droits.\n"
        "Il faut un utilisateur avec le groupe **Sales/Administrator** (ou des droits équivalents sur crm.lead).\n\n"
        "Solutions:\n"
        "- Connecte-toi avec un compte Admin/Sales Administrator (ou demande à l'admin).\n"
        "- Ou dans Odoo: Paramètres → Utilisateurs → ton utilisateur → activer les droits CRM/Ventes en **Administrateur**.\n"
        "- Sinon, garde l’option archivage (recommandée si tu n’as pas ces droits).\n"
    ) from fault


def _fetch_similar_to_lead(
    *,
    models,
    db: str,
    uid: int,
    api_key: str,
    lead_id: int,
    stage_names: List[str],
    types: List[str],
    only_active: bool,
    exclude_won_probability: bool,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    Approche proche du bouton 'Pistes similaires' : on cherche les autres crm.lead
    qui partagent email/téléphone avec la piste courante.
    """
    # Champs optionnels (selon version/config)
    optional = ["email_normalized", "phone_sanitized", "email_from", "phone", "mobile", "partner_id", "stage_id", "type", "probability", "active", "create_date", "name"]
    has = _model_has_fields(models=models, db=db, uid=uid, api_key=api_key, model="crm.lead", fields=optional)
    fields = [f for f in optional if has.get(f, False)] or ["id", "name"]

    recs = models.execute_kw(db, uid, api_key, "crm.lead", "read", [[lead_id], fields])
    if not recs:
        raise RuntimeError(f"Piste introuvable: id={lead_id}")
    lead = recs[0]

    email = ""
    if has.get("email_normalized"):
        email = _normalize_email(lead.get("email_normalized"))
    if not email and has.get("email_from"):
        email = _normalize_email(lead.get("email_from"))

    phone = ""
    if has.get("phone_sanitized"):
        phone = _sanitize_phone(lead.get("phone_sanitized"))
    if not phone:
        raw_phone = ""
        if has.get("phone"):
            raw_phone = lead.get("phone") or ""
        if not raw_phone and has.get("mobile"):
            raw_phone = lead.get("mobile") or ""
        phone = _sanitize_phone(raw_phone)

    # Fallback: si l'email/téléphone sont vides sur la piste, essayer via le contact lié (partner_id)
    partner_id = None
    try:
        partner_id = (lead.get("partner_id") or [None])[0]
    except Exception:
        partner_id = None

    if partner_id and (not email or not phone):
        p_optional = ["email_normalized", "email", "phone_sanitized", "phone", "mobile"]
        p_has = _model_has_fields(models=models, db=db, uid=uid, api_key=api_key, model="res.partner", fields=p_optional)
        p_fields = [f for f in p_optional if p_has.get(f, False)]
        if p_fields:
            partners = models.execute_kw(db, uid, api_key, "res.partner", "read", [[int(partner_id)], p_fields])
            if partners:
                p = partners[0]
                if not email:
                    if p_has.get("email_normalized"):
                        email = _normalize_email(p.get("email_normalized"))
                    if not email and p_has.get("email"):
                        email = _normalize_email(p.get("email"))
                if not phone:
                    if p_has.get("phone_sanitized"):
                        phone = _sanitize_phone(p.get("phone_sanitized"))
                    if not phone and p_has.get("phone"):
                        phone = _sanitize_phone(p.get("phone"))
                    if not phone and p_has.get("mobile"):
                        phone = _sanitize_phone(p.get("mobile"))

    match_conds: List[Tuple[str, str, Any]] = []
    if email:
        if has.get("email_normalized"):
            match_conds.append(("email_normalized", "=", email))
        elif has.get("email_from"):
            match_conds.append(("email_from", "=", email))
    if phone:
        if has.get("phone_sanitized"):
            match_conds.append(("phone_sanitized", "=", phone))
        elif has.get("phone"):
            match_conds.append(("phone", "=", phone))

    if not match_conds:
        raise RuntimeError("Impossible de trouver des 'pistes similaires' : la piste n'a ni email ni téléphone.")

    base_domain: List[Any] = [("id", "!=", lead_id)]
    if types:
        base_domain.append(("type", "in", types))
    if only_active:
        base_domain.append(("active", "=", True))
    if exclude_won_probability:
        base_domain.append(("probability", "<", 100))
    if stage_names:
        base_domain.append(("stage_id.name", "in", stage_names))

    # AND (base_domain) avec OR(match_conds)
    domain = list(base_domain) + _domain_or(match_conds)

    # Important: pour inclure les archivés, il faut désactiver active_test
    ctx = {}
    if not only_active:
        ctx["active_test"] = False

    similars = models.execute_kw(
        db,
        uid,
        api_key,
        "crm.lead",
        "search_read",
        [domain],
        {
            "fields": ["id", "name", "partner_id", "create_date", "stage_id", "probability", "active", "type"],
            "order": "create_date desc, id desc",
            "context": ctx,
        },
    )

    return lead, similars


class _UnionFind:
    def __init__(self):
        self.parent: Dict[int, int] = {}

    def find(self, x: int) -> int:
        p = self.parent.get(x, x)
        if p != x:
            p = self.find(p)
            self.parent[x] = p
        return p

    def union(self, a: int, b: int) -> None:
        ra = self.find(a)
        rb = self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def _choose_keep_id(group: List[Dict[str, Any]], keep_mode: str, stage_seq_by_id: Optional[Dict[int, int]] = None) -> int:
    def sort_key(r: Dict[str, Any]):
        return (r.get("create_date") or "", r.get("id") or 0)

    if keep_mode == "with_contact":
        with_partner = [r for r in group if r.get("partner_id")]
        if with_partner:
            return sorted(with_partner, key=sort_key, reverse=True)[0]["id"]
        return sorted(group, key=sort_key, reverse=True)[0]["id"]

    if keep_mode == "last_stage":
        # "Dernière étape" = plus grande séquence crm.stage.sequence
        # En cas d'égalité (ou si séquence manquante), on garde le plus récent.
        stage_seq_by_id = stage_seq_by_id or {}

        def stage_seq(r: Dict[str, Any]) -> int:
            try:
                sid = (r.get("stage_id") or [None])[0]
                if sid:
                    return int(stage_seq_by_id.get(int(sid), -10**9))
            except Exception:
                pass
            return -10**9

        return sorted(group, key=lambda r: (stage_seq(r),) + sort_key(r), reverse=True)[0]["id"]

    # latest
    return sorted(group, key=sort_key, reverse=True)[0]["id"]


def _bulk_dedupe_by_email_phone(
    *,
    models,
    db: str,
    uid: int,
    api_key: str,
    stage_names: List[str],
    types: List[str],
    only_active: bool,
    exclude_won_probability: bool,
    keep_mode: str,
) -> Tuple[int, int, List[int], Dict[int, int]]:
    """
    Dédupe "similaires" sur un périmètre (souvent une étape), en reliant les leads
    qui partagent le même email OU le même téléphone.

    Retourne:
      - total_scanned
      - groups_count (groupes de taille >=2)
      - ids_to_remove (archive/supprime)
      - keep_by_root (root -> keep_id)
    """
    # Champs optionnels (selon version/config)
    optional = ["email_normalized", "phone_sanitized", "email_from", "phone", "mobile", "partner_id", "stage_id", "type", "probability", "active", "create_date", "name"]
    has = _model_has_fields(models=models, db=db, uid=uid, api_key=api_key, model="crm.lead", fields=optional)
    fields = [f for f in optional if has.get(f, False)]
    # fallback minimal si jamais
    if not fields:
        fields = ["id", "name", "create_date", "stage_id", "partner_id", "type", "active"]

    leads = _fetch_leads(
        models=models,
        db=db,
        uid=uid,
        api_key=api_key,
        stage_names=stage_names,
        types=types,
        require_partner=False,
        only_active=only_active,
        exclude_won_probability=exclude_won_probability,
        fields=fields,
    )

    # Précharger email/téléphone depuis les contacts liés (partner) pour les pistes qui n'ont pas ces champs
    partner_ids: List[int] = []
    for r in leads:
        try:
            pid = (r.get("partner_id") or [None])[0]
            if pid:
                partner_ids.append(int(pid))
        except Exception:
            continue
    partner_ids = sorted(set(partner_ids))

    p_email_by_id: Dict[int, str] = {}
    p_phone_by_id: Dict[int, str] = {}
    if partner_ids:
        p_optional = ["email_normalized", "email", "phone_sanitized", "phone", "mobile"]
        p_has = _model_has_fields(models=models, db=db, uid=uid, api_key=api_key, model="res.partner", fields=p_optional)
        p_fields = [f for f in p_optional if p_has.get(f, False)]
        if p_fields:
            # Lire en batch pour éviter N requêtes
            partners = models.execute_kw(db, uid, api_key, "res.partner", "read", [partner_ids], {"fields": p_fields})
            for p in partners or []:
                try:
                    pid = int(p.get("id"))
                except Exception:
                    continue
                email = ""
                if p_has.get("email_normalized"):
                    email = _normalize_email(p.get("email_normalized"))
                if not email and p_has.get("email"):
                    email = _normalize_email(p.get("email"))
                phone = ""
                if p_has.get("phone_sanitized"):
                    phone = _sanitize_phone(p.get("phone_sanitized"))
                if not phone and p_has.get("phone"):
                    phone = _sanitize_phone(p.get("phone"))
                if not phone and p_has.get("mobile"):
                    phone = _sanitize_phone(p.get("mobile"))
                if email:
                    p_email_by_id[pid] = email
                if phone:
                    p_phone_by_id[pid] = phone

    # Précharger la "position" des étapes (sequence) pour choisir "dernière étape"
    stage_ids: List[int] = []
    for r in leads:
        try:
            sid = (r.get("stage_id") or [None])[0]
            if sid:
                stage_ids.append(int(sid))
        except Exception:
            continue
    stage_ids = sorted(set(stage_ids))
    stage_seq_by_id: Dict[int, int] = {}
    if stage_ids:
        try:
            stages = models.execute_kw(
                db,
                uid,
                api_key,
                "crm.stage",
                "read",
                [stage_ids],
                {"fields": ["sequence", "name"]},
            )
            for s in stages:
                sid = int(s.get("id"))
                seq = int(s.get("sequence") or 0)
                stage_seq_by_id[sid] = seq
        except Exception:
            stage_seq_by_id = {}

    uf = _UnionFind()
    email_owner: Dict[str, int] = {}
    phone_owner: Dict[str, int] = {}

    def get_email(r: Dict[str, Any]) -> str:
        e = ""
        if has.get("email_normalized"):
            e = _normalize_email(r.get("email_normalized"))
        if not e and has.get("email_from"):
            e = _normalize_email(r.get("email_from"))
        if not e:
            try:
                pid = (r.get("partner_id") or [None])[0]
                if pid:
                    e = p_email_by_id.get(int(pid), "")
            except Exception:
                pass
        return e

    def get_phone(r: Dict[str, Any]) -> str:
        p = ""
        if has.get("phone_sanitized"):
            p = _sanitize_phone(r.get("phone_sanitized"))
        if not p:
            raw = ""
            if has.get("phone"):
                raw = r.get("phone") or ""
            if not raw and has.get("mobile"):
                raw = r.get("mobile") or ""
            p = _sanitize_phone(raw)
        if not p:
            try:
                pid = (r.get("partner_id") or [None])[0]
                if pid:
                    p = p_phone_by_id.get(int(pid), "")
            except Exception:
                pass
        return p

    # construire unions
    for r in leads:
        lid = int(r.get("id"))
        if not lid:
            continue
        e = get_email(r)
        p = get_phone(r)
        if not e and not p:
            continue
        if e:
            prev = email_owner.get(e)
            if prev:
                uf.union(prev, lid)
            else:
                email_owner[e] = lid
        if p:
            prev = phone_owner.get(p)
            if prev:
                uf.union(prev, lid)
            else:
                phone_owner[p] = lid

    # grouper par root
    groups: Dict[int, List[Dict[str, Any]]] = {}
    for r in leads:
        lid = int(r.get("id"))
        if not lid:
            continue
        e = get_email(r)
        p = get_phone(r)
        if not e and not p:
            continue
        root = uf.find(lid)
        groups.setdefault(root, []).append(r)

    keep_by_root: Dict[int, int] = {}
    ids_to_remove: List[int] = []
    groups_count = 0

    for root, group in groups.items():
        if len(group) < 2:
            continue
        groups_count += 1
        keep_id = _choose_keep_id(group, keep_mode, stage_seq_by_id=stage_seq_by_id)
        keep_by_root[root] = keep_id
        for r in group:
            lid = int(r.get("id"))
            if lid != keep_id:
                ids_to_remove.append(lid)

    # stable ordering
    ids_to_remove = sorted(set(ids_to_remove))
    return len(leads), groups_count, ids_to_remove, keep_by_root


def main():
    parser = argparse.ArgumentParser(
        description="Nettoyage doublons CRM (1 lead par contact) via XML-RPC Odoo Online/On-Prem.",
    )
    parser.add_argument("--url", default=os.getenv("ODOO_URL", "").strip(), help="Base URL, ex: https://xxx.odoo.com (sans /odoo).")
    parser.add_argument("--db", default=os.getenv("ODOO_DB", "").strip(), help="Nom de la base Odoo (db).")
    parser.add_argument("--username", default=os.getenv("ODOO_USERNAME", "").strip(), help="Login utilisateur Odoo.")
    parser.add_argument("--api-key", default=os.getenv("ODOO_API_KEY", "").strip(), help="Clé API (pas un mot de passe).")
    parser.add_argument("--lead-id", type=int, default=0, help="Nettoyer les 'Pistes similaires' d'une piste donnée (ex: 77702).")
    parser.add_argument(
        "--keep-id",
        type=int,
        default=0,
        help="En mode --lead-id: forcer l'ID exact à conserver (le reste sera archivé/supprimé).",
    )
    parser.add_argument(
        "--stage",
        action="append",
        dest="stages",
        default=[],
        help="Nom d'étape à cibler (répétable). Ex: --stage Nouveau. Par défaut: Nouveau + New.",
    )
    parser.add_argument(
        "--type",
        action="append",
        dest="types",
        default=[],
        help="Type(s) à inclure (répétable): lead, opportunity. Par défaut: lead (ou lead+opportunity en mode --lead-id).",
    )
    parser.add_argument(
        "--keep",
        choices=["this", "latest"],
        default="this",
        help="En mode --lead-id: garder 'this' (la piste demandée) ou 'latest' (la plus récente du groupe).",
    )
    parser.add_argument("--include-inactive", action="store_true", help="Inclure aussi les leads déjà archivés.")
    parser.add_argument("--include-won", action="store_true", help="Inclure les leads à probabilité 100 (déconseillé).")
    parser.add_argument("--apply", action="store_true", help="Appliquer: archive réellement les doublons. Sans --apply: dry-run.")
    parser.add_argument(
        "--dedupe-similars",
        action="store_true",
        help="Parcourt les leads du/des stage(s) donnés et supprime/archive les doublons 'similaires' (email/téléphone), en gardant 1 par groupe.",
    )
    parser.add_argument(
        "--bulk-keep",
        choices=["latest", "with_contact", "last_stage"],
        default="latest",
        help="En mode --dedupe-similars: règle pour choisir celui à garder dans chaque groupe.",
    )
    parser.add_argument(
        "--all-stages",
        action="store_true",
        help="En mode --dedupe-similars: ignore le filtre sur les étapes (inspecte toutes les étapes).",
    )
    parser.add_argument(
        "--delete",
        action="store_true",
        help="Supprimer (unlink) au lieu d'archiver. DANGEREUX: perte définitive (chatter/activités). Requiert aussi --apply.",
    )
    parser.add_argument(
        "--confirm-delete",
        default="",
        help="Garde-fou: pour autoriser --delete, passe exactement: --confirm-delete DELETE",
    )
    parser.add_argument("--batch-size", type=int, default=200, help="Taille des lots pour l'archivage XML-RPC.")
    parser.add_argument("--max-preview", type=int, default=20, help="Nombre max de doublons listés en aperçu.")
    args = parser.parse_args()

    # Defaults métiers
    if args.lead_id:
        # En mode "pistes similaires", on ne filtre pas par étape par défaut
        stage_names = args.stages
        types = args.types if args.types else ["lead", "opportunity"]
    else:
        # Par défaut on couvre aussi le libellé vu sur tes captures: "Nouveau Lead"
        stage_names = args.stages if args.stages else ["Nouveau Lead", "Nouveau", "New"]
        types = args.types if args.types else ["lead"]

    # En mode bulk, possibilité d'ignorer le filtre d'étape pour coller au bouton "Piste(s) similaire(s)"
    if args.dedupe_similars and args.all_stages:
        stage_names = []

    try:
        if not args.url or not args.db or not args.username or not args.api_key:
            raise RuntimeError(
                "Config manquante. Fournis --url/--db/--username/--api-key ou définis "
                "les variables ODOO_URL, ODOO_DB, ODOO_USERNAME, ODOO_API_KEY."
            )

        base_url = _normalize_base_url(args.url)
        uid, models = _connect(base_url, args.db, args.username, args.api_key)
        logging.info("Connexion Odoo réussie (XML-RPC)")

        if args.delete and (not args.apply or args.confirm_delete != "DELETE"):
            raise RuntimeError(
                "Suppression demandée mais non confirmée.\n"
                "Pour supprimer réellement, il faut: --apply --delete --confirm-delete DELETE\n"
                "Sinon, enlève --delete pour archiver (recommandé)."
            )

        # Mode A: nettoyer "Pistes similaires" d'une piste précise
        if args.lead_id:
            lead, similars = _fetch_similar_to_lead(
                models=models,
                db=args.db,
                uid=uid,
                api_key=args.api_key,
                lead_id=args.lead_id,
                stage_names=stage_names,
                types=types,
                only_active=not args.include_inactive,
                exclude_won_probability=not args.include_won,
            )

            logging.info(
                f"Piste de référence: {lead.get('id')} | {lead.get('name')} | "
                f"{_format_partner(lead.get('partner_id')) if lead.get('partner_id') else '(pas de contact)'}"
            )
            logging.warning(f"{len(similars)} pistes similaires trouvées (à traiter)")

            # Déterminer la piste à garder
            keep_id = args.lead_id
            if args.keep_id:
                # Autoriser uniquement si l'ID appartient au groupe (lead + similars)
                group_ids = {lead.get("id")} | {r.get("id") for r in similars}
                if args.keep_id not in group_ids:
                    raise RuntimeError(
                        f"--keep-id {args.keep_id} n'appartient pas au groupe de similitudes de {args.lead_id}. "
                        f"IDs possibles: {', '.join(str(x) for x in sorted(i for i in group_ids if i))}"
                    )
                keep_id = args.keep_id
            if args.keep == "latest":
                all_recs = [lead] + similars
                # tri safe: create_date desc, id desc (si absent, on fallback sur id)
                all_recs_sorted = sorted(
                    all_recs,
                    key=lambda r: (r.get("create_date") or "", r.get("id") or 0),
                    reverse=True,
                )
                keep_id = all_recs_sorted[0].get("id")

            to_archive = [r["id"] for r in similars if r.get("id") != keep_id]

            # Aperçu
            if args.max_preview > 0:
                preview = to_archive[: args.max_preview]
                if preview:
                    logging.info("Aperçu des pistes à archiver (id | contact | stage | created | type | name)")
                id_to = {r["id"]: r for r in similars}
                for lid in preview:
                    r = id_to.get(lid, {})
                    logging.info(
                        f"- {lid} | {_format_partner(r.get('partner_id'))} | "
                        f"{(r.get('stage_id') or ['?','?'])[1]} | {r.get('create_date')} | {r.get('type')} | {r.get('name')}"
                    )

            if not to_archive:
                logging.info("Rien à archiver (le groupe ne contient pas de doublon distinct). Terminé.")
                return

            logging.warning(f"On garde id={keep_id}. À archiver: {len(to_archive)}")

            if not args.apply:
                logging.info("DRY-RUN: aucune modification faite. Relance avec --apply pour archiver réellement.")
                return

            total = 0
            for batch in _chunked(to_archive, max(1, args.batch_size)):
                if args.delete:
                    try:
                        models.execute_kw(args.db, uid, args.api_key, "crm.lead", "unlink", [batch])
                    except xmlrpc.client.Fault as fault:
                        if _is_access_denied_fault(fault):
                            _raise_delete_rights_hint(fault)
                        raise
                else:
                    models.execute_kw(args.db, uid, args.api_key, "crm.lead", "write", [batch, {"active": False}])
                total += len(batch)
                action_word = "Supprimés" if args.delete else "Archivés"
                logging.info(f"{action_word}: {total}/{len(to_archive)}")

            logging.info("Nettoyage 'Pistes similaires' terminé.")
            return

        # Mode C: bulk dedupe "similaires" (email/téléphone) sur une étape/périmètre
        if args.dedupe_similars:
            scanned, groups_count, ids_to_remove, _ = _bulk_dedupe_by_email_phone(
                models=models,
                db=args.db,
                uid=uid,
                api_key=args.api_key,
                stage_names=stage_names,
                types=types if args.types else ["lead", "opportunity"],
                only_active=not args.include_inactive,
                exclude_won_probability=not args.include_won,
                keep_mode=args.bulk_keep,
            )

            logging.info(f"{scanned} pistes analysées (stages={stage_names})")
            logging.warning(f"{groups_count} groupes de similitude trouvés (taille>=2)")
            logging.warning(f"{len(ids_to_remove)} enregistrements à {'supprimer' if args.delete else 'archiver'}")

            if ids_to_remove and args.max_preview > 0:
                preview = ids_to_remove[: args.max_preview]
                logging.info("Aperçu des IDs concernés: " + ", ".join(str(x) for x in preview) + (" …" if len(ids_to_remove) > len(preview) else ""))

            if not ids_to_remove:
                logging.info("Aucun doublon 'similaire' à traiter. Terminé.")
                return

            if not args.apply:
                logging.info("DRY-RUN: aucune modification faite. Relance avec --apply pour agir réellement.")
                return

            total = 0
            for batch in _chunked(ids_to_remove, max(1, args.batch_size)):
                if args.delete:
                    try:
                        models.execute_kw(args.db, uid, args.api_key, "crm.lead", "unlink", [batch])
                    except xmlrpc.client.Fault as fault:
                        if _is_access_denied_fault(fault):
                            _raise_delete_rights_hint(fault)
                        raise
                else:
                    models.execute_kw(args.db, uid, args.api_key, "crm.lead", "write", [batch, {"active": False}])
                total += len(batch)
                action_word = "Supprimés" if args.delete else "Archivés"
                logging.info(f"{action_word}: {total}/{len(ids_to_remove)}")

            logging.info("Bulk déduplication 'similaires' terminée.")
            return

        # Mode B: 1 lead par contact (partner_id) dans les étapes demandées
        leads = _fetch_leads(
            models=models,
            db=args.db,
            uid=uid,
            api_key=args.api_key,
            stage_names=stage_names,
            types=types,
            require_partner=True,
            only_active=not args.include_inactive,
            exclude_won_probability=not args.include_won,
        )

        logging.info(f"{len(leads)} leads analysés (stages={stage_names})")

        keep_per_partner, to_archive = _detect_duplicates_keep_latest(leads)
        logging.warning(f"{len(to_archive)} doublons détectés (à archiver)")

        # Aperçu (utile en dry-run)
        if to_archive and args.max_preview > 0:
            id_to_lead = {l["id"]: l for l in leads}
            preview_ids = to_archive[: args.max_preview]
            logging.info("Aperçu des doublons (id | contact | stage | created | name)")
            for lid in preview_ids:
                l = id_to_lead.get(lid, {})
                logging.info(
                    f"- {lid} | {_format_partner(l.get('partner_id'))} | "
                    f"{(l.get('stage_id') or ['?','?'])[1]} | {l.get('create_date')} | {l.get('name')}"
                )

        if not to_archive:
            logging.info("Aucun doublon à archiver. Terminé.")
            return

        if not args.apply:
            logging.info("DRY-RUN: aucune modification faite. Relance avec --apply pour archiver réellement.")
            return

        # Archivage / suppression en lots
        total = 0
        for batch in _chunked(to_archive, max(1, args.batch_size)):
            if args.delete:
                try:
                    models.execute_kw(args.db, uid, args.api_key, "crm.lead", "unlink", [batch])
                except xmlrpc.client.Fault as fault:
                    if _is_access_denied_fault(fault):
                        _raise_delete_rights_hint(fault)
                    raise
            else:
                models.execute_kw(args.db, uid, args.api_key, "crm.lead", "write", [batch, {"active": False}])
            total += len(batch)
            action_word = "Supprimés" if args.delete else "Archivés"
            logging.info(f"{action_word}: {total}/{len(to_archive)}")

        if args.delete:
            logging.info("Doublons supprimés avec succès. Terminé.")
        else:
            logging.info("Doublons archivés avec succès. Terminé.")
    except Exception as e:
        logging.error(f"ERREUR : {e}", exc_info=True)


if __name__ == "__main__":
    main()
