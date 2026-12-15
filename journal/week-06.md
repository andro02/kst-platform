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
- **Strukture iz grafa ulaze u pakete nepromenjene (T11).** Pravim izvozom iz
  grafa (alat kolege, `tools/export.py`) izvezene su dve relacije i jedan
  prostor znanja (`examples/graph-exports/`, uz poreklo iz grafa). Platforma
  ih čita sa istim hešom koji je izračunao graf. Svaka relacija prolazi kroz
  kst, DAKS i Python paket `learning_spaces` do prostora znanja i kroz kst i
  DAKS nazad do relacije: svih 12 kombinacija vraća istu relaciju. Izvezeni
  prostor ide u relaciju i nazad u isti prostor.
- **Relacija iz strukture:** dve nove analize, `kst.relation` (`as.relation`)
  i `daks.relation` (`state2imp`). Potrebne su za povratni put, a korisne su i
  za strukturu od eksperta.
- **Nalaz:** `state2imp` u paketu `learning_spaces` 0.2.0 nije implementiran;
  funkcija samo vraća `{}`, bez greške. Zato nije ponuđena, a test će javiti
  ako je autor paketa jednom implementira.
- **Tok koji kreće iz grafa:** primer `examples/pipelines/from-graph.json`
  uzima relaciju izvezenu iz grafa i odgovore PISA 2003, pravi prostor znanja
  (DAKS), proverava slaganje (kst) i procenjuje učenike (kst).
- **Baza i HTTP API (Django).** Novi deo `web/` oko jezgra, koje nije
  menjano. Baza (PostgreSQL) čuva skupove podataka bajt po bajt kako su
  otpremljeni, sa hešom, i sva pokretanja tokova, sa rezultatom i poreklom
  svakog koraka. API (JSON) nudi katalog, otpremanje podataka (CSV odgovora
  ili JSON strukture, npr. iz grafa), ponudu sledećih koraka, proveru toka i
  pokretanje sa čuvanjem. Svaki korak se može preuzeti tačno u obliku koji
  čita graf znanja. Neispravan tok ne pokreće se i ne čuva; korak koji padne
  čuva se kao neuspelo pokretanje sa koracima pre njega. Testirano na
  PostgreSQL-u i SQLite-u, i na pravom serveru preko `curl`-a: PISA podaci →
  ponuda tri metode izvođenja → tok od pet koraka → rezultati iz baze.
- Heš PISA fajla na platformi je isti kao u grafu znanja, pa oba sistema iste
  podatke prepoznaju kao iste.
- **Web interfejs.** Tri stranice: podaci (otpremanje i pregled), sastavljanje
  toka i pokretanja sa rezultatima. Pri sastavljanju toka korisnik bira
  podatke, pa dodaje korak po korak: za svaki korak stranica nudi samo
  analize koje mogu da koriste ono što je pre njih, grupisane po pitanju
  korisnika, sa paketom, opisom i formom za svaki parametar; ceo tok se može
  proveriti pre pokretanja. Vrste podataka imaju svoje boje kroz ceo
  interfejs, pa se vidi zašto korak može da sledi drugi. Rezultati se
  prikazuju onako kako je uobičajeno u KST-u: relacije i prostori znanja kao
  Hasse dijagrami, mere slaganja uz objašnjenje kako se čitaju, stope greške i
  pogađanja iz BLIM-a, i za svakog učenika stanje, šta je spreman da uči i šta
  je poslednje savladao. Uz svaki korak vidi se odakle su došli ulazi, a korak
  se može preuzeti u obliku koji čita graf znanja.
- Interfejs je proveren u pravom browseru: test klikovima sastavlja i
  pokreće tok, a snimci ekrana su korišćeni za doradu (nađene i ispravljene
  greške u rasporedu i prikazu opisa koraka). Radi i na telefonu.

