# infolaikas-ocr

Nuskaito infolaikas.lt akcijų leidinių puslapius (Tesseract, lietuvių kalba) paieškai.

- Svetainė pati įrašo `manifest.json` (galiojančių leidinių sąrašą) - tai paleidžia nuskaitymą.
- Nuskaitomi tik nauji leidiniai (`state.json`), rezultatai - `results/*.json`. Svetainė juos parsiima pati.
- Svetainėje reikia GitHub rakto (Akcijos → Nustatymai), kuris turi teisę „Contents: Read and write“ tik šiai repozitorijai.
