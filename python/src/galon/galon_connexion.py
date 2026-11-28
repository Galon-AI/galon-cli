"""`galon login` sans clé : connexion de la CLI par le navigateur (lot ia-mcp-oauth, Roland 11/11/2026).

« Je veux facilité les tâches des humains. Pour ne pas voir des clés partout. » La CLI ouvre la page de consentement de
la console ; l'humain clique « Autoriser » ; la CLI range le jeton dans le fichier d'identifiants existant (0600).

Le protocole est celui des IA de code (aucun mécanisme de plus côté serveur) : découverte RFC 8414, enregistrement
dynamique RFC 7591 (client public), code d'autorisation + PKCE S256 avec redirection en BOUCLE LOCALE (RFC 8252 §7.3,
`http://127.0.0.1:<port>/callback`), indicateur de ressource RFC 8707 = l'API publique (`<base>/v1`) : le jeton n'ouvre
que l'API de la CLI, pas le serveur MCP, et inversement. Le code d'appareil (RFC 8628) n'est pas retenu : il
demanderait un point de terminaison de plus et un code à recopier ; la boucle locale suffit sur un poste avec
navigateur (`--no-browser` affiche l'adresse à ouvrir, `--with-key` reste possible pour les serveurs et la CI).

Bibliothèque standard seulement. Le transport HTTP, l'ouverture du navigateur et l'attente du retour sont INJECTABLES
(un banc les remplace) ; aucun secret n'est journalisé ni affiché.
"""
from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse as urlparse
import urllib.request
import uuid
import webbrowser

FORMAT = "galon.cli.oauth.v1"
NOM_CLIENT = "Galon CLI"
DELAI_RETOUR_S = 300
MARGE_EXPIRATION_S = 60


class ConnexionRefusee(RuntimeError):
    """La connexion n'a pas abouti : `code` stable, message sans secret."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


# ----------------------------------------------------------------------------------------------- transport
def http_json(methode, url, *, json_corps=None, formulaire=None, delai=30):
    """(statut, corps JSON) ; un refus HTTP rend son statut et son corps, jamais une exception muette."""
    donnees, entetes = None, {"Accept": "application/json", "User-Agent": "galon-cli-login/1"}
    if json_corps is not None:
        donnees, entetes["Content-Type"] = json.dumps(json_corps).encode(), "application/json"
    elif formulaire is not None:
        donnees = urlparse.urlencode(formulaire).encode()
        entetes["Content-Type"] = "application/x-www-form-urlencoded"
    requete = urllib.request.Request(url, data=donnees, method=methode, headers=entetes)
    try:
        with urllib.request.urlopen(requete, timeout=delai) as r:  # noqa: S310 — https vérifié par l'appelant
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except ValueError:
            return e.code, {}


def _b64(octets):
    return base64.urlsafe_b64encode(octets).rstrip(b"=").decode("ascii")


def pkce(alea=secrets.token_bytes):
    """(vérificateur, défi S256) — RFC 7636 ; le vérificateur ne quitte jamais la machine avant l'échange."""
    verificateur = _b64(alea(32))
    return verificateur, _b64(hashlib.sha256(verificateur.encode("ascii")).digest())


def origine(base):
    u = urlparse.urlsplit(base)
    return urlparse.urlunsplit((u.scheme, u.netloc, "", "", ""))


def ressource_api(base):
    return base.rstrip("/") + "/v1"


