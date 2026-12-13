# Bloom — endo care companion

A small, installable web app for people living with endometriosis.

## Features

**Rooms (Rooms tab)**
- Make as many rooms as you like: Family, Best friends, Partner, Mum… one person or a group.
- Each room has its own permanent meeting link, so it's "always open". By default that's a free Jitsi Meet room; you can paste your own Google Meet or Zoom link instead.
- **Open meet** does three things:
  1. opens the call in a new tab
  2. opens an email draft already addressed to everyone in the room, with the link in it (or a text message if the room only has phone numbers)
  3. shows a sheet with more ways to invite: email all, text all, WhatsApp, share sheet, copy, and a calendar invite (.ics)

**Today (daily tracker)**
- Sleep: hours and quality, against your goal
- Water: tap glasses, against your goal
- Diet: meals, possible trigger foods, anti-inflammatory foods
- Grounding exercises: a checklist with short how-tos
- Pelvic floor relief exercises: a checklist with short how-tos
- Meds: your own list, ticked off each day
- Pain level (0–10) and notes

**Calendar**
- A month view: each day shows six coloured bars (one per category) and the pain score
- Tap any past day to view or edit it
- Monthly summary: days each goal was met, average pain, most frequent trigger foods

**Setup**: goals, your name for invites, the med list, and backup export and import.

## Running it

Plain HTML, CSS and JS. Nothing to build or install.

```bash
cd endo-app && python3 -m http.server 8000
```

Open http://localhost:8000. To use it on a phone, host the folder anywhere static (GitHub Pages, Netlify, Vercel), open it, then choose "Add to Home Screen". It works offline.

## Privacy

All data stays in the browser on the device (`localStorage`). There's no server and no account.

## Limits and next steps

- **Invites need one tap to send.** A browser app can't send email or texts on its own, so Bloom prepares the message to everyone and you press send. To send invites fully automatically, add a small backend, for example an email API such as Resend or SendGrid, or Twilio for SMS, or create Google Calendar events with Meet links through the Google Calendar API.
- **Jitsi:** on meet.jit.si, the first person to join may be asked to sign in (Google, GitHub and others) to start the room. If you'd rather avoid that, paste a reusable Google Meet link into the room.
- **One device only:** data doesn't sync between devices yet. Use Export and Import backup to move it.
- Bloom is a self-care log, not medical advice.
