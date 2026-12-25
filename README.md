# Reel automatici

Pubblica un Reel alla volta su Instagram: martedì, giovedì, sabato e domenica verso le 18:37.

## Primo avvio
1. **Repository**: crealo pubblico (Instagram deve poter scaricare i video) e carica tutti i file, compresa la cartella `.github`.
2. **Pages**: Settings > Pages > Deploy from a branch > `main`, cartella `/ (root)`.
3. **Token Instagram**: su developers.facebook.com crea un'app con Instagram, apri "API setup with Instagram login", aggiungi il tuo account e premi "Generate token". Permessi: `instagram_business_basic` e `instagram_business_content_publish`.
4. **Secret `IG_TOKEN`**: Settings > Secrets and variables > Actions > New repository secret.
5. **Secret `GH_PAT`**: token GitHub "fine-grained", limitato a questo repository, con permesso *Secrets: Read and write*. Serve a salvare il token Instagram rinnovato.
6. **Prova**: Actions > Pubblica Reel > Run workflow > `prova`. Non pubblica nulla.
7. **Accensione**: in `config.json` metti `"attivo": true`.

## Uso
- **Pausa**: `"attivo": false` in `config.json`.
- **Saltare un Reel**: `"salta": true` in `post.json`.
- **Cambiare un testo**: modifica `didascalia` in `post.json` prima della pubblicazione.
- **Nuovi Reel**: aggiungi il video in `video/` e una voce in fondo a `post.json`.
- **Pubblicare subito**: Run workflow > `pubblica`.

I Reel già online con la stessa didascalia vengono saltati. Non scrivere mai token o password nei file.
