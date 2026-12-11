[English](supply-chain.md) · **Magyar**

# Ellátási lánc: CI pipeline

A CI saját üzemeltetésű GitLab-példányon, saját üzemeltetésű runnereken fut. A GitHub-repository tükör. Ez a dokumentum a pipeline szakaszait (stage) és jobjait sorolja fel úgy, ahogy a pipeline-definícióban szerepelnek.

## Szakaszok és jobok

| Szakasz | Job | Cél |
| --- | --- | --- |
| validate | lint | ESLint az API és a web workspace-ekre |
| validate | script-lint | A repository szkriptjeinek lintelése (a projekt lint szkriptjével) |
| validate | deploy-chain-check | Ellenőrzi, hogy a telepítési fázisgráf egyezik-e a fázisfüggvényekkel, kikényszeríti a VM-memória alsó határát, és próbafuttatási (dry-run) módban futtatja a láncot |
| validate | typecheck | TypeScript-típusellenőrzés |
| validate | supply-chain-pinning | Nincs lebegő tag a szolgáltatáskatalógusban, nincs ellenőrzőösszeg-ellenőrzés nélküli, csővezetékbe (pipe) kötött távoli telepítőszkript |
| validate | malware-scan | Kártevőkeresés YARA-szabályokkal |
| validate | openapi-sync | Ellenőrzi, hogy az OpenAPI-leírás szinkronban van-e |
| validate | check-circular | Körkörös importok felderítése (madge) |
| validate | check-boundaries | Modulhatár-szabályok (dependency-cruiser) |
| validate | check-deadcode | Nem használt fájlok és függőségek (knip) |
| test | unit-tests | Vitest-csomagok lefedettségi küszöbökkel |
| test | e2e-tests | Playwright end-to-end tesztek |
| test | migration-test | Minden Prisma-migrációt alkalmaz egy eldobható adatbázison, és ellenőrzi, hogy az eredmény egyezik-e a sémával |
| test | oracle-tests | utPLSQL-csomagok az Oracle APEX modulokhoz; alapértelmezésben csak tájékoztató jellegű |
| test | apex-e2e | Playwright UI smoke tesztek az APEX-hez; kézi indítású |
| test | sonarqube | SonarQube-elemzés; kézi indítású, opcionális, soha nem blokkol |
| build | build-api, build-web | Az API és a web workspace buildje |
| build | provenance | SLSA provenance előállítása |
| container | container-api, container-web | Image-ek építése és feltöltése, aláírás cosignnal; az API-job a provenance-tanúsítványt is csatolja |
| security | verify-provenance | Igazolja, hogy a provenance-tanúsítvány ellenőrizhető |
| security | sbom | Szoftver-anyagjegyzék (SBOM) generálása (CycloneDX-eszközökkel) és licencellenőrzés |
| security | trivy-api, trivy-web | Trivy image-szkennelés |
| security | sast | Statikus alkalmazásbiztonsági tesztelés (SAST) Semgreppel |
| security | secret-scan | Titokkeresés TruffleHoggal |
| security | secret-scan-history | Titokkeresés a git-előzményekben; ütemezett |
| security | dependency-audit | pnpm függőségaudit high súlyossági szinten |
| security | renovate | Függőségfrissítő bot; hetente ütemezett |
| release | release | Kiadás tagekre |

A konténer-, provenance-, aláíró, SBOM- és image-szkennelő jobok a fő ágon futnak. A release job tagekre fut. Egyes szkennelések ütemezetten is lefutnak.

```mermaid
flowchart LR
    subgraph validate
        v1[lint, script-lint]
        v2[typecheck]
        v3[supply-chain-pinning]
        v4[malware-scan]
        v5[openapi-sync]
        v6[check-circular,<br/>check-boundaries,<br/>check-deadcode]
        v7[deploy-chain-check]
    end
    subgraph test
        t1[unit-tests<br/>lefedettséggel]
        t2[e2e-tests]
        t3[migration-test]
        t4[oracle-tests,<br/>apex-e2e, sonarqube<br/>nem blokkoló]
    end
    subgraph build
        b1[build-api, build-web]
        b2[provenance]
    end
    subgraph container
        c1[container-api,<br/>container-web<br/>push + cosign aláírás]
    end
    subgraph security
        s1[verify-provenance]
        s2[sbom]
        s3[trivy-api, trivy-web]
        s4[sast]
        s5[secret-scan,<br/>secret-scan-history]
        s6[dependency-audit]
        s7[renovate]
    end
    subgraph release
        r1[release tagre]
    end
    validate --> test --> build --> container --> security --> release
```

## Image-aláírás és provenance

- Az image-eket **cosign** írja alá, statikus kulcspárral. A privát kulcs csak a védett ágak pipeline-jai számára érhető el. A nyilvános kulcs az ellenőrzéshez a repositoryban van.
- Kulcs nélküli (keyless) aláírás nincs, mert a nyilvános aláíró tanúsítványkiadó nem fogad el identitástokent saját üzemeltetésű GitLab-példányoktól. A kulcs nélküli aláíráshoz az aláíró infrastruktúrát is saját üzemeltetésben kellene futtatni.
- Az API-image **SLSA provenance**-tanúsítványt hordoz. Egy külön job ellenőrzi, hogy a tanúsítvány feldolgozható-e, mielőtt egy telepítés megbízna benne, a provenance-hibák pedig kemény kapuként működnek.
- Az ellenőrzés offline működik, nyilvános átláthatósági szolgáltatások hívása nélkül.
- Kulcscsere: új pár generálása, a védett CI-értékek cseréje, az új nyilvános kulcs commitolása, és a régi nyilvános kulcsok megtartása addig, amíg telepített image hivatkozik rájuk.

## Verziórögzítés

- A telepítések által használt konténer-image-ek digest szerint rögzítettek (ADR-004).
- Az API-image-ben lévő OpenTofu-bináris ellenőrzőösszeggel ellenőrzött (ADR-004).
- A szolgáltatáskatalógus nem használhat lebegő tageket; ezt a pinning-ellenőrzés kényszeríti ki.

## Runnerek szétválasztása

A konténerépítő, aláíró, provenance-ellenőrző és image-szkennelő jobok dedikált build runneren futnak. Minden más job egy általános runneren fut. A jobtagek diszjunktan tartják a két halmazt, így a validálási jobok függőségtelepítése nem fut azon a gépen, amely az image-eket építi és aláírja.

## Minőségi racsnik

A lefedettségi küszöbök, a körkörös függőségek engedélylistája, a modulhatár-szabályok és a holtkód-ellenőrzések csak szigorodhatnak. Egy kapu lazításához írásos indoklás kell.
