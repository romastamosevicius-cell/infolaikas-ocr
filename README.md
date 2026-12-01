# infolaikas-ocr

Nuskaito infolaikas.lt akcijų leidinių puslapius (Tesseract, lietuvių kalba) ir grąžina tekstą į svetainę paieškai.

- Kas 2 val. patikrina, ar yra naujų leidinių. Jei nėra, darbas baigiasi per kelias sekundes.
- Kiekvienas leidinys nuskaitomas tik vieną kartą (žr. `state.json`).
- Reikalinga paslaptis `IHAK_KEY` (Settings → Secrets and variables → Actions). Raktas rodomas WordPress: Akcijos → Leidiniai ir šaltiniai.
- Paleisti rankiniu būdu: Actions → Leidiniu nuskaitymas → Run workflow.
