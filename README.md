# OV9281-kameran kalibrointi

Kalibrointiskripti ja tulokset OV9281-infrapunakameralle (mustavalkoinen, globaali suljin, 1280 × 800, 850 nm). Kameraa käytetään itse rakennetussa jääkiekon harjoituslaitteessa, jossa kamera seuraa kiekkoa.

Kalibroinnin jälkeen kameran polttoväli, optinen keskipiste ja objektiivin vääristymä tunnetaan, joten kiekon paikan voi muuntaa kuvan pikseleistä millimetreiksi.

## Tulos

Lopullinen kalibrointi: `calibration_paiva3/ov9281_calib.yaml`

| Suure | Arvo |
| --- | --- |
| Reprojektiovirhe | 1,06 px (38 kuvaa) |
| Polttoväli fx / fy | 995 / 986 px |
| Optinen keskipiste cx, cy | 537, 458 px |
| Kuvakoko | 1280 × 800 |

Metrin etäisyydellä yksi pikseli vastaa noin millimetriä, joten virhe on kiekonseurannan kannalta pieni.

## Kokeet

| Päivä | Lauta | Valo | Pito | Kuvia | Virhe (px) |
| --- | --- | --- | --- | --- | --- |
| 20.11.2026 | 1 (ruutu 31 mm) | keinovalo | käsissä | 35 | 1,15 |
| 20.11.2026 | 2 (ruutu 29,125 mm) | keinovalo | käsissä | 38 | 1,41 |
| 21.11.2026 | 2 | päivänvalo | käsissä | 45 | 1,68 |
| 21.11.2026 | 2 | päivänvalo | pöydällä | 31 | 1,25 |
| 21.11.2026 | 1 | päivänvalo | pöydällä | 38 | **1,06** |

Havainnot:

- **Laudan tasaisuus ratkaisee.** Molemmat laudat ovat puisia ja taitettavia. Kun lauta oli pöydällä ja kameraa liikutettiin, virhe pieneni noin neljänneksen. Valon määrä ei vaikuttanut virheeseen.
- **Objektiivin keskipiste on noin 100 px sivussa** kuvan keskeltä, ja se pysyi samana kaikissa kokeissa. Kalibrointi korjaa tämän.
- **Polttoväli muuttui päivien välillä noin 2 %**, todennäköisesti koska tarkennus liikkui. Tarkennus pitää lukita ennen lopullista kalibrointia.

## Kuvanopeus

Ensimmäisessä versiossa kuvanopeus jäi 10 kuvaan sekunnissa. Syy oli Windowsin kamerarajapinta: DirectShow pakottaa kameran pakkaamattomaan YUY2-muotoon, jota USB 2.0 ehtii siirtää täydessä koossa vain noin 10 kuvaa sekunnissa. Media Foundation (MSMF) antaa täydet 120 kuvaa sekunnissa.

`fps_test.py` mittaa jokaisen rajapinnan, kuvaformaatin ja resoluution yhdistelmän:

| Rajapinta | 1280 × 800 | 640 × 480 | 320 × 240 |
| --- | --- | --- | --- |
| DirectShow | 10 fps | 30 fps | 60 fps |
| Media Foundation | 120 fps | 120 fps | 60 fps |

Valotusaika rajoittaa kuvanopeutta: `--exposure -7` antoi noin 100–120 fps ja `--exposure -5` noin 65 fps.

## Käyttö

Vaatii Pythonin, OpenCV:n ja NumPyn:

```
pip install opencv-python numpy
```

Kalibrointi kameralla (8 × 8 -shakkilaudassa on 7 × 7 sisäkulmaa):

```
python calibrate_ov9281.py --square 31 --cols 7 --rows 7 --exposure -7 --out calibration_uusi
```

Näppäimet: välilyönti tallentaa kuvan, C laskee kalibroinnin ja Q lopettaa.

Uudelleenlaskenta tallennetuista kuvista ilman kameraa:

```
python calibrate_ov9281.py --square 31 --cols 7 --rows 7 --out calibration_uusi --from-images
```

Kuvanopeustesti:

```
python fps_test.py
```

## Seuraavaksi

- 850 nm:n IR-valaisin lyhyttä valotusta varten
- kalibroinnin käyttö kiekonseurannassa: kiekon paikka pikseleistä millimetreiksi
- tarkennuksen lukitus ja tarkistuskalibrointi, kun kamera on kiinni laitteessa
