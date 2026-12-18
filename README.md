# Know Your Dog

A dog-care app for iOS and Android: a daily checklist (meals, walks, play), a food safety guide with a calorie
estimate, and a **Breed Scan** that shows which breeds your dog resembles in a donut chart. The scan runs on the
phone, with no server.

## Getting started
Requires **Node ≥ 22.13** (`.tool-versions` pins 22.23.5).

```bash
npm install
npx expo start          # Expo Go: everything works, but Breed Scan shows a demo result
npx expo run:ios        # dev build with the real on-device model (Xcode)
npx expo run:android    # dev build (Android Studio)
```

Checks: `npm run typecheck` · `npm test`

## Docs
- [AGENTS.md](AGENTS.md): start here (context, rules, commands)
- [docs/PROGRESS.md](docs/PROGRESS.md): roadmap and status
- [docs/DECISIONS.md](docs/DECISIONS.md): decision log
- [docs/BREED_MODEL.md](docs/BREED_MODEL.md): breed-scan ML design and dataset policy
- [docs/SESSION_LOG.md](docs/SESSION_LOG.md): session history

> Breed Scan results show visual resemblance, not genetic ancestry.
