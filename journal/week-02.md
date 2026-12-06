# Nedelja 2 (16–22. 11. 2026.): kostur platforme i četiri analize

## Urađeno

- **Jezgro platforme u Pythonu** (`core/ksplatform`), nezavisno od web okvira.
  R paketi se pozivaju preko `Rscript`, a Python i R razmenjuju podatke samo
  preko JSON fajlova.
- **Četiri integrisane funkcije**, koje se mogu ulančati:

  | Analiza | Paket | Kategorija | Šta radi |
  |---|---|---|---|
  | `daks.iita` | DAKS | izvođenje strukture | relacija preduslova iz odgovora |
  | `kst.space` | kst | pravljenje strukture | prostor znanja iz relacije |
  | `kst.validate` | kst | slaganje sa podacima | gamma, VC, DI, DA |
  | `pks.blim` | pks | slaganje sa podacima | greška i pogađanje po stavci, AIC, BIC |

- **Poreklo uz svaki rezultat:** paket, verzija, funkcija, parametri, SHA-256
  heš svakog ulaza, vreme početka i kraja, verzije R-a i Pythona.
- **Proširivost (princip otvoreno/zatvoreno):** nova analiza je novi modul i
  nova R skripta, registar je pronalazi sam. Isto važi za nove načine
  izvršavanja (`Runner`) i nove vrste ulaza. Tri od četiri analize dodate su
  samo novim fajlovima.
- **Kategorije:** analize su grupisane po pitanju korisnika, pa isto pitanje
  može imati više paketa.
- **Docker** okruženje sa fiksiranim verzijama paketa i **45 automatskih
  testova** na simuliranim podacima sa poznatom strukturom.

## Istraženo: zamke u paketima

Svaki paket je pokrenut na podacima gde je tačan odgovor poznat. Nađene su
zamke u kojima paket tiho vraća pogrešan rezultat:

- **Tranzitivno zatvorenje:** kst i DAKS (`imp2state`) traže zatvorenu
  relaciju; sa samo Hasse dijagramom vraćaju pogrešna stanja. Platforma zato
  sama računa zatvorenje.
- **Refleksivni parovi:** kst ih traži, inače gubi stavke.
- **Redosled kolona u pks-u:** kolone se uparuju po poziciji, ne po imenu;
  ispremeštane kolone daju besmislen rezultat bez greške. Platforma uvek
  poređa kolone po imenu stavke.
- **Smer:** DAKS i kst koriste isti smer kao platforma (a je preduslov za b),
  pa ništa ne treba okretati.
- **BLIM na malim testovima** je zasićen (onoliko parametara koliko podaci
  imaju slobodnih vrednosti) i daje isti likelihood za tačnu i pogrešnu
  strukturu. Za poređenje struktura na malim testovima bolje su mere iz
  `kvalidate`: tačna struktura ima gamma 0,92, namerno obrnuta −0,92.

## Veza sa projektom iz Semantičkog veba

Pregledan je nacrt grafa znanja kolega i napisan predlog formata za razmenu
struktura (`docs/graph-package-proposal.md`).

## Commitovi

- `a356794` Add platform skeleton: extensible analysis core with DAKS IITA and kst space
- `d43a170` Add data fit analyses (kst.validate, pks.blim) and analysis categories

(Commitovi su prvobitno nastali u zajedničkom repozitorijumu i preneti su
ovde sa istorijom, vidi nedelju 4.)
