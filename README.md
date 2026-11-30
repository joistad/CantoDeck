# StrokeDeck

**▶ Open the web app: [joistad.github.io/strokedeck-app](https://joistad.github.io/strokedeck-app/)**

Chinese Anki deck workshop: turn a list of Chinese words into an Anki deck with jyutping, photos, Cantonese/Mandarin TTS audio and animated stroke order on every character.

## What's in this repo

This is the built front end only (`index.html` + `assets/`). GitHub Pages isn't available for private repos on the Free plan, so the live site is served from a separate public repo, [joistad/strokedeck-app](https://github.com/joistad/strokedeck-app). To update the site, copy a new build into that repo and push.

**Note:** the deck generation, voice list, previews and downloads call a separate Python backend (`/api/voices`, `/api/edge-voices`, `/api/voice-sample`, `/api/preview`, `/api/generate`, `/api/download/…`). That backend is not included here. When the page is opened on `localhost`, the app talks to `http://localhost:8000`; on any other host it requests the relative path `port/8000/...`, which only existed in the environment the app was originally built in. On GitHub Pages the interface loads, but those features will not work until a backend is hosted and the API base URL in the source is pointed at it.
