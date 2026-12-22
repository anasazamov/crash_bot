# 1xBet App Investigation Report (phone, 2026-12-22)

## Device / App
- Device: f494440e0512 (authorized, rooted, Android 11, MIUI)
- Package: org.xbet.client1, versionName=1xbet-prod-v260.4.0, versionCode=26004000
- firstInstallTime: 2026-12-19 17:03:12

## Network
- Phone on Wi-Fi hotspot of PC: SSID DESKTOP-88D92K2, IP 192.168.137.100 (route: 192.168.137.0/24 dev wlan0)
- Mobile data: OFF and could not be enabled (settings global mobile_data=0, mDataConnectionState=0 after `svc data enable`; likely no SIM data plan). Mobile-data DNS test therefore inconclusive: `ping 1xbet.com` -> unknown host, `ping 104.18.41.64` -> Network is unreachable (no route at all).

## App server reachability (over hotspot)
- App launches and WORKS despite the PC's broken network: UNSECURE prefs show GEO_IP_INFO countryCode=UZ, full game catalog loaded (ALL_GAMES_INFO_KEY), USER_SESSION_START_TIME_MS set.
- Logcat (12s after launch, pid 4222): no DNS/UnknownHost/ECONNREFUSED/timeout errors. Only benign noise: chromium "Failed to read DnsConfig", AGConnect/Huawei push init, ion/ACodec errors.
- Conclusion: the app reaches 1xbet servers fine over the same hotspot that breaks the PC browser — likely the app uses its own resolution (DoH or hardcoded IPs) or its endpoints evade the ISP SNI block.

## Session data
- shared_prefs/: authsdk.xml contains only `state_value=594d5914-b53f-44c5-9e3d-9f4fc39b0164` (OAuth state; NO tokens -> user not logged in via auth SDK).
- SECRET_SHARED_PREFERENCES.xml (8.6 KB): androidx EncryptedSharedPreferences (AES-GCM); keys AND values encrypted (key names are ciphertext, e.g. "ASqsE..."). Master key in Android Keystore; not decryptable without the keystore key. Same for SECURE_..._PASS / _TEMPORARY_CREDENTIALS / _UNCLEARABLE variants.
- UNSECURE_SHARED_PREFERENCES.xml: plaintext app config — geo UZ (countryId 192), PARTNER_BLOCK=true, COEF_TYPE_ID=3, game catalog JSON, session start time.
- WebView Cookies DB (/data/data/org.xbet.client1/app_webview/Default/Cookies, pulled to .qwen\app_cookies.db, 24 KB): schema valid, **0 cookie rows** — no web session cookies stored.
- app_webview/ contains only Default profile + variations files.

## Files produced
- .qwen\authsdk.xml, .qwen\secret_prefs.txt, .qwen\app_cookies.db, .qwen\mobile_dns.txt, .qwen\app_errors.txt / app_errors2.txt, .qwen\logcat_full.txt / logcat_full2.txt, .qwen\route.txt