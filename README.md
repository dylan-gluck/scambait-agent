# 🎭 Scambait Voice Agent

An AI-powered voice agent that answers scam calls and wastes the caller's time by pretending to be a confused elderly person. Built with Twilio Media Streams and OpenAI's Realtime API.

**Every minute a scammer spends with Eugene is a minute they can't scam a real victim.**

## 🏗 Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   iPhone    │────▶│   Twilio    │────▶│  Your VPS   │────▶│   OpenAI    │
│ (forwards)  │     │  (number)   │◀────│  (FastAPI)  │◀────│ (Realtime)  │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
```

## 📋 Prerequisites

- **OpenAI API Key** with access to Realtime API ($20+ account balance recommended)
- **Twilio Account** (free trial works, ~$1/mo for number)
- **VPS** with public IP (DigitalOcean $4/mo droplet works great)
- **~30 minutes** for full setup

## 🚀 Quick Start

### Step 1: Get Your API Keys (10 min)

#### OpenAI API Key
1. Go to [platform.openai.com/api-keys](https://platform.openai.com/api-keys)
2. Create a new secret key
3. Make sure you have Realtime API access (requires usage-based billing tier)
4. Save your key: `sk-...`

#### Twilio Setup
1. Sign up at [twilio.com](https://www.twilio.com/try-twilio)
2. From Console, note your **Account SID** and **Auth Token**
3. Buy a phone number:
   - Go to Phone Numbers → Buy a Number
   - Search for your area code (or any number)
   - Purchase (~$1.15/month)
4. Save your new Twilio number: `+1...`

### Step 2: Deploy to VPS (15 min)

#### Option A: DigitalOcean (Recommended)

1. Create a Droplet:
   - Image: Ubuntu 24.04 LTS
   - Plan: Basic $4/mo (1GB RAM is fine)
   - Region: Choose closest to you
   - Authentication: SSH key recommended

2. SSH into your droplet:
   ```bash
   ssh root@YOUR_DROPLET_IP
   ```

3. Clone and deploy:
   ```bash
   # Download the project files (or scp them)
   mkdir -p /opt/scambait-agent
   cd /opt/scambait-agent
   
   # Create the files (copy from this repo)
   # ... or git clone if you've pushed to a repo
   
   # Configure environment
   cp .env.example .env
   nano .env  # Add your OPENAI_API_KEY
   
   # Run deployment script
   chmod +x deploy.sh
   sudo ./deploy.sh
   ```

#### Option B: Railway (Even Faster)

1. Push code to GitHub
2. Connect Railway to your repo
3. Add environment variables in Railway dashboard
4. Deploy automatically

#### Option C: Local Development (Testing)

```bash
# Install uv if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# Configure environment
cp .env.example .env
# Edit .env with your OPENAI_API_KEY

# Run the local development script (handles venv, deps, ngrok)
./start-local.sh

# Or manually:
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Expose with ngrok (in another terminal)
ngrok http 8000
```

### Step 3: Configure Twilio Webhook (5 min)

1. Go to your [Twilio Console](https://console.twilio.com)
2. Navigate to: Phone Numbers → Manage → Active Numbers
3. Click on your number
4. Under "Voice Configuration":
   - **Configure with**: Webhook
   - **A call comes in**: Webhook
   - **URL**: `https://YOUR_SERVER_IP/incoming-call` (or your ngrok URL)
   - **HTTP Method**: POST
5. (Optional) Under "Call Status Changes":
   - **URL**: `https://YOUR_SERVER_IP/call-status`
6. Click **Save Configuration**

### Step 4: Configure iPhone Call Forwarding (5 min)

#### Method A: Forward All Unknown Callers (Recommended)

iOS 18+ has a feature to forward silenced calls:

1. **Settings** → **Phone** → **Silence Unknown Callers** → **ON**
2. **Settings** → **Phone** → **Call Forwarding** → **ON**
3. Enter your Twilio number: `+1XXXXXXXXXX`

This will:
- Let calls from your contacts ring normally
- Forward unknown callers to your scambait agent

#### Method B: Conditional Call Forwarding (Carrier Codes)

If Method A doesn't work, use carrier codes. Open your Phone app and dial:

