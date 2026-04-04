# 1. Executive Summary

- **Observed:** `https://mm.1xbet.com/en/games/crash` parent page o'zi game runtime emas; u Vue-based host shell ichida `iframe.games-project-frame__item` orqali `https://mm.1xbet.com/games-frame/games/371?co=192&cu=87&lg=en&wh=55&tzo=5` embedded game frame'ni render qiladi.
- **Observed:** Game iframe bootstrap HTML juda kichik loader bo'lib, `cdn-config -> version.json -> gamscdn bundlelar` ketma-ketligi bilan real game SPA'ni yuklaydi.
- **Observed:** Real-time state `wss://mm.1xbet.com/games-frame/sockets/crash?...` WebSocket orqali keladi; frame formatlari SignalR JSON framing'iga mos (`{"protocol":"json","version":1}\u001e`, ping `{"type":6}`).
- **Observed:** UI lifecycle amalda `betting/countdown -> round start -> live cashout/profit updates -> crash -> next round stage` ketma-ketligida ishlaydi.
- **Observed:** Chart `canvas` emas, katta inline `SVG` bilan chiziladi; pin/shine position CSS inline style va coefficient formula orqali ko'chadi.
- **Likely:** Game SPA Vue 3 + Vuex + vue-router stack'ida, crash-specific microfrontend sifatida webpack chunklardan yig'iladi.
- **Likely:** `hd-api/external/*` va `fatman-api/*` client verification / analytics / experiment qatlamlari uchun ishlatiladi.

# 2. Tech Stack Guess

- **Observed:** Parent host DOM'da `data-v-*`, `vue-notification-group`, `#__V3_HOST_APP__`, `#__GAMES_APP__` va Vue-style scoped attribute'lar bor.
- **Observed:** `gamscdn` bootstrap bundle ichida `createApp`, `defineComponent`, `createRouter`, `vue 3.5.0`, `vuex 4.1.0`, `vue-router 4.4.5`, `vue-i18n 11.2.8` stringlari topildi.
- **Observed:** Real-time kutubxona chunk `https://gamscdn.com/web-v3/static/71504097.71504097.2c67f78974ee.js` ichida `HubConnectionBuilder`, `JsonHubProtocol`, `HubConnection`, `HttpTransportType.WebSockets` eksportlari bor.
- **Likely:** Parent app ham Vue microfrontend host; game iframe ham Vue microfrontend, lekin alohida deploy/CDN kanalida (`gamscdn.com/web-v3/`).
- **Unclear:** Pinia ishlatilgani ko'rinmadi; observed state manager signallari Vuex tomonga ko'proq og'adi.

# 3. DOM and Rendering Analysis

- **Observed:** Parent root: `body > #__V3_HOST_APP__ > ... > #remote-view > #__GAMES_APP__`; server HTML'da iframe yo'q, u client render bosqichida qo'shiladi.
- **Observed:** Runtime iframe container:

```html
<div class="games-project-frame games-project-page">
  <div class="games-project-frame__loader" style="display: none;"></div>
  <iframe class="games-project-frame__item" src="/games-frame/games/371?co=192&cu=87&lg=en&wh=55&tzo=5" style="height: 1956px;"></iframe>
</div>
```

- **Observed:** Parent page'da 4 iframe bor:
  `iframe.games-project-frame__item` -> live game,
  `iframe[name="sh-widget"]` -> `https://widget.suphelper.top/`,
  2 ta `about:blank` auxiliary iframe.
- **Observed:** Open shadow DOM host topilmadi.
- **Observed:** Game iframe DOM count ~565 node; `canvas=0`, `svg=12`, `script=2`.
- **Observed:** Game iframe top-level: `body > #app`, qolgan markup SPA render natijasi.

# 4. Assets and Bundles

- **Observed:** Parent scriptlar:
  `sys-static/sys-v3-host-app-static/Desktop/Default/entry-46a622c6de.js`,
  `sys-static/sys-games-app-static/Desktop/Default/entry-0d09ef5cb7.js`,
  `sys-static/sys-office-app-static/Desktop/Default/entry-2126708532.js`,
  `sys-static/sys-welcome-app-static/Desktop/Default/entry-cf5dbd48ab.js`,
  `hd-api/external/assets/hdf.js`,
  `captcha-api/assets/hunt-captcha.js`,
  `check-ob.js`,
  `widget.suphelper.top/widget.js`.
