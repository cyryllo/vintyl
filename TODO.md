# Do zrobienia

Lista roboczych zadań Vintyla. Zrobione rzeczy przechodzą do
[CHANGELOG.md](CHANGELOG.md).

## Paczki

- [ ] **Flathub.** Flatpak jest gotowy (od 0.9.3, plik w wydaniach:
  `packaging/flatpak/io.github.cyryllo.Vintyl.yml`). Żeby był w sklepie
  Flathub: wniosek (pull request) do github.com/flathub/flathub z tym
  manifestem; robi go właściciel (konto, przegląd Flathuba). Uprawnienie
  `--device=all` (port plotera) trzeba tam uzasadnić.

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

## Bardzo później: kolejne style obrazu

Na razie wystarczą: fale, spirala, kreskowanie, szkic (1 albo 2 kolory),
szkic liniami, półton (decyzja właściciela 4.12.2026). Wzór: style
DrawingBotV3 (docs.drawingbotv3.com/en/latest/pfms.html, GPL-3; algorytmy
po swojemu, w czystym Pythonie). Próbki zrobione 4.12.2026:

- [ ] **Linie płynące** (ich „Streamlines”): linie wzdłuż kierunku krawędzi
  (tensor struktury z gradientu Sobela, wygładzony ~3 mm), rozstaw
  0,55–3 mm zależnie od ciemności, start z siatki punktów od
  najciemniejszych, linia kończy się przy innej linii albo na jasnym.
  Na zdjęciu wygląda jak rycina (najlepiej); na komiksie czarne plamy
  wychodzą za rzadko. Liczenie 4–7 s.
- [ ] **Voronoi (kropkowanie)**: punkty losowane według ciemności, kilka
  przebiegów Lloyda ważonych ciemnością, kropka = małe kółko. Ładne, ale
  każda kropka to podniesienie pisaka (np. 4700 na obrazek 150 mm).
- [ ] **Mozaika**: prostokąty (podział jak w drzewie) wypełnione różnymi
  stylami (kreskowanie, fale, szkic liniami). Efekt zaskakujący, ale
  chaotyczny.

Odrzucone, nie proponować: jedna ciągła linia (TSP), Sketch Curves, Sketch
Squares, Sketch Sweeping Curves, linie środkiem (centerline).

## Na koniec

- [ ] **Wersja 1.0**, kiedy właściciel uzna, że program jest gotowy.
