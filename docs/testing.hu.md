[English](testing.md) · **Magyar**

# Tesztelés

## Stratégia

- **Unit és integrációs tesztek:** Vitest, bekapcsolt globálisokkal. A tesztfájlok a tesztelt kód mellett vannak (`*.test.ts`, `*.test.tsx`).
- **API-tesztek:** Supertest HTTP-szintű route-tesztekhez. Egy OpenAPI-szerződésteszt az API-t az OpenAPI-leírásához méri.
- **Webes tesztek:** Testing Library jsdommal. Akadálymentességi ellenőrzéshez az axe-core rendelkezésre áll.
- **End-to-end tesztek:** Playwright. A webes end-to-end csomag a hypervisor és a titoktár csonkjai (stub) ellen fut.
- **Adatbázis-migrációk:** a CI egy eldobható adatbázison alkalmazza őket, és az eredményt összeveti a sémával.
- **Oracle APEX modulok:** utPLSQL-csomagokkal tesztelve. A tesztkeretrendszer és a tesztcsomagok saját sémákban vannak, így a tesztkörnyezet soha nem módosítja az alkalmazássémát. A CI-ban ez a job alapértelmezésben csak tájékoztató jellegű, mert a tesztadatbázis nem mindig fut.
- **Először jellemzési tesztek.** Hiányos lefedettségű kód refaktorálása előtt először a jelenlegi viselkedést rögzítő tesztek készülnek. Új viselkedéshez a javítás előtt egy elbukó teszt kell.
- **Lefedettségi racsnik.** A lefedettségi küszöbök az API és a webalkalmazás Vitest-konfigurációjában vannak beállítva. Emelhetők, csökkenthetők soha.

Jelenlegi lefedettségi küszöbök:

| Workspace | Utasítások | Ágak | Függvények | Sorok |
| --- | --- | --- | --- | --- |
| API | 77% | 66% | 73% | 78% |
| Web | 86% | 79% | 78% | 87% |

## Mért tesztszámok

Minden szám a forrásfán mért érték, a `node_modules` nélkül. A bíráló által helyben futtatható csomagokat a README sorolja fel.

### Tesztfájlok típus szerint

| Típus | Hely | Fájlok |
| --- | --- | --- |
| Vitest (`*.test.ts`) | API | 136 |
| Vitest (`*.test.ts`, `*.test.tsx`) | Web | 63 (57 `.tsx`, 6 `.ts`) |
| Vitest (`*.test.ts`) | shared csomag | 1 |
| Vitest (`*.test.ts`) | CLI-csomag | 1 |
| **Vitest összesen** | | **201** |
| Playwright (`*.spec.ts`) | Web | 2 |
| Playwright (`*.spec.ts`) | APEX-szolgáltatás | 1 |
| **Playwright összesen** | | **3** |
| utPLSQL-csomagok (package spec és body) | APEX-szolgáltatás | 3 csomag (6 fájl) |

A használt parancsok, a repository gyökeréből futtatva:

```bash
# Vitest files per workspace
find . -type f \( -name '*.test.ts' -o -name '*.test.tsx' \) -not -path '*/node_modules/*' \
  | cut -d/ -f2-3 | sort | uniq -c

# .tsx share
find . -type f -name '*.test.tsx' -not -path '*/node_modules/*' | cut -d/ -f2-3 | sort | uniq -c

# Playwright files per workspace
find . -type f \( -name '*.spec.ts' -o -name '*.spec.tsx' \) -not -path '*/node_modules/*' \
  | cut -d/ -f2-3 | sort | uniq -c

# utPLSQL files
find . -type f -path '*/sql/ut/*' -not -path '*/node_modules/*' | wc -l
```

### API-tesztfájlok réteg szerint

| Réteg | Fájlok |
| --- | --- |
| services | 62 |
| routes | 36 |
| jobs | 17 |
| middleware | 7 |
| lib | 4 |
| providers | 4 |
| utils | 4 |
| forrásgyökér (health és OpenAPI-szerződés) | 2 |
| **Összesen** | **136** |

Parancs:

```bash
find apps/api -type f -name '*.test.ts' -not -path '*/node_modules/*' \
  | cut -d/ -f3-4 | sed 's|/[^/]*\.test\.ts$|/(root)|' | sort | uniq -c
```

### Tesztesetek deklarációi

A Vitest-fájlokban `it(` vagy `test(` hívással kezdődő sorok (a `.each(...)` formákkal együtt):

| Hely | Deklarációk |
| --- | --- |
| API | 1239 |
| Web | 353 |
| packages | 22 |
| **Összesen** | **1614** |

Parancs (helyenként egyszer futtatva):

```bash
grep -rEho --exclude-dir=node_modules --include='*.test.ts' --include='*.test.tsx' \
  '^\s*(it|test)(\.each\([^)]*\))?\(' apps/api | wc -l
```

Ez szöveges egyezés, nem futásidejű számlálás. A paraméterezett tesztek futáskor több esetre bomlanak, a nem sor elején kezdődő deklarációk pedig nem számítanak bele.
