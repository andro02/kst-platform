# Nedelja 6 (14–20. 12. 2026.): druga metoda izvođenja i veza sa grafom

## Plan za nedelju

Do kraja projekta ostaju otprilike dve nedelje, pa je posao raspoređen gušće:

| Nedelja | Plan |
|---|---|
| 6 (14–20. 12.) | druga metoda izvođenja strukture (pks `ita`); učitavanje struktura izvezenih iz grafa; Django: baza i HTTP API |
| 7 (21–27. 12.) | interfejs (sastavljanje toka, prikaz rezultata); MCP server; praćenje literature |
| 8 (28. 12.–3. 1.) | evaluacija upotrebljivosti; zajednički demo sa kolegama; dorade |

## Stanje zajedničkog projekta

Kolege su u međuvremenu u graf upisale rezultate platforme (IITA nad
simuliranim i PISA 2003 podacima) i napisale nacrt izveštaja. Izveštaj od
platforme traži tri stvari: drugu metodu izvođenja preduslova nad istim
odgovorima (T9), učitavanje struktura izvezenih iz grafa u R i Python pakete
(T11) i povezivanje koraka na platformi od uvoza do rezultata (T12–T13).

Provereno je da svih 175 testova projekta grafa prolazi i sa novom verzijom
platforme, pa stara kopija platforme u zajedničkom repozitorijumu može da se
zameni git submodulom koji pokazuje na ovaj repozitorijum.

## Urađeno

- **pks `ita`** (analiza stabla zadataka) kao druga metoda izvođenja relacije
  preduslova. Veza a → b se prihvata ako je najviše L ispitanika rešilo b a
  nije rešilo a; prag L bira metoda (ili ga zadaje korisnik) tako da relacija
  ostane tranzitivna. Za razliku od IITA-e, ne modeluje nepažljive greške i
  pogađanje. Rezultat ima isti oblik kao kod IITA-e, uz izabrani prag i broj
  kontraprimera za svaku vezu.
- Na simuliranom lancu obe metode nalaze a → b → c. Na podacima PISA 2003
  (`DAKS::pisa`, 340 ispitanika, 5 zadataka) se razlikuju: IITA nalazi 9
  veza, ITA (L = 15) nalazi 5, sve među vezama IITA-e. To je poređenje dve
  metode nad istim odgovorima koje traži projekat grafa.
- Korak „izvedi strukturu iz podataka“ sada nudi tri analize: DAKS `iita`,
  `learning_spaces.iita` i pks `ita`.