- **Observed:** Game iframe bootstrap `main.06dcebfb8e1b.js` va `apps_host-b2c-web-v3.bootstrap.98130127.a24138796121.js` bilan ko'p sonli lazy webpack chunklarni `gamscdn.com/web-v3/static/*` dan yuklaydi.
- **Observed:** Crash-specific code alohida bundle: `https://gamscdn.com/web-v3/mfs/game-crash/Crash-Desktop.79313455.0e934c38574a.js` va CSS `Crash-Desktop.79313455.8bb872698e46.css`.
- **Observed:** Largest JS bundles (encoded transfer): `__shared_base-app_ba7fe38e5c.js` ~488 KB, `gamscdn main.06dcebfb8e1b.js` ~109 KB, crash bundle ~33 KB, host bootstrap ~60 KB.
- **Observed:** Key CSS: `sys-ui/3.3.649/Desktop/Default/client.l.css` ~72 KB, `Crash-Desktop...css` ~10.7 KB.
- **Observed:** Examined key bundlesda `sourceMappingURL` trailer topilmadi.

# 5. Network Analysis

- **Observed:** Initial parent waterfall:
  `GET /en/games/crash` ->
  ko'p CSS ->
  host entry JS ->
  shared base JS ->
  `bff-api/config/group/get?...d.games` ->
  analytics/config fetchlar ->
  client-rendered iframe insertion.
- **Observed:** Iframe init flow:
  `GET /games-frame/games/371?...` ->
  `GET /games-frame/service-api/frontend/cdn-config?whence=55` ->
  `GET https://gamscdn.com/web-v3/version.json` ->
  `GET gamscdn main/bootstrap/chunks` ->
  `GET /games-frame/project?whence=55` ->
  `GET /games-frame/translations/version` ->
  `GET /games-frame/service-api/maintenance-mode` ->
  `GET /games-frame/service-api/games-preview/GetGamesActions?whence=55&language=en` ->
  WebSocket connect.
- **Observed:** No SSE/EventSource traffic kuzatilmadi.
- **Observed:** XHR/fetchlar ichida game-state HTTP polling topilmadi; live state WS orqali keladi.
- **Likely:** HTTP layer init/config/analytics uchun, WS layer esa round lifecycle uchun.

# 6. WebSocket / Real-time Transport

- **Observed:** URL:
  `wss://mm.1xbet.com/games-frame/sockets/crash?ref=1&gr=830&whence=55&fcountry=192&appGuid=games-web-host-b2c-web-v3&lng=en&v=1.5`
- **Observed:** Handshake headersda `Origin: https://mm.1xbet.com`, `Sec-WebSocket-Extensions: permessage-deflate; client_max_window_bits`; subprotocol header kuzatilmadi.
- **Observed:** Server 101 javobi `Access-Control-Allow-Origin: https://mm.1xbet.com`, `Access-Control-Allow-Credentials: true`, `Strict-Transport-Security` bilan qaytdi.
- **Observed:** Framing SignalR-style JSON text:
  client -> `{"protocol":"json","version":1}\u001e`
  server -> `{}\u001e`
  client -> `{"arguments":[{"activity":30,"currency":87}],"invocationId":"0","target":"Guest","type":1}\u001e`
- **Observed:** Ping/heartbeat bor:
  server inbound `{"type":6}`
  client outbound `{"type":6}`
- **Observed:** Passive sessionda reconnect holati ko'rinmadi.
- **Observed:** Secondary unrelated WS ham ochildi: `wss://mc.yandex.ru/solid.ws` (analytics).

# 7. Game State Lifecycle

- **Observed:** Passive capture timeline:
  `OnStage` -> `OnBetting` -> ketma-ket `OnBets` -> `OnStart` -> `OnCashouts`/`OnProfits` stream -> `OnCrash` -> yana `OnStage`.
- **Observed:** Example sequence:
  `OnStage l=11725578 ln=11725600`
  `OnBetting a=5998 w=2000`
  ~7.8s o'tib `OnStart l=11725578`
  active round davomida `OnCashouts`/`OnProfits`
  `OnCrash f=1.24`
  keyin `OnStage l=11725600 ln=11725632`
