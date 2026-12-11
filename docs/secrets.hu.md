[English](secrets.md) · **Magyar**

# Titkok: tárolás és rotáció

Ez a dokumentum leírja, hol vannak a titkok, ki olvashatja őket, és hogyan cserélődnek (rotáció). Forrásai: ADR-002 (titoktárolás), ADR-006 (titkok kezdeti betöltése új példányoknál, javasolt) és a projekt titokkezelési szabályai.

## Alapelvek

- A titkokat a rendszer kriptográfiai véletlenszám-generátorral hozza létre, és azonnal eltárolja. Szolgáltatásjelszót ember nem talál ki és nem gépel be.
- Titokértéket soha nem írnak ki konzolra, naplóba, chatbe vagy verziókezelőbe. Legfeljebb a hossz, a hash vagy egy nagyon rövid előtag jeleníthető meg. A telepítési naplók maszkoltak.
- A titkok szigorú jogosultságú fájlokban, stdinen vagy fájlszinkronizálással mozognak, soha nem parancssori argumentumként.
- Az orchestrator hoston lévő környezeti fájl csak nem érzékeny konfigurációt tartalmaz.
- Ha egy titok kiszivárog, rotálják: új érték jön létre és kerül szétosztásra, majd a régit visszavonják.

## Két tár, eltérő szereppel

| Tár | Tartalom | Indok |
| --- | --- | --- |
| Üzemeltetői jelszókezelő (Bitwarden Secrets Manager) | Csak ami egy üres munkaállomásról induló telepítéshez kell: SSH-kulcsok, a telepítési konfiguráció, a tunneltoken, a CI runner és a külső helyszíni mentés hitelesítő adatai | Hidegindítási réteg. Ha egy titok nem kell a telepítés elindításához, nem kerül ide. |
| OpenBao | Minden más: generált gépi jelszavak, tokenek, szolgáltatásfiók-titkok és adminjelszavak | Futásidejű tár. Az értékeket a telepítés generálja és közvetlenül eltárolja. |

## Futásidejű tárolási modell (ADR-002)

- **KV v2:** a szolgáltatástitkok (szolgáltatáspéldányonként egy útvonal) és a platformtitkok tára.
- **Transit:** titkosítja azokat az érzékeny konfigurációs értékeket, amelyeket az API a PostgreSQL-ben tárol. A korábbi statikus helyi titkosítókulcs kikerült.
- **Szűkített orchestrator-token.** Az orchestrator soha nem birtokolja a titoktár root tokenjét. Első használatkor dedikált policyt hoz létre, és szűkíti a saját tokenjét.
- **Szolgáltatásonkénti AppRole.** Minden szolgáltatás-VM saját AppRole-hitelesítő adatot kap, amely csak az adott szolgáltatás titkait olvashatja.
- **Renderelés agenttel.** A VM-en futó OpenBao Agent a szükséges titkokat fájlokba rendereli, amelyeket a szolgáltatás beolvas.
- **Cserélhető háttértár.** Az API egy háttértár-absztrakción keresztül olvassa a titkokat, amelynek OpenBao-, Infisical- és Bitwarden-megvalósítása van.

```mermaid
flowchart TB
    subgraph host[Orchestrator host]
        ds[Konténer-titokfájlok<br/>kezdeti titkok]
        api[API]
    end
    subgraph bao[OpenBao]
        kv[KV v2<br/>platform- és szolgáltatástitkok]
        transit[Transit<br/>titkosítás / visszafejtés]
        audit[Audit device]
    end
    pg[(PostgreSQL<br/>titkosított konfigurációs értékek)]
    subgraph vm[Szolgáltatás-VM]
        agent[OpenBao Agent]
        files[Renderelt titokfájlok]
        svc[Szolgáltatás]
    end

    ds -->|olvasás induláskor| api
    api -->|szűkített orchestrator-token| kv
    api -->|érzékeny konfiguráció titkosítása| transit
    api --> pg
    agent -->|szolgáltatásonkénti AppRole,<br/>csak a saját útvonal| kv
    agent --> files --> svc
    kv -.-> audit
```

## Betöltési sorrend a konténer indulásakor

1. **Kezdeti (bootstrap) titkok**, amelyeknek a konténer indulása előtt létezniük kell (adatbázis- és gyorsítótár-jelszavak, tokenaláíró és API-kulcs-hash-elő titkok, a mentések titkosítási jelszava): konténer-titokfájlként csatolva.
2. **A titokkezelő háttértár hitelesítő adatai:** a konténer megkapja őket, hogy hitelesíthessen a beállított háttértárnál.
3. **Minden más platformtitok:** a konténer belépési pontja tölti be a beállított háttértárból, mielőtt a fő Node.js-folyamat elindul.

## Rotáció

| Mi | Hogyan |
| --- | --- |
| Platformtitkok | A platformtitkok felületéről vagy API-járól indított rotáció frissíti a Transittal titkosított konfigurációs sort, a titokkezelő háttértárban lévő másolatot és – ha írható – a konténer-titokfájlt. Adatbázis- és gyorsítótár-jelszavaknál a hostoldali titokfájlokat is frissíteni kell az újraindítás előtt. |
| Szolgáltatás-hitelesítő adatok, szerverek SSH-kulcsai, mentési kulcsok | Az API-ban dedikált rotációs jobkezelők vannak (hitelesítő adatok rotációja, az összes titok rotációja, szerver-SSH-kulcs rotációja, mentési kulcs rotációja). |
| Üzemeltetői SSH-kulcsok | Dokumentált kézi eljárás: új kulcspár, a nyilvános részek telepítése, ahol szükséges, feltöltés az üzemeltetői jelszókezelőbe, a régi kulcsok eltávolítása. |
| Image-aláíró kulcs | Dokumentált eljárás; a régi nyilvános kulcsok addig maradnak, amíg telepített image-nek szüksége van rájuk. Lásd: [supply-chain.hu.md](supply-chain.hu.md). |

Minden titokosztály ugyanazt az életciklust követi, amelyet az ADR-006 az új titokosztályok kötelező mintájává tesz:

```mermaid
flowchart LR
    a[Előzetes ellenőrzés<br/>a régi adat működik] --> b[Új generálása]
    b --> c[Az új ellenőrzése a<br/>valódi felhasználón]
    c --> d[Szétosztás]
    d --> e[A régi visszavonása]
    e --> f[Utólagos ellenőrzés]
```

A hozzáférések naplózását és a rotációs szabályok betartatását az OpenBao policyk és audit device-ok végzik (ADR-002).

## Infrastruktúra-állapot

Az OpenTofu-állapot érzékeny értékeket tartalmazhat. Teljes telepítéskor a munkaterületek állapota egy szigorú jogosultságú ideiglenes könyvtárba másolódik, onnan pillanatkép készül róla egy titkosított restic repositoryba, majd az ideiglenes másolat törlődik. Ha a titkosítás nem érhető el, a mentés elmarad; titkosítatlan tartalék megoldás nincs.

## Rendelkezésre állási kompromisszum

Ha a titoktár nem érhető el, a titkok olvasása és írása leáll. Ezért az API readiness probe-ja ellenőrzi a titoktár állapotát, az incidens-runbookok pedig tartalmaznak feloldási (unseal) eljárást.
