# Do zrobienia

Lista roboczych zadań Vintyla. Zrobione rzeczy przechodzą do
[CHANGELOG.md](CHANGELOG.md).

## Paczki

- [ ] **Flathub.** Flatpak jest gotowy (od 0.9.3, plik w wydaniach:
  `packaging/flatpak/io.github.cyryllo.Vintyl.yml`). Żeby był w sklepie
  Flathub: wniosek (pull request) do github.com/flathub/flathub z tym
  manifestem; robi go właściciel (konto, przegląd Flathuba). Uprawnienie
  `--device=all` (port plotera) trzeba tam uzasadnić.

## Obraz jako rysunek: kolejne style

Etap po **Szkicu** (kontury z krawędzi + cieniowanie kreskami, w jednym
albo w dwóch kolorach; dodany 3.12.2026). Wzór: style („Path Finding
Modules”) programu DrawingBotV3, docs.drawingbotv3.com/en/latest/pfms.html
(GPL-3; algorytmy piszemy po swojemu, w czystym Pythonie, bez numpy).
Każdy styl najpierw jako próbka na obrazkach do oceny, dopiero potem do
okna Obraz.

- [ ] **Szkic liniami** (ich „Sketch Lines” / „Sketch Curves”): znaleźć
  najciemniejsze miejsce, poprowadzić z niego linię (albo krzywą) w
  najciemniejszym kierunku, rozjaśnić obraz pod narysowaną linią,
  powtarzać aż do zadanej gęstości. Wygląda jak szkic odręczny; kilka
  pisaków = kilka odcieni. Liczenie może trwać 10–30 s.
- [ ] **Jedna ciągła linia** (ich „TSP” / „Circular Scribbles”): punkty
  gęściej tam, gdzie ciemniej, połączone jedną linią (łamana albo
  pętelki). Bez podnoszenia pisaka, więc krótko się rysuje.
- [ ] **Linie płynące** (ich „Streamlines” / „Flow Field”): linie wzdłuż
  kształtów obrazu, gęstsze w ciemnych miejscach, jak grawiura.
- [ ] Do rozważenia później: Voronoi (kropkowanie, siatki: wolne w
  czystym Pythonie, kropki pisakiem = tysiące podniesień), Mozaika (każdy
  kawałek obrazu innym stylem).
- [ ] Przy okazji: zwykłe **Kreskowanie** jeździ dużo w górze (kreski idą
  przez cały obraz, nad białym); dać mu kolejność „najbliższa następna”
  jak w Szkicu.

## Później

- [ ] **Dopracowanie kolorów (0.9).** Uwagi po testach właściciela, gdy
  będzie na nie czas.

## Wersja 1.x

- [ ] **Plotery rysujące na GRBL / FluidNC** (wiele domowych ploterów z
  pisakiem: USB-serial, G-code). Pisak podnosi się na trzy sposoby, każdy
  do ustawienia w profilu plotera:
  1. **serwo**: w GRBL zwykle przez wyjście PWM wrzeciona, `M3 S…` /
     `M5` (forki grbl-servo, Grbl_Pen_Servo; tryb lasera `$32=0`, bo
     inaczej pisak nie podnosi się między kreskami); w FluidNC wyjście
     `rc_servo` sterowane osią Z;
  2. **silnik krokowy na osi Z**: `G0 Z…` w górę, `G1 Z… F…` w dół;
  3. **elektromagnes wł./wył.**: `M3` / `M5` (albo `M7` / `M8`).
  Do zrobienia: język G-code w profilu z wyborem sposobu (polecenia
  „podnieś” i „opuść” do wpisania, krótkie `G4 P…` po każdej zmianie, bo
  serwo potrzebuje chwili), prędkość w mm/min (`F`), wysyłanie z
  czekaniem na `ok` (bufor odbioru GRBL ok. 128 bajtów, liczenie znaków),
  Stop przez `!` (wstrzymanie) i Ctrl-X (reset), stan przez `?`, bazowanie
  `$H` tam, gdzie są krańcówki. Źródła: gnea/grbl
  `doc/markdown/interface.md` (protokół), dokumentacja FluidNC (sprawdzić
  klucze `rc_servo` / `solenoid`), vankesteren/grbl-servo,
  bdring/Grbl_Pen_Servo. Bez takiej maszyny: testy z udawanym GRBL.

## Na koniec

- [ ] **Wersja 1.0**, kiedy właściciel uzna, że program jest gotowy.
