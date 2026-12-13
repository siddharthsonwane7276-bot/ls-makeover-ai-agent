# LS Makeover AI Agent - free setup guide (Marathi + English)

Tujhya sister sathi surprise: WhatsApp AI agent, sarva free.

## 1. Meta WhatsApp Business API (free, ~30 min)
1. business.facebook.com var Meta Business account tayaar kara (free).
2. developers.facebook.com → Create App → Business type → Products madhe "WhatsApp" add kara.
3. API Setup page varun ghe:
   - Phone number ID
   - Temporary access token (test sathi free)
4. Tumcha salon number khadi WhatsApp Business number hava asel tar Meta madhe business verification karavi lagte; test number ni tumhi aatach test karu shakta.
5. Paise: customer ne pathavlela message la dilela reply (service conversation) free ahet Meta niyamane.

## 2. Code host kara (free)
Sop free host: Render.com (free web service)
1. render.com free account (GitHub free account pan lagel, code GitHub var upload kara).
2. New + → Web Service → repo select → Language: Python 3
   Build command: pip install flask requests
   Start command: python app.py
3. Environment variables (Settings → Environment):
   - WHATSAPP_TOKEN = Meta cha token
   - PHONE_NUMBER_ID = Meta cha ID
   - VERIFY_TOKEN = kayhi shabd (sarkha "lsverify")
   - OWNER_NUMBER = 919822828819 (Lalita cha number, + nako)
   - ADMIN_PASSCODE = gupit shabd (admin dashboard sathi)
   - SECRET_KEY = random shabd
4. Deploy → ek URL milel (sarkha https://ls-makeover.onrender.com)

## 3. Jodi lava (Meta webhook)
Meta WhatsApp API Setup → Webhooks:
- Callback URL: tumcha Render URL + /webhook
- Verify token: tumcha VERIFY_TOKEN → Verify kara

## 4. Chalu kara
- WhatsApp var number la "hi" pathva → agent reply karnar (Marathi/Hindi/English auto-detect)
- Booking flow: "booking" lihila ki nav, service, divas, vel, phone vicharto ani DB madhe save karto
- Admin dashboard: URL/admin → passcode → bookings, chats, settings (services/rates/timing) edit kara
- Daily 9 PM IST la owner la report yeto: aajchi bookings, messages, pending
- Owner la mahit padla ki ani vicharla ki: owner chya chat madhe agent swatah madat karto, tyane swatah reply karu shakta

## Notes
- Render free tier: 15 min inactivity var app sleep hot. UptimeRobot (free) madhe URL pinger taka tar app jaagt rahil.
- Services/rates placeholder ahet: admin settings madhe Lalita chya khari rates taka.
- App madhe admin passcode ghalayla vijrala: ADMIN_PASSCODE env var.