**Forward when unanswered (after 5 seconds):**
```
*61*+1XXXXXXXXXX*5#
```
Replace `+1XXXXXXXXXX` with your Twilio number.

**Forward when busy:**
```
*67*+1XXXXXXXXXX#
```

**Forward when unreachable:**
```
*62*+1XXXXXXXXXX#
```

**To disable forwarding later:**
```
##61#   (disable unanswered)
##67#   (disable busy)
##62#   (disable unreachable)
##002#  (disable ALL forwarding)
```

#### Method C: Carrier App (AT&T, Verizon, T-Mobile)

Most carriers have apps with call forwarding settings:
- **AT&T**: AT&T Call Protect app
- **Verizon**: My Verizon app → Manage Device → Call Forwarding
- **T-Mobile**: T-Mobile app or dial `#forward` 

#### Method D: Do Not Disturb + Forwarding

1. **Focus** → **Do Not Disturb** → **Allowed Notifications** → **Calls From: Contacts Only**
2. Enable Call Forwarding to your Twilio number
3. Enable DND

Unknown callers go straight to forwarding (your scambait).

### Step 5: Test It! 🎉

1. Call your iPhone from a number NOT in your contacts
2. Watch the magic happen
3. Check logs: `journalctl -u scambait-agent -f`

## 🎭 Customizing the Persona

Edit the `SCAMBAIT_SYSTEM_PROMPT` in `main.py` to change Eugene's personality.

### Alternative Personas Included:

**Confused Eugene (Default):** Elderly, hard of hearing, desperately lonely, goes on tangents

**Aggressive Comedian:** Recognizes the scam, does bad impressions, creates chaos

### Tips for Effective Scambaiting:

1. **Never hang up** - Make them end the call
2. **Sound genuinely helpful** - This keeps them engaged
3. **Waste time realistically** - Looking for glasses, writing slowly, etc.
4. **Ask THEM questions** - "Do you have a girlfriend?"
5. **Mishear consistently** - Numbers, names, everything

## 📊 Monitoring & Logs

**View live logs:**
```bash
journalctl -u scambait-agent -f
```

**Check service status:**
```bash
systemctl status scambait-agent
```

**Restart service:**
```bash
systemctl restart scambait-agent
```

**Log format shows:**
- 📞 Incoming calls with caller ID
- 🤖 What Eugene says
- 📊 Call duration (celebrate when > 60 seconds!)

## 💰 Cost Breakdown

| Service | Cost |
|---------|------|
| Twilio Phone Number | ~$1.15/month |
| Twilio Voice Minutes | ~$0.0085/min inbound |
| OpenAI Realtime API | ~$0.06/min audio |
| DigitalOcean Droplet | $4-6/month |
| **Total per call (5 min)** | **~$0.35** |
| **Monthly fixed costs** | **~$5-7** |

Worth every penny to waste scammer time!

## 🔧 Troubleshooting

### "WebSocket connection failed"
- Check nginx is running: `systemctl status nginx`
- Verify WebSocket config in nginx
- Check firewall allows ports 80/443

### "OpenAI connection error"
- Verify API key is correct in `.env`
- Check you have Realtime API access (requires paid tier)
- Look for rate limiting

### "No audio / silence"
- Check Twilio webhook is set to POST
- Verify URL is correct (http vs https)
- Check logs for media stream events

### "Call goes to voicemail instead"
- Disable iPhone voicemail: Call carrier, ask to disable
- Or set forwarding to happen faster (use `*61*NUMBER*5#` for 5 seconds)

### iPhone forwarding not working
- Some carriers block forwarding to VoIP
- Try Method D (DND + Forwarding)
- Contact carrier if persistent

## 🛡 Legal Notes

- This is for handling **unsolicited spam/scam calls to your own number**
- Recording laws vary by state/country - check your jurisdiction
- Don't use this to harass legitimate callers
- The displayed numbers on spam calls are usually spoofed - don't call back

## 🙏 Credits

- OpenAI Realtime API for the voice AI
- Twilio for telephony infrastructure
- Inspired by scambaiters like Kitboga and Jim Browning

## 📜 License

MIT License - Use freely, waste scammer time responsibly.

---

**Remember: Every minute Eugene spends with a scammer is a minute they can't spend scamming a real victim. You're doing a public service! 🦸**
