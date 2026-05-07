# gdfolderlogs

Meghajtó- vagy könyvtárstruktúra pillanatkép készítő és összehasonlító eszköz Python nyelven.

Rekurzívan végigolvassa a megadott gyökérkönyvtárat, elmenti az összes fájl és könyvtár nevét, méretét és módosítási dátumát egy szövegfájlba, majd ezt a fájlt verziókezelt git repository-ban tárolja. Bármely két korábbi pillanatkép összehasonlítható, így pontosan látható, mi változott közöttük.

---

## Tartalom

- [Funkciók](#funkciók)
- [Követelmények](#követelmények)
- [Telepítés](#telepítés)
- [Konfiguráció](#konfiguráció)
- [Használat](#használat)
- [Snapshot formátum](#snapshot-formátum)
- [Projekt felépítése](#projekt-felépítése)
- [Példa munkamenet](#példa-munkamenet)

---

## Funkciók

- **Teljes meghajtó- vagy könyvtárscan** — rekurzív bejárás, minden fájl és alkönyvtár rögzítésével
- **Kizárási lista** — megadható útvonalak és fájlnév-minták, amiket a scan átugrik (rendszerkönyvtárak, ideiglenes fájlok stb.)
- **Verziókezelt pillanatképek** — minden scan eredménye automatikusan git commitba kerül egy önálló lokális repository-ban
- **Változásdetektálás** — bármely két pillanatkép összehasonlítható: megmutatja a hozzáadott, törölt és módosított fájlokat/könyvtárakat
- **Hatékony bejárás** — a kizárt könyvtárakat nem járja be (nem csak szűri az eredményt)
- **Windows reparse point kezelés** — a junction pointokat és symlinkeket automatikusan kihagyja, elkerülve a rendszerkönyvtárakban előforduló `WinError 6` hibát
- **Nincs felesleges commit** — ha a scan eredménye azonos az előzővel, nem keletkezik új commit

---

## Követelmények

- Python 3.11+
- [gitpython](https://gitpython.readthedocs.io/) (`pip install gitpython`)
- Git telepítve és elérhető a PATH-ban

---

## Telepítés

```bash
git clone https://github.com/gddemjen/gdfolderlogs.git
cd gdfolderlogs
pip install -r requirements.txt
```

---

## Konfiguráció

Másold le a sablon konfigurációs fájlt, majd szerkeszd meg:

```bash
cp config.toml.example config.toml
```

### `config.toml` felépítése

```toml
[scan]
root = "D:\\"                        # beolvasandó meghajtó vagy könyvtár gyökere
snapshot_dir = "snapshots"           # a snapshot git repo helye (relatív útvonal)
snapshot_filename = "snapshot.txt"   # a snapshot fájl neve a repo-n belül

[exclusions]
paths = [
    "C:\\Windows",
    "C:\\Program Files",
    "C:\\Program Files (x86)",
    "C:\\ProgramData",
]
patterns = [
    "*.tmp",
    "pagefile.sys",
    "hiberfil.sys",
    "swapfile.sys",
    "desktop.ini",
    "Thumbs.db",
    "NTUSER.DAT*",
    ".git",
]
```

### Konfigurációs mezők

| Mező | Leírás |
|---|---|
| `scan.root` | A beolvasás kiindulópontja. Lehet meghajtó gyökere (`D:\\`) vagy tetszőleges könyvtár. |
| `scan.snapshot_dir` | A snapshot git repository helye. Ha nem létezik, automatikusan létrehozza és inicializálja. |
| `scan.snapshot_filename` | A snapshot szövegfájl neve. |
| `exclusions.paths` | Teljes útvonalak, amiket (és alkönyvtáraikat) a scan kihagy. Kis/nagybetű-érzéketlen. |
| `exclusions.patterns` | Fájlnév-minták (glob), amiket minden szinten kiszűr (pl. `*.tmp`, `Thumbs.db`). |

> **Megjegyzés:** Az `exclusions.paths` alatti könyvtárakat a scan egyáltalán nem járja be — nem csupán kiszűri az eredményből. Ez gyorsabb és biztonságosabb rendszerkönyvtárak esetén.

> **Windows junction pointok:** A scan automatikusan kihagyja a Windows reparse pointokat (junction pointok, symlinkek), például `AppData\Local\Application Data` vagy `Documents and Settings`. Ezek régi kompatibilitási könyvtárhivatkozások, amelyeken az `os.stat()` `WinError 6 – The handle is invalid` hibát okozna. Nem szükséges őket felvenni az `exclusions.paths` listába.

---

## Használat

### Pillanatkép készítése

```bash
python gdfolderlogs.py scan
```

Végigolvassa a `root` könyvtárat, elmenti az eredményt, és git commitba rögzíti. Ha semmi nem változott az előző scan óta, nem keletkezik új commit.

Példa kimenet:
```
Scanning: C:\gdutils
  4 832 entries found.
Snapshot committed: a1b2c3d4
```

### Pillanatképek listázása

```bash
python gdfolderlogs.py log
```

Megjeleníti az összes korábbi scan listáját commit hash-sel és dátummal.

Példa kimenet:
```
a1b2c3d4  2026-05-04 14:32:10 UTC  snapshot 2026-05-04 14:32:10 UTC
e5f6g7h8  2026-05-03 09:15:44 UTC  snapshot 2026-05-03 09:15:44 UTC
b9c0d1e2  2026-05-01 22:00:01 UTC  snapshot 2026-05-01 22:00:01 UTC
```

### Két pillanatkép összehasonlítása

```bash
# Legutóbbi két scan összehasonlítása
python gdfolderlogs.py diff HEAD~1 HEAD

# Konkrét commit hash-ek megadásával
python gdfolderlogs.py diff e5f6g7h8 a1b2c3d4

# Három scan-nel ezelőtti állapot és a jelenlegi összehasonlítása
python gdfolderlogs.py diff HEAD~3 HEAD
```

Példa kimenet:
```
--- REMOVED (2) ---
  [file] C:\gdutils\old_backup.zip
  [dir]  C:\gdutils\archive\2025

+++ ADDED (3) +++
  [file] C:\gdutils\report_2026.xlsx  (245 120 bytes, 2026-05-04T13:45:00)
  [file] C:\gdutils\notes.txt         (1 024 bytes, 2026-05-04T10:00:00)
  [dir]  C:\gdutils\new_project

~~~ MODIFIED (1) ~~~
  [file] C:\gdutils\data.csv
         size:  102 400 → 204 800 bytes
         mtime: 2026-05-01T08:00:00 → 2026-05-04T13:50:00

Summary: 3 added, 2 removed, 1 modified
```

### Egyéb opciók

```bash
# Egyedi konfig fájl megadása
python gdfolderlogs.py --config /path/to/other.toml scan

# Súgó
python gdfolderlogs.py --help
python gdfolderlogs.py diff --help
```

---

## Snapshot formátum

A snapshot fájl tab-elválasztott szöveg, soronként egy bejegyzéssel, útvonal szerint rendezve:

```
<típus>\t<teljes_útvonal>\t<méret_byte>\t<mtime_ISO8601_UTC>
```

- `típus`: `F` = fájl, `D` = könyvtár
- Könyvtáraknál a méret mindig `0`
- A módosítási idő UTC időzónában, ISO 8601 formátumban tárolódik

Példa:
```
D	C:\gdutils	0	2026-05-04T13:00:00
D	C:\gdutils\docs	0	2026-05-03T09:00:00
F	C:\gdutils\docs\readme.txt	2048	2026-05-03T09:00:00
F	C:\gdutils\data.csv	204800	2026-05-04T13:50:00
```

A fájl determinisztikus: ugyanaz a könyvtárstruktúra mindig ugyanazt a szöveget adja — így a git diff értelmes és tömör.

---

## Projekt felépítése

```
gdfolderlogs/
├── gdfolderlogs.py          # belépési pont, CLI (argparse)
├── scanner.py             # rekurzív könyvtárbejárás, kizárások alkalmazása
├── snapshot.py            # sorosítás és visszaalakítás (szövegformátum)
├── differ.py              # két snapshot összehasonlítása
├── repo.py                # gitpython wrapper (init, commit, log, olvasás)
├── config.toml            # aktív konfiguráció (nincs verziókezelve)
├── config.toml.example    # konfig sablon
├── requirements.txt       # gitpython
├── .gitignore             # config.toml és snapshots/ kizárva
├── CLAUDE.md              # fejlesztői dokumentáció
└── snapshots/             # önálló git repo a pillanatképeknek (automatikusan jön létre)
    └── snapshot.txt       # az aktuális snapshot fájl
```

### Modulok röviden

| Modul | Felelősség |
|---|---|
| `gdfolderlogs.py` | Argumentumok feldolgozása, modulok összekötése |
| `scanner.py` | `os.walk`-alapú bejárás; a kizárt könyvtárakat nem járja be |
| `snapshot.py` | `Entry` lista → szöveg és vissza |
| `differ.py` | Két `Entry` lista összehasonlítása: added / removed / modified |
| `repo.py` | Git repo inicializálás, fájl commit, log lekérés, snapshot kiolvasás adott commitból |

---

## Példa munkamenet

```bash
# 1. Konfiguráció elkészítése
cp config.toml.example config.toml
# → szerkeszd meg: root, exclusions

# 2. Első pillanatkép
python gdfolderlogs.py scan
# Scanning: D:\
#   125 430 entries found.
# Snapshot committed: 4f8a1b2c

# 3. ... várakozás, fájlok változnak ...

# 4. Második pillanatkép
python gdfolderlogs.py scan
# Scanning: D:\
#   125 435 entries found.
# Snapshot committed: 9e3d0c7a

# 5. Mi változott?
python gdfolderlogs.py diff HEAD~1 HEAD

# 6. Összes pillanatkép listája
python gdfolderlogs.py log
```