- **Observed:** UI poll ham shu transitionni ko'rsatdi:
  timer `3 -> 2 -> 1`,
  button text `PLACE A BET` -> `PLACE A BET (on the next round)`,
  graph hidden -> visible,
  counter `1.00x -> ...`,
  crashdan keyin graph freeze/reset va timer qaytadi.
- **Likely:** `OnBetting.a + OnBetting.w` pre-start countdownning ikki qismidir; observed delta `OnBetting -> OnStart` ~7.8s bo'lib `5998+2000 ≈ 8s` ga mos keladi.
- **Likely:** `OnStage` yangi current round va keyingi round id'ni e'lon qiladi (`l` current, `ln` next).

# 8. UI Components Map

- **Observed:** Main wrapper selectorlar:
  `.crash-wrapper`,
  `.crash-players-bets`,
  `.crash__game.crash-game`,
  `.crash-history`,
  `.crash-bet`.
- **Observed:** Chart area:
  `.crash-game__timeline`,
  `.crash-game__svg`,
  `.crash-game__counter`,
  `.crash-game__pin`,
  `.crash-game__shine`.
- **Observed:** Countdown:
  `.crash-game__timer.crash-timer`,
  `.crash-timer__counter`,
  `.crash-timer__segments`.
- **Observed:** Left panel totals/results:
  `.crash-total__value--players`,
  `.crash-total__value--bets`,
  `.crash-total__value--prize`,
  `.crash-results-table__row`.
- **Observed:** Bottom history:
  `.crash-history-table__row`,
  header cells `Date / Time / Round ID / Bet / Odds / Win`.
- **Observed:** Bet panel:
  `input#bet-input[data-testid="bet-input"]`,
  `.crash-bet-control__btn[data-testid="game-quick-bet-btn"]`,
  `.crash-bet-btn--autobet`,
  `.crash-bet-btn--play[data-testid="game-play-btn"]`,
  `button[data-testid="game-rules-btn"]`.
- **Observed:** DOM'da `ENABLE AUTOPLAY` va `PLACE A BET` ikkita bet block uchun ikki marta render bo'ladi.

# 9. Browser Storage and Session Artifacts

| Store | Key / Artifact | Evidence |
|---|---|---|
| localStorage | `RUMTS` | **Observed:** RUM timestamp cache |
| localStorage | `SUITABLE_DATA` | **Observed:** JSON cache with `expire` |
| localStorage | `__fatman_ab_tests`, `__fatman_uuid` | **Observed:** experiment / analytics identifiers |
| localStorage | `fp_d` | **Observed:** juda katta structured token blob; **Likely:** fingerprint / device verification artifact |
| localStorage | `progress` | **Observed:** `"100"` |
| sessionStorage | `__fatman_session` | **Observed:** analytics session metadata |
| sessionStorage | `sentryReplaySession` | **Observed:** replay/session recording metadata |
| sessionStorage | `welcome/rblor` | **Observed:** route state (`/en/games/crash`) |
| sessionStorage | `IFDBESPC` | **Observed:** boolean-like flag |
| IndexedDB | `AppStorage.app_storage.dictionariesVersion` | **Observed:** translation/version cache |
| Cookie | `PAY_SESSION`, `SESSION`, `auid` | **Observed:** httpOnly session identifiers |
| Cookie | `fatman_uuid`, `che_g`, `sh.session.id` | **Observed:** analytics/session IDs |
| Cookie | `lng`, `tzo`, `is12h`, `window_width`, `application_locale`, `platform_type` | **Observed:** locale/UI/device hints |

# 10. Security Observations

- **Observed:** Parent doc headers: `Content-Security-Policy: frame-ancestors 'self'`, `X-Frame-Options: SAMEORIGIN`, `Cache-Control: no-store, no-cache, must-revalidate`.
- **Observed:** Game iframe doc va static JS response'larda explicit CSP ko'rinmadi.
- **Observed:** Main game WS handshake `Access-Control-Allow-Origin: https://mm.1xbet.com`, credentials enabled.
- **Observed:** `check-ob.js` faqat dynamic `import.meta` support test qiladi va failure bo'lsa `/oldbrowser` ga yo'naltiradi; bu anti-debug emas.
- **Observed:** `check-rum.worker.js` worker image fetch timing o'lchaydi va `postMessage` orqali natija qaytaradi.
- **Observed:** `hd-api/external/assets/hdf.js` custom header/trace-id helper ko'rinishida.
- **Observed:** `hd-api/external/019d58da-...js` kuchli obfuscated; `canvas`, `audio`, `screen` stringlari bor.
- **Likely:** Obfuscated `hd-api/external/*` skriptlari client verification / anti-fraud / fingerprint qatlamiga tegishli.
- **Observed:** Examined bundlesda source map reference topilmadi.
- **Unclear:** Explicit anti-debugging `debugger`, devtools trap yoki integrity self-check kodi bevosita topilmadi.

# 11. Performance Observations

- **Observed:** Parent host render va iframe bootstrap orasida ko'p CSS/JS parallel yuklanadi; waterfall boshida CSS storm mavjud.
- **Observed:** Game frame bootstrap lightweight; og'irlik asosan lazy-loaded gamscdn chunks va host shared JS'da.
- **Observed:** Animation path timer va multiplier uchun `requestAnimationFrame` ishlatadi; iframe instrumentatsiyasida `rafCount` ~1317/20s kuzatildi.
- **Observed:** Crash bundle timer kodi `requestAnimationFrame(this.showTimer)` va RAF-based timeout wrapper ishlatadi.
- **Observed:** Narrow viewportda desktop bundle saqlanib qoladi; layout shrink bo'ladi, lekin observed sessionda alohida mobile bundle switch bo'lmadi.
- **Unclear:** Real mobile UA emulation bilan `Mobile` asset path ochiladimi-yo'qmi bu sessiyada sinov qilinmadi.

# 12. State Machine

```mermaid
stateDiagram-v2
    [*] --> HostPage
    HostPage --> GameIframeBootstrap: iframe inserted
    GameIframeBootstrap --> GameSPAReady: cdn-config + version + bundles
    GameSPAReady --> BettingOpen: OnStage + OnBetting
    BettingOpen --> BettingOpen: OnBets
    BettingOpen --> RoundLive: OnStart
    RoundLive --> RoundLive: OnCashouts / OnProfits
    RoundLive --> RoundCrashed: OnCrash
    RoundCrashed --> BettingOpen: next OnStage
```

- **Observed:** Bundle enum: `isPlanned=0`, `isWaiting=1`, `isAcceptingBets=2`, `isStarted=3`, `isEnded=4`, `isClosed=5`.
- **Likely:** `isAcceptingBets` = countdown/betting window, `isStarted` = live multiplier, `isEnded` = crashed/freeze state.

# 13. Tables of Requests / Messages / Fields

## HTTP / Fetch / XHR endpoints

| Endpoint | Method | Role | Evidence |
|---|---:|---|---|
| `/en/games/crash` | GET | parent host shell | **Observed** |
| `/games-frame/games/371?...` | GET | iframe bootstrap HTML | **Observed** |
| `/games-frame/service-api/frontend/cdn-config?whence=55` | GET | CDN base URL | **Observed** body `{"cdnUrl":"https://gamscdn.com/web-v3/","enabled":true}` |
| `https://gamscdn.com/web-v3/version.json` | GET | CDN health/version check | **Observed** body `"82708"` |
| `/games-frame/project?whence=55` | GET | project metadata | **Observed** body `{id:830, referenceId:1, whenceId:55}` |
| `/games-frame/translations/version` | GET | i18n version | **Observed** |
| `/games-frame/service-api/maintenance-mode` | GET | maintenance flag | **Observed** |
| `/games-frame/service-api/games-preview/GetGamesActions?...` | GET | promotions/actions metadata | **Observed** |
| `/games-frame/service-api/analytics/.../ab.json` | POST | experiment state | **Observed** request `{"w":55,"state":[]}` |
| `/games-frame/service-api/analytics/.../event.json` | POST | game analytics events | **Observed** |

## WebSocket messages

| Direction | Message | Observed fields | Evidence |
|---|---|---|---|
| out | protocol init | `protocol`, `version` | **Observed** |
| out | `Guest` | `activity`, `currency` | **Observed** |
| in | `OnRegistration` | `ok,u,l,ln,s,a,w,p,t,d,n,bid,won,kx,fs,v,q` | **Observed** |
| in | `OnStage` | `l,ln,ts` | **Observed** |
| in | `OnBetting` | `l,a,w,ts` | **Observed** |
| in | `OnBets` | `l,bid,n,q` | **Observed** |
| in | `OnStart` | `l,ts[,z]` | **Observed** |
| in | `OnCashouts` | `l,won,d,n,q` | **Observed** |
| in | `OnProfits` | `l,q` | **Observed** |
| in | `OnCrash` | `l,f,ts` | **Observed** |
| in/out | ping | `type:6` | **Observed** |
| in | invocation ack | `type:3, invocationId, result` | **Observed** |

## Selected field meanings

- **Observed:** `l` round/stage id sifatida barcha round-bound messagesda qaytadi.
- **Observed:** `ln` `OnStage` va `OnRegistration` da keyingi round id ko'rinishida keladi.
- **Observed:** `f` `OnCrash` da final crash multiplier bo'lib UI counter va round freeze bilan mos keladi.
- **Observed:** `bid` total bet volume bilan, `n` player/bet count bilan UI totalsga mos o'zgaradi.
- **Observed:** `won` `OnCashouts` va total winnings UI bilan parallel o'sadi.
- **Likely:** `q` incremental row payload bo'lib player/bet/cashout/profit diff'larini olib keladi.
- **Likely:** `a` va `w` countdownning ikki vaqt komponenti; `OnBetting -> OnStart` oralig'i bilan mos.
- **Unclear:** `d`, `t`, `kx`, `v.bu`, `v.bx`, `p`, `s` fieldlarining to'liq semantikasi passive observation bilan to'liq ochilmadi.

# 14. Unknowns and Hypotheses

- **Unclear:** `OnRegistration.s` state kodining barcha qiymatlari passive reload bilan to'liq xaritalanmadi, lekin `s=3` active round reload paytida ko'rindi.
- **Unclear:** `OnProfits` va `OnCashouts` `q[].u / q[].v / q[].k / q[].win` mapping'i to'liq documented emas; UI bilan qisman korrelyatsiya bor.
- **Unclear:** Real mobile UA bilan game boshqa asset tree yoki `/Mobile/` build oladimi-yo'qmi bu capture'da tekshirilmagan.
- **Likely:** Parent-host va iframe orasida `GPWebAppBridge` / `GPWebAppResizer` contract'i route/title/height/account-state coordination uchun ishlatiladi.
- **Likely:** `__shared_store` `postMessage` top-level microfrontendlar orasida state sync uchun.
- **Likely:** Obfuscated `hd-api/external` verification/fingerprint qatlami login yoki high-risk flows uchun ham ishlatilishi mumkin, lekin passive sessionda exploit yoki bypass tahlili qilinmadi.

# 15. Final Structured Conclusion

- **Observed:** Arxitektura ikki qatlamli: Vue-based parent host shell + alohida Vue/Vuex-based crash iframe microfrontend.
- **Observed:** Game init HTTP bootstrap bilan boshlanadi, lekin live round state deyarli to'liq WebSocket event stream bilan boshqariladi.
- **Observed:** Chart rendering SVG-based, countdown RAF-based, UI state esa explicit round-stage message'lari bilan yuradi.
- **Observed:** Parent-child bridge `postMessage` orqali route/title/iframe sizing va shared-store sync qiladi; game data esa `postMessage` bilan emas, crash WebSocket bilan keladi.
- **Observed:** Browser storage analytics/session/fingerprint artefactlariga boy; session cookie, `fatman`, `sentryReplaySession`, `fp_d`, IndexedDB dictionary version kuzatildi.
- **Likely:** Defensive qatlamda analytics, fingerprint va verification komponentlari bor, ammo aniq anti-debug trap yoki source map exposure topilmadi.
- **Unclear:** Bet/cashout action payloadlari passive mode'da intentionally tetiklanmadi; bundle ichida event nomlari bor, lekin active action schema bu reportda claim qilinmaydi.
