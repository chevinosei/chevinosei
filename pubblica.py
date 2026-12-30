"""Pubblica il prossimo Reel in coda. Uso: python pubblica.py prova|pubblica|programmato"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

HOST = os.environ.get("IG_HOST", "https://graph.facebook.com")
VERSIONE = "v26.0"
ATTESA = float(os.environ.get("IG_ATTESA", "20"))


def leggi(f):
    with open(f, encoding="utf-8") as h:
        return json.load(h)


def chiama(metodo, percorso, token, **dati):
    corpo = urllib.parse.urlencode(dati)
    url = f"{HOST}/{percorso}"
    if metodo == "GET" and corpo:
        url += "?" + corpo
    r = urllib.request.Request(url, method=metodo, data=corpo.encode() if metodo == "POST" else None,
                               headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(r, timeout=60) as x:
            return json.load(x)
    except urllib.error.HTTPError as e:
        testo = e.read().decode(errors="replace").replace(token, "***")
        raise SystemExit(f"Errore Instagram {e.code} su {percorso.split('?')[0]}: {testo}")


def raggiungibile(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as x:
            return x.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def indirizzi(file, cartella="video"):
    if os.environ.get("SITO"):
        return [f"{os.environ['SITO']}/{cartella}/{file}"]
    utente, repo = os.environ["GITHUB_REPOSITORY"].split("/")
    ramo = os.environ.get("GITHUB_REF_NAME", "main")
    return [f"https://{utente.lower()}.github.io/{repo}/{cartella}/{file}",
            f"https://raw.githubusercontent.com/{utente}/{repo}/{ramo}/{cartella}/{file}"]


def controlla_token(v, token):
    """Mostra scadenza e permessi del token. Non blocca se Meta non risponde."""
    try:
        d = chiama("GET", f"{v}/debug_token", token, input_token=token).get("data", {})
    except SystemExit:
        print("Scadenza del token: non verificabile.")
        return
    fine = d.get("expires_at")
    if fine == 0:
        print("Scadenza del token: mai")
    elif fine:
        print("Scadenza del token:", datetime.fromtimestamp(fine, timezone.utc).strftime("%d/%m/%Y"))
    else:
        print("Scadenza del token: non indicata.")
    if d.get("scopes") and "instagram_content_publish" not in d["scopes"]:
        raise SystemExit("Al token manca il permesso instagram_content_publish: va aggiunto nella configurazione.")


def norma(t):
    return " ".join((t or "").split())


def output(**kv):
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as h:
            for k, v in kv.items():
                h.write(f"{k}={v}\n")


def main(modo):
    cfg, post, stato = leggi("config.json"), leggi("post.json"), leggi("stato.json")
    if modo == "programmato" and not cfg["attivo"]:
        print("Pubblicazione automatica spenta (config.json: attivo = false). Non faccio nulla.")
        return
    token = os.environ.get("IG_TOKEN", "").strip()
    if not token:
        raise SystemExit("Manca il Secret IG_TOKEN.")
    v = VERSIONE

    conti = chiama("GET", f"{v}/me/assigned_instagram_accounts", token, fields="id,username").get("data", [])
    io = next((c for c in conti if c.get("username", "").lower() == cfg["username"].lower()), None)
    if not io:
        nomi = ", ".join("@" + c.get("username", "?") for c in conti) or "nessun account"
        raise SystemExit(f"Il token dà accesso a: {nomi}. Manca @{cfg['username']}. Mi fermo.")
    print(f"Collegato a @{io['username']}")
    if modo == "prova":
        controlla_token(v, token)

    # Cosa c'è già online: evita doppioni, anche con i Reel caricati a mano.
    online = chiama("GET", f"{v}/{io['id']}/media", token, fields="id,caption", limit=50).get("data", [])
    prime = {norma(m.get("caption")).split(" Dedica:")[0]: m["id"] for m in online if m.get("caption")}
    for p in post:
        chiave = norma(p["didascalia"]).split(" Dedica:")[0]
        if p["file"] not in stato["pubblicati"] and chiave in prime:
            stato["pubblicati"][p["file"]] = {"id": prime[chiave], "nota": "già online"}
            print(f"Già online, lo salto: {p['vino']}")

    coda = [p for p in post if p["file"] not in stato["pubblicati"] and not p.get("salta")]
    if not coda:
        print("Coda vuota.")
        output(restano=0)
        salva(stato, modo)
        return
    p = coda[0]
    urls = [u for u in indirizzi(p["file"]) if raggiungibile(u)]
    if not urls:
        raise SystemExit(f"Il video {p['file']} non è raggiungibile. Il repository è pubblico?")
    print(f"Prossimo: {p['vino']} ({p['file']})\nVideo: {urls[0]}\n\n{p['didascalia']}\n")
    if modo == "prova":
        # Fa caricare il video a Instagram senza pubblicarlo: il contenitore scade da solo.
        c = chiama("POST", f"{v}/{io['id']}/media", token, media_type="REELS", video_url=urls[0],
                   caption=p["didascalia"], thumb_offset=p["copertina_ms"], share_to_feed="true")["id"]
        e = attendi(v, c, token)
        if e["status_code"] != "FINISHED":
            raise SystemExit(f"Instagram non accetta il video: {e}")
        print("Instagram ha accettato il video.")
        s = [u for u in indirizzi(storia(p), "storie") if raggiungibile(u)] if cfg.get("storie", True) else []
        print(f"Storia: {s[0]}" if s else "Storia: nessuna")
        print("Prova riuscita: non ho pubblicato nulla.")
        return

    contenitore = None
    for u in urls:
        c = chiama("POST", f"{v}/{io['id']}/media", token, media_type="REELS", video_url=u,
                   caption=p["didascalia"], thumb_offset=p["copertina_ms"], share_to_feed="true")["id"]
        s = attendi(v, c, token)
        if s["status_code"] == "FINISHED":
            contenitore = c
            break
        print(f"Instagram non ha accettato il video: {s}")
    if not contenitore:
        raise SystemExit("Pubblicazione non riuscita. Riproverò al prossimo turno.")

    # Mai ripetere questa chiamata: se fallisce, il controllo doppioni decide al turno dopo.
    fatto = chiama("POST", f"{v}/{io['id']}/media_publish", token, creation_id=contenitore)
    stato["pubblicati"][p["file"]] = {"id": fatto["id"], "quando": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    salva(stato, modo)
    output(restano=len(coda) - 1, soglia=cfg["avvisa_quando_restano"])
    print(f"Pubblicato: {p['vino']}. Restano {len(coda) - 1} Reel.")
    if cfg.get("storie", True):
        pubblica_storia(v, io["id"], token, p)


def attendi(v, contenitore, token):
    s = {}
    for _ in range(30):
        time.sleep(ATTESA)
        s = chiama("GET", f"{v}/{contenitore}", token, fields="status_code,status")
        if s["status_code"] != "IN_PROGRESS":
            break
    return s


def storia(p):
    return p["file"].rsplit(".", 1)[0] + ".jpg"


def pubblica_storia(v, conto, token, p):
    """Il Reel è già uscito: se la storia non riesce, avvisa senza bloccare il resto."""
    urls = [u for u in indirizzi(storia(p), "storie") if raggiungibile(u)]
    if not urls:
        print("Nessuna storia per questo Reel.")
        return
    try:
        c = chiama("POST", f"{v}/{conto}/media", token, media_type="STORIES", image_url=urls[0])["id"]
        s = attendi(v, c, token)
        if s["status_code"] != "FINISHED":
            raise SystemExit(f"Storia non accettata: {s}")
        chiama("POST", f"{v}/{conto}/media_publish", token, creation_id=c)
        print("Storia pubblicata.")
    except (SystemExit, urllib.error.URLError, TimeoutError, KeyError) as e:
        nota = " Serve un profilo Business." if "not an Instagram Business" in str(e) else ""
        print(f"::warning::Storia non pubblicata.{nota} {e}")


def salva(stato, modo):
    if modo != "prova":
        with open("stato.json", "w", encoding="utf-8") as h:
            json.dump(stato, h, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "prova")
    except Exception as e:
        print(f"::error::Imprevisto: {type(e).__name__}: {e}".replace("\n", " "))
        sys.exit(1)
    except SystemExit as e:
        if isinstance(e.code, str):
            print("::error::" + e.code.replace("%", "%25").replace("\r", " ").replace("\n", " "))
            sys.exit(1)
        raise
