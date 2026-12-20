# Nedelja 4 (30. 11.–6. 12. 2026.): poseban repozitorijum i novi zahtevi

## Novi zahtevi

- **Poseban repozitorijum** (30. 11.): sve u vezi sa ovim predmetom izdvaja se
  u zaseban repozitorijum, a projektu grafa znanja se isporučuje kao biblioteka
  ili mikroservis.
- **MCP opisi analiza:** za svaku funkciju dodati opis po Model Context
  Protocol-u (ime, opis, šema ulaza), da bi platformu mogao da koristi i AI
  asistent.
- **Izbor svih koraka pre pokretanja:** korisnik pre pokretanja bira paket i
  funkciju za svaki korak (npr. izvođenje strukture, pa provera slaganja), uz
  opis šta svaka funkcija radi.

## Urađeno

- Platforma je izdvojena iz zajedničkog repozitorijuma u ovaj, **sa
  istorijom commitova** (`git subtree split`).
- Dodat je dnevnik (`journal/`) i ažuriran README za samostalni repozitorijum.
- Zapisan je ugovor sa projektom grafa znanja (`docs/graph-integration.md`).
- **Procena učenika:** dve analize za isto pitanje, sa istim oblikom
  rezultata (stanje, spoljni i unutrašnji rub za svakog učenika):
  `kst.assess` (kst `kassess`, deterministička) i `pks.assess` (BLIM iz pks,
  najverovatnije stanje uz verovatnoću). Na primeru podataka slažu se za 198
  od 200 učenika; razlikuju se samo na odgovorima koji nisu dozvoljena stanja.
  Npr. za odgovor {b, d} kst pretpostavlja nepažljivu grešku na a i daje
  {a, b, d}, a BLIM smatra verovatnijim da je b pogođen i daje {d}.
- Docker slika sada uzima pakete iz novijeg CRAN snimka (2. 11. 2026),
  jer pks procenu (`predict.blim`) ima tek od verzije 0.7-0.
- **Opis parametara i katalog po koracima:** svaki parametar ima opisan tip,
  podrazumevanu vrednost, dozvoljene vrednosti i značenje, a platforma ga
  proverava pre pokretanja. Iz istog opisa nastaju katalog funkcija po
  koracima (`python -m ksplatform catalogue`), osnova za izbor koraka u
  interfejsu, i JSON šema parametara potrebna za MCP.
- **Tokovi od više koraka:** korisnik unapred bira sve korake (analizu,
  parametre i izvor svakog ulaza). Platforma nudi samo analize koje mogu da
  slede (`next_options`), proverava ceo tok pre pokretanja i ne pokreće ništa
  ako postoji problem. Poreklo se vezuje kroz korake preko heševa ulaza.
  Primer toka od pet koraka kroz tri paketa: IITA (DAKS) → prostor znanja
  (kst) → provera slaganja (kst) → BLIM (pks) → procena učenika (pks).
- **Više paketa za svaki korak:** za izvođenje strukture uz DAKS i Python
  paket `learning_spaces`, a za pravljenje prostora znanja uz kst i DAKS
  (`imp2state`) i `learning_spaces`. Gde paketi rade isti metod, testovi
  traže identične rezultate, i oni se slažu (IITA za sve tri verzije, prostor
  znanja na lancu, ciklusu i praznoj relaciji). Usput je nađeno da
  `learning_spaces` na neispravan ulaz poziva `sys.exit()`, što bi oborilo
  platformu, i da njegov `imp2state` ima istu zamku sa Hasse dijagramom kao
  DAKS; oba su rešena.

## Veza sa grafom znanja

Kolega na projektu grafa je napravio adapter na strani grafa: graf čita
rezultat pokretanja kakav platforma već vraća (`AnalysisRun.to_dict()`), a
strukture vraća u obliku koji platforma već prima. Zato na strani platforme
nije potreban poseban format razmene; predlog iz nedelje 2 ostaje samo kao
zapis. Test na strani grafa proverava polja i heševe platforme, pa se ona ne
smeju menjati bez dogovora.

Graf trenutno prima `daks.iita` i `kst.space`; mere slaganja (`kst.validate`,
`pks.blim`) za sada ostaju van grafa.

## Odluke

- **Isporuka kao mikroservis** (Docker kontejner sa HTTP API-jem), a ne kao
  Python biblioteka: kao biblioteka bi svaki korisnik morao da instalira R i
  sve R pakete, a kontejner ih nosi u sebi.
- **Predlog za projekat grafa:** da ovaj repozitorijum uključi kao git
  submodul na putanji `platform/`, koju njegovi alati već koriste, pa njegov
  kod ostaje isti.
- **Jedan opis parametara** (tip, dozvoljene vrednosti, značenje) za svaku
  analizu koriste i provera pre pokretanja, i interfejs (forma za izbor
  koraka), i MCP.
- **Ulazi u toku se vezuju izričito** (npr. ulaz `relation` dolazi iz koraka
  `derive`), a ne pogađaju po vrsti podataka, pa je tok jednoznačan i kad
  postoje dve strukture iste vrste, a poreklo tačno kaže šta je odakle došlo.

## Commitovi

Izdvajanje repozitorijuma, ugovor sa grafom, dnevnik, procena učenika,
opis parametara i tokovi od više koraka (vidi istoriju repozitorijuma za
6. 12. 2026.).