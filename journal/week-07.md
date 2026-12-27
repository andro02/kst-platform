# Nedelja 7 (21–27. 12. 2026.): završni deo

## Plan za nedelju

Glavni preostali delovi projekta:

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

### Praćenje literature (20. 12.)

- Nova stranica **Literature** (Django aplikacija `web/literature/`):
  najnoviji radovi iz teorije prostora znanja i srodnih oblasti, preuzeti sa
  OpenAlex-a (časopisi, konferencije, knjige) i arXiv-a (preprinti).
- Teme se prate kao fraze koje se traže u svakom izvoru. Od početka se prate
  teorija prostora znanja, KST zasnovana na kompetencijama, item tree analiza,
  kognitivno-dijagnostički modeli i Q-matrice, a korisnici mogu da dodaju
  nove teme ili prestanu da prate postojeće.
- Isti rad iz dva izvora ili pod više tema čuva se jednom (po DOI-ju ili po
  naslovu). Stranica označava šta je novo od poslednje posete i ima filtere
  po temi, izvoru i rečima.
- **Automatsko preuzimanje:** servis `literature` u Docker Compose-u pokreće
  preuzimanje odmah i zatim na svakih 12 sati. Može i dugmetom sa stranice.
  Izvor koji ne odgovori se beleži i prikazuje, a ostali rade dalje.
- Isti spisak je dostupan i kao `GET /api/literature`, a u MCP serveru kao
  alat `latest_publications`.
- Testovi rade nad primerima odgovora u formatu iz dokumentacije OpenAlex-a i
  arXiv-a, ukupno 20 novih testova. Pravi izvori se ne pozivaju u testovima.
- Provereno i sa pravim izvorima: prvo preuzimanje za pet tema dalo je 188
  radova, a oba izvora su odgovorila za svaku temu.

### README kao uputstvo (21. 12.)

- README je preuređen tako da počinje onim što je potrebno novom korisniku:
  šta platforma radi, pokretanje u jednoj komandi, obilazak kroz interfejs
  od pet minuta na PISA podacima, podešavanja, Docker komande i rešavanje
  čestih problema (WSL, zauzet port, ponovni build).
- Tehnički delovi (analize, literatura, graf znanja, MCP, HTTP API, jezgro
  bez weba) su ispod, kao referenca, sa spiskom sve dokumentacije.

### Povezivanje sa grafom znanja (24. 12.)

- Uvoz u grafu znanja sada šalje servisni ključ platforme
  (`KG_PLATFORM_TOKEN`), pa radi i sa verzijom platforme koja ima naloge.
  Izmena je pripremljena kao grana za zajednički repozitorijum, zajedno sa
  pomeranjem submodula `platform/` na novu verziju.
- Probano ceo krug, bez zamena u kodu: PISA odgovori → `daks.iita` i
  `kst.space` na platformi → uvoz u graf, i preko API-ja i dugmetom u
  interfejsu. Bez ključa ili sa pogrešnim ključem greška kaže šta nedostaje.
- Provereno koje strukture iz grafa platforma može da analizira: 19 od 21
  relacije i prostora znanja prolazi kroz kst. Dve relacije su između
  kompetencija, a ne zadataka, i njih graf ne izvozi za platformu.
- README dopunjen uputstvom za zajedničko pokretanje.

### Prvo pokretanje na praznoj bazi (25. 12.)

- Nađena greška: na praznoj bazi su sajt i servis za literaturu istovremeno
  pravili tabele, pa je jedan od njih padao. Sada to radi poseban servis
  `migrate`, a ostali ga čekaju.

### Stranice grafa: poređenje, standardi i preuzimanje (25. 12.)

- Ispravljeno poređenje: stranica je radila samo za relacije preduslova, a za
  Q-matrice i prostore znanja je pucala. Sada svaka vrsta ima svoje mere
  (za Q-matrice udeo istih polja i Cohenova kapa, za prostore zajednička i
  različita stanja).
- Nova stranica **Competencies and standards**: svaka veština sa standardom iz
  Learning Commons-a kom odgovara i standardima koji dolaze pre i posle njega.
- Preuzimanje strukture za R i Python pakete (CSV ili JSON) i njenog porekla
  (Turtle).
- Umesto oznaka se prikazuju tekstovi zadataka i nazivi veština.
- „Use in a pipeline“ se više ne nudi za relacije između kompetencija.
- Ispis servera se u Dockeru vidi odmah.
- Provereno nad pravim API-jem grafa: otvoreno je svih 219 stranica (sve
  strukture, preuzimanja i sva moguća poređenja), bez greške.

### Uvoz podataka i oznake učenika (27. 12.)

- Odgovori mogu da se otpreme kao CSV sa zarezom, tačka-zarezom ili tabom i
  kao Excel fajl (`.xlsx`). Ako fajl nije ispravan, poruka kaže red, kolonu i
  šta je u ćeliji.
- Prva kolona može da sadrži šifre ili imena učenika. Rezultati se tada
  prikazuju po tim oznakama, ali samo vlasniku podataka. Oznake se čuvaju
  odvojeno od odgovora i ne šalju se kroz API, grafu znanja ni preko MCP-a.
- Otpremljeni podaci mogu da se pregledaju i preuzmu, a procena svih učenika
  da se preuzme kao CSV.
- Upozorenje kad su dva koraka u toku ista i objašnjenje kod koraka koje graf
  znanja ne prima.
- Nalaz o paketima: DAKS i learning_spaces za neke male grupe javljaju da
  zadatak nije rešen iako jeste. Pravi razlog je zadatak bez kontraprimera, pa
  adapteri sada daju tačno objašnjenje.
- Sajt je dostupan samo sa računara na kom radi, a baza samo platformi unutar
  Dockera.

## Šta od plana nije završeno

- **Evaluacija upotrebljivosti:** plan, zadaci, upitnik i obrada rezultata su
  pripremljeni, a sesije sa korisnicima tek treba održati.
- Sve ostalo iz plana je urađeno.

## Commitovi

| Commit | Opis |
|---|---|
| `a0e018a` | README kao uputstvo |
| `556851b` | pokretanje platforme zajedno sa grafom znanja |
| `c20396d` | tabele baze se prave jednom, pre sajta |
| `4c9daca` | stranice grafa: poređenje, standardi, preuzimanje |
| `1e03eea`, `6266bf5` | uvoz podataka, oznake učenika; baza bez porta van Dockera |

Nalozi, dokument o paketima, stranice grafa, MCP server i praćenje literature
su iz 20. 12. (vidi istoriju repozitorijuma).
