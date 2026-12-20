# Nedelja 7 (21–27. 12. 2026.): završni deo

## Plan za nedelju

U ovoj nedelji se završava sav preostali rad na projektu:

| Šta | Zašto |
|---|---|
| **Nalozi korisnika:** registracija, prijava, odjava; podaci i pokretanja po korisniku; token za pristup API-ju iz drugih servisa | svaki korisnik radi sa svojim podacima; graf znanja i MCP pristupaju preko tokena |
| **Sačuvani tokovi:** čuvanje toka pod imenom, otvaranje u sastavljaču, ponovno pokretanje nad drugim podacima | isti tok se ne sastavlja iznova za svaki skup podataka |
| **Veza sa grafom znanja u interfejsu:** strukture iz grafa (poreklo, crtež, poređenje), struktura iz grafa kao ulaz u tok, provera da li graf već ima iste podatke, slanje koraka u graf | povezivanje koraka na platformi od uvoza do rezultata (zadaci T12–T13 projekta grafa) |
| **MCP server:** svaka analiza kao alat, opisan automatski iz postojećih opisa funkcija i parametara | da platformu može da koristi i AI asistent |
| **Praćenje literature:** automatsko preuzimanje novih radova o teoriji prostora znanja i srodnim oblastima i stranica sa pregledom | drugi deo specifikacije projekta |
| **Evaluacija upotrebljivosti:** zadaci za korisnike, SUS upitnik, testiranje sa 3–5 osoba, rezultati i pravci unapređenja | drugi deo specifikacije projekta |

## Urađeno

### Nalozi korisnika i sačuvani tokovi (20. 12.)

- **Nalozi.** Registracija, prijava i odjava preko Djangovih ugrađenih naloga.
  Sve stranice osim prijave i registracije traže prijavu. Podaci, pokretanja i
  sačuvani tokovi imaju vlasnika, i svaki upit ide preko vlasnika: tuđi ID se
  ponaša kao da ne postoji (404), a tok ne može da koristi tuđe podatke.
- **API za druge servise.** Na stranici Account se pravi ključ, koji servis
  šalje kao `Authorization: Token <ključ>` i radi u ime tog korisnika. Tako će
  pristupati uvoz iz grafa znanja i MCP server. Ključ se prikazuje samo
  jednom, a novi ključ poništava stari. Kad API koristi browser, za izmene se
  traži i CSRF token (sastavljač ga šalje sam), da druga stranica ne bi mogla
  da pokrene tok u ime korisnika. Katalog analiza ostaje javan.
- **Sačuvani tokovi.** Tok se čuva pod imenom iz sastavljača ili sa stranice
  pokretanja. Pri čuvanju se proverava sve što se može bez podataka (analize,
  parametri, veze između koraka). Na stranici Saved pipelines tok se otvara u
  sastavljaču sa najnovijim podacima odgovarajuće vrste, koji se mogu
  promeniti pre pokretanja. Čuvanje pod istim imenom zamenjuje stari tok.
- **Testovi.** 32 nova testa: ko sme da pristupi, razdvajanje podataka po
  korisnicima, ključevi, CSRF, sačuvani tokovi. Postojeći testovi sada rade
  kao prijavljen korisnik, a test u browseru se prvo prijavljuje, pa na kraju
  čuva tok i ponovo ga otvara. Ukupno 218 testova.
- Odluka je zapisana u `docs/decisions.md`, a način pristupa za graf u
  `docs/graph-integration.md`.

### Kako su paketi objedinjeni (20. 12.)

