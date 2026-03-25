# Groq AI Chatbot — Render Deploy

## Fayllar
```
render-deploy/
├── app.py            ← Asosiy kod (bot + web server)
├── requirements.txt  ← Kutubxonalar
├── render.yaml       ← Render config
├── static/
│   └── index.html    ← Chiroyli chat UI
└── README.md
```

## Deploy qilish — 5 qadam

### 1. API kalitlarini oling
- **Telegram token** → @BotFather → /newbot
- **Groq API key** → https://console.groq.com (bepul)

### 2. GitHub ga yuklang
```bash
git init
git add .
git commit -m "Groq chatbot"
git remote add origin https://github.com/USERNAME/REPO.git
git push -u origin main
```

### 3. Render.com ga kiring
- https://render.com → Sign up (GitHub bilan)
- **New** → **Web Service**
- GitHub repo ni tanlang

### 4. Sozlamalar
| Maydon | Qiymat |
|--------|--------|
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python app.py` |
| Instance Type | **Free** |

### 5. Environment Variables
Render dashboard → **Environment** bo'limi:
```
TELEGRAM_TOKEN  =  123456789:ABCdef...
GROQ_API_KEY    =  gsk_...
```
**Save** → **Deploy** bosing!

## Natija
- Telegram bot ishlaydi
- `https://your-app.onrender.com` → Chiroyli chat UI
- `https://your-app.onrender.com/health` → Status tekshirish
