# Kaip įdėti Kalėdų eglutę + „Wham! – Last Christmas“ jungiantis į Immich

## 1 žingsnis — Įdėkite dainą
Įdėkite savo MP3 failą į `web-splash/` aplanką tiksliu pavadinimu:
```
web-splash/last-christmas.mp3
```
*(Galite iškart pasibandyti lokaliai Windows kompiuteryje tiesiog dukart spustelėję `web-splash/index.html`!)*

---

## 2 žingsnis — Prijungimas prie Immich (pasirinkite savo variantą)

### A variantas: Turite Immich per Docker Compose
1. Nukopijuokite visą `web-splash/` aplanką (su `index.html`, `nginx.conf`, `last-christmas.mp3`) šalia savo Immich `docker-compose.yml`.
2. Paleiskite kartu su `docker-compose.xmas.yml`:
   ```bash
   docker compose -f docker-compose.yml -f web-splash/docker-compose.xmas.yml up -d
   ```
   *(Jei norite, kad veiktų per tą patį `2283` portą, `docker-compose.xmas.yml` pakeiskite `2284:80` → `2283:80`, o originaliame `immich-server` užkomentuokite `ports: - 2283:2283`.)*
   *(Pastaba: standartiniame Immich `docker-compose.yml` serviso pavadinimas yra `immich-server`; jei pas jus kitoks, pakeiskite `immich-server:2283` faile `nginx.conf`.)*

### B variantas: Naudojate Nginx Proxy Manager (NPM)
1. Įdėkite `web-splash/` aplanką į NPM konteinerį (pvz. prijungtą kaip `/data/xmas-splash`).
2. NPM -> savo Immich *Proxy Host* -> **Advanced** -> **Custom Nginx Configuration** įklijuokite:
   ```nginx
   location ^~ /xmas-splash/ {
       alias /data/xmas-splash/;
       add_header Cache-Control "no-cache";
   }
   location = / {
       if ($cookie_xmas_seen != "1") {
           rewrite ^ /xmas-splash/index.html last;
       }
       proxy_pass $forward_scheme://$server:$port;
       include conf.d/include/proxy.conf;
   }
   ```

### C variantas: Naudojate Caddy
`Caddyfile` prie savo Immich domeno:
```caddyfile
immich.jusu-domenas.lt {
    handle_path /xmas-splash/* {
        root * /srv/xmas-splash
        file_server
    }

    @first_visit {
        path /
        header Accept *text/html*
        not header Cookie *xmas_seen=1*
    }
    handle @first_visit {
        rewrite * /index.html
        root * /srv/xmas-splash
        file_server
    }

    reverse_proxy immich-server:2283
}
```

## Papildomi nustatymai (`index.html` viršuje)
- `COOKIE_MAX_AGE_SEC = 60 * 60 * 12` — kiek sekundžių nebekartoti eglutės (12 val.); įrašius `0` rodys kiekvieną kartą atidarius naują naršyklės langą.
- `AUTO_ENTER_AFTER_SHOW = false` — pakeitus į `true`, po 24 s automatiškai nukreips į Immich.
- Valdymas peržiūroje: `1` / `2` / `3` keičia spalvų temą, `0` kartoja nuo pradžių, `Esc` įeina į Immich.