- Napisan dokument `docs/package-integration.md`, odgovor na istraživačko
  pitanje iz specifikacije: kako se heterogeni KST paketi mogu objediniti u
  jednu celinu. Sadrži:
  - po čemu se kst, DAKS, pks i learning_spaces razlikuju (jezik, način
    označavanja stavki, predstavljanje relacija i struktura, prećutne
    pretpostavke, ponašanje kod greške, dostupnost);
  - kako ih platforma objedinjuje (zajednički oblik podataka i jedan adapter
    po funkciji paketa, granica procesa sa fiksnim JSON omotačem, jedan opis
    svake funkcije, vrste podataka kao tipovi između koraka, poreklo);
  - kako je proverena ispravnost (paketi proveravaju jedni druge);
  - šta smo naučili i koja su ograničenja.
- Najvažniji nalaz: glavni rizik nisu greške, nego rezultati koji izgledaju ispravno, a
  pogrešni su, i to bez ikakve poruke. Četiri takva slučaja su pronađena i
  rešena u adapterima.
- Izmereno vreme izvršavanja kroz platformu na PISA podacima: oko 0,6 s za
  `daks.iita`, 0,5 s za `learning_spaces.iita`, 0,2 s za `pks.ita`.
### Graf znanja u interfejsu (20. 12.)

- Nova stranica **Knowledge graph** (nova Django aplikacija `web/graph/`).
  Sve pozive ka Danilovom API-ju grafa šalje server platforme, a adresa se
  zadaje podešavanjem `KG_API_URL`. Bez tog podešavanja platforma radi kao i
  pre, a stranica grafa samo objašnjava kako da se poveže.
- Lista svih struktura u grafu, sa filterima po vrsti i testu. Za svaku
  strukturu se vidi sadržaj (Hasse dijagram, tabela Q-matrice ili veze),
  poreklo (metoda, parametri, softver i ljudi, ulazi, heš) i od čega je
  nastala. Može se i uporediti sa drugim strukturama iste vrste nad istim
  testom (preciznost, odziv, F1 i veze koje se razlikuju).
- **Use in a pipeline:** relacija ili prostor znanja iz grafa se kopira
  nepromenjen u podatke korisnika, a sastavljač se otvara sa njim.
- Na stranici Data, **In the graph?** po hešu fajla pokazuje šta graf već zna
  o tim odgovorima.
- Na stranici pokretanja, **Send to the knowledge graph** za korake
  `daks.iita`, `pks.ita` i `kst.space`. Graf zatim sam čita pokretanje sa
  platforme. Za to postoji servisni nalog sa ključem (`manage.py service_key`)
  koji sme samo da čita pokretanja. Platforma pamti pod kojim ID-jem je korak
  poslat i to prikazuje na stranici.
- Probano sa pravim API-jem grafa: lista, poređenje, provera po hešu i slanje
  relacije i prostora znanja. Proba je otkrila da graf, kad ima više jednakih
  relacija, traži da se navede iz koje je prostor nastao. Zato platforma sada
  sama predlaže relaciju poslatu iz istog pokretanja.
- 17 novih testova, ukupno 235.

### MCP server (20. 12.)

- Napravljen MCP server (`mcp-server/`): AI asistent preko njega koristi
  platformu, tj. čuva podatke, bira analize, pokreće ih pojedinačno ili kao
  tok i čita rezultate sa poreklom.
- Svaka analiza je poseban alat (npr. `daks_iita`), sa opisom koji se pravi
  automatski iz kataloga: paket i funkcija, šta svaki ulaz i parametar znači
  i šta vraća. Nova analiza na platformi automatski postaje novi alat. Pored
  toga postoje alati za podatke, tokove, pokretanja i sačuvane tokove, ukupno
  22 alata.
- Server radi preko HTTP API-ja platforme sa ključem korisnika, pa se sve što
  asistent pokrene čuva u nalogu tog korisnika i vidi se i na webu.
- Svi opisi alata su u `mcp-server/tools.json`, da mogu da se pročitaju bez
  pokretanja. Test proverava da je fajl ažuran.
- Probano sa pravim MCP klijentom preko stdio-a: otpremanje PISA podataka i
  tok `daks.iita` → `kst.space` → `pks.assess`. Greška u toku se vraća kao
  jasna poruka.
- 12 novih testova.