# ----------------------------------------------------------------------------------------------- retour du navigateur
class RetourLocal:
    """Le récepteur du retour : un serveur HTTP sur 127.0.0.1, port choisi par le système, UNE requête utile."""

    def __init__(self):
        self.resultat = {}
        self.pret = threading.Event()
        recepteur = self

        class Gestionnaire(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                u = urlparse.urlsplit(self.path)
                if u.path != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return
                recepteur.resultat = dict(urlparse.parse_qsl(u.query))
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write("Galon CLI: you can close this tab.\n".encode())
                recepteur.pret.set()

            def log_message(self, *_args):  # aucun journal : la requête porte le code
                return

        self.serveur = http.server.HTTPServer(("127.0.0.1", 0), Gestionnaire)
        self.adresse = "http://127.0.0.1:%d/callback" % self.serveur.server_address[1]

    def attendre(self, delai):
        fil = threading.Thread(target=self.serveur.serve_forever, daemon=True)
        fil.start()
        try:
            if not self.pret.wait(delai):
                raise ConnexionRefusee("login_timeout", "No answer from the browser in time: run galon login again.")
            return self.resultat
        finally:
            self.serveur.shutdown()
            self.serveur.server_close()


# ----------------------------------------------------------------------------------------------- l'adresse collée
INVITE_COLLER = ("Signing in on another device? Paste the full address the browser ends on here "
                 "(http://127.0.0.1:.../callback?...), then press Enter, or wait for the browser.")


def retour_colle(texte, adresse_retour):
    """PURE : les paramètres de l'adresse de retour COLLÉE (le navigateur était sur un autre appareil et n'a pas pu
    joindre 127.0.0.1), ou None si ce n'est pas l'adresse de CE retour (hôte, port et chemin exacts). L'état et
    l'émetteur sont jugés ensuite, comme pour le récepteur local."""
    texte = (texte or "").strip()
    if not texte or len(texte) > 8192:
        return None
    attendu = urlparse.urlsplit(adresse_retour)
    u = urlparse.urlsplit(texte)
    if u.scheme or u.netloc:
        if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost") or u.port != attendu.port \
                or u.path != attendu.path or u.username or u.password:
            return None
        requete = u.query
    else:
        requete = texte.lstrip("?")
    try:
        valeurs = dict(urlparse.parse_qsl(requete, strict_parsing=True))
    except ValueError:
        return None
    return valeurs if ("code" in valeurs or "error" in valeurs) and "state" in valeurs else None


def _premier_retour(recepteur, coller, delai, afficher):
    """Le premier des deux : le récepteur local (le navigateur sur CET appareil) ou l'adresse collée (un autre
    appareil). Une ligne qui n'est pas l'adresse de ce retour est refusée et la saisie continue."""
    fin = threading.Event()
    gagnant = {}

    def local():
        try:
            valeur = recepteur.attendre(delai)
        except ConnexionRefusee as e:
            valeur = e
        if not fin.is_set():
            gagnant.setdefault("valeur", valeur)
            fin.set()

    def saisie():
        while not fin.is_set():
            try:
                ligne = coller()
            except (EOFError, OSError, ValueError):
                return
            if ligne is None or ligne == "":
                return
            valeurs = retour_colle(ligne, recepteur.adresse)
            if valeurs is None:
                afficher("This is not the address of this login (it starts with %s). Paste it again, or wait."
                         % recepteur.adresse)
                continue
            gagnant.setdefault("valeur", valeurs)
            fin.set()
            pret = getattr(recepteur, "pret", None)
            if pret is not None:
                pret.set()                       # libère le récepteur local : il n'attend plus
            return

    threading.Thread(target=local, daemon=True).start()
    threading.Thread(target=saisie, daemon=True).start()
    if not fin.wait(delai + 5):
        raise ConnexionRefusee("login_timeout", "No answer from the browser in time: run galon login again.")
    valeur = gagnant["valeur"]
    if isinstance(valeur, ConnexionRefusee):
        raise valeur
    return valeur


# ----------------------------------------------------------------------------------------------- la connexion
def connecter(base, *, transport=http_json, ouvrir=webbrowser.open, recepteur=None, alea=secrets.token_bytes,
              horloge=time.time, afficher=print, navigateur=True, delai=DELAI_RETOUR_S, coller=None):
    """Le parcours complet ; rend les identifiants à ranger : {format, api_base, oauth: {...}} (aucune clé API)."""
    recepteur = recepteur or RetourLocal()
    statut, meta = transport("GET", origine(base) + "/.well-known/oauth-authorization-server")
    if statut != 200 or not isinstance(meta, dict) or "S256" not in (meta.get("code_challenge_methods_supported") or ()):
        raise ConnexionRefusee("login_unavailable",
                               "This Galon API does not offer browser login: use galon login --with-key.")
    statut, client = transport("POST", meta["registration_endpoint"],
                               json_corps={"client_name": NOM_CLIENT, "redirect_uris": [recepteur.adresse],
                                           "token_endpoint_auth_method": "none"})
    if statut != 201 or not isinstance(client, dict) or not client.get("client_id"):
        raise ConnexionRefusee("login_unavailable",
                               "Browser login is not available right now: use galon login --with-key.")
    verificateur, defi = pkce(alea)
    etat = _b64(alea(16))
    ressource = ressource_api(base)
    adresse = meta["authorization_endpoint"] + "?" + urlparse.urlencode({
        "response_type": "code", "client_id": client["client_id"], "redirect_uri": recepteur.adresse,
        "code_challenge": defi, "code_challenge_method": "S256", "state": etat, "resource": ressource})
    afficher("Open this page to connect the Galon CLI (nothing to copy back):\n  " + adresse)
    if navigateur:
        try:
            ouvrir(adresse)
        except Exception:  # noqa: BLE001 — l'adresse affichée suffit
            pass
    if coller is None:
        retour = recepteur.attendre(delai)
    else:
        # `--no-browser` (lot cli-bouton) : le navigateur est souvent sur un AUTRE appareil (ssh, serveur) ; son retour
        # vers 127.0.0.1 n'aboutit pas, la personne colle l'adresse où il s'arrête. Le récepteur local reste ouvert.
        afficher(INVITE_COLLER)
        retour = _premier_retour(recepteur, coller, delai, afficher)
    if retour.get("state") != etat:
        raise ConnexionRefusee("login_state_mismatch", "The browser answer does not match this login: try again.")
    if retour.get("iss") not in (None, meta.get("issuer")):
        raise ConnexionRefusee("login_issuer_mismatch", "The browser answer comes from another server: try again.")
    if retour.get("error"):
        raise ConnexionRefusee("login_denied", "Login denied in the browser.")
    statut, jeton = transport("POST", meta["token_endpoint"], formulaire={
        "grant_type": "authorization_code", "code": retour.get("code", ""), "client_id": client["client_id"],
        "redirect_uri": recepteur.adresse, "code_verifier": verificateur, "resource": ressource})
    if statut != 200 or not isinstance(jeton, dict) or not jeton.get("access_token"):
        raise ConnexionRefusee("login_failed", "The login could not be completed: run galon login again.")
    return identifiants(base, client["client_id"], meta["token_endpoint"], ressource, jeton, horloge())


def identifiants(base, client_id, token_endpoint, ressource, jeton, maintenant):
    return {"format": FORMAT, "api_base": base, "oauth": {
        "client_id": client_id, "token_endpoint": token_endpoint, "resource": ressource,
        "access_token": jeton["access_token"], "refresh_token": jeton.get("refresh_token", ""),
        "expires_at": int(maintenant) + int(jeton.get("expires_in") or 0), "scope": jeton.get("scope", "")}}


def jeton_courant(creds, *, transport=http_json, horloge=time.time):
    """(jeton d'accès, identifiants peut-être tournés) : rafraîchi (rotation) s'il expire dans la minute. Un refus du
    serveur (connexion révoquée dans « Apps connectées ») est un `ConnexionRefusee("not_logged_in")`."""
    oauth = (creds or {}).get("oauth") or {}
    if not oauth.get("access_token"):
        raise ConnexionRefusee("not_logged_in", "Not logged in: run galon login.")
    if horloge() < int(oauth.get("expires_at") or 0) - MARGE_EXPIRATION_S:
        return oauth["access_token"], creds
    statut, jeton = transport("POST", oauth["token_endpoint"], formulaire={
        "grant_type": "refresh_token", "refresh_token": oauth.get("refresh_token", ""),
        "client_id": oauth["client_id"], "resource": oauth["resource"]})
    if statut != 200 or not isinstance(jeton, dict) or not jeton.get("access_token"):
        raise ConnexionRefusee("not_logged_in", "This login was revoked or expired: run galon login again.")
    neuf = identifiants(creds["api_base"], oauth["client_id"], oauth["token_endpoint"], oauth["resource"], jeton,
                        horloge())
    return neuf["oauth"]["access_token"], neuf


def ecrire_identifiants(chemin, contenu):
    """Le fichier d'identifiants existant, réécrit en 0600 dans un dossier 0700, atomiquement (même règle que
    `galon.save_credentials`) : il n'existe jamais avec des droits plus larges."""
    dossier = os.path.dirname(chemin)
    os.makedirs(dossier, mode=0o700, exist_ok=True)
    if os.name != "nt":
        os.chmod(dossier, 0o700)
    temp = "%s.%s.tmp" % (chemin, uuid.uuid4().hex)
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(contenu, f)
            f.flush()
            os.fsync(f.fileno())
        if os.name != "nt":
            os.chmod(temp, 0o600)
        os.replace(temp, chemin)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise
    return chemin
