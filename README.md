# ARIA ATMS · Global Traffic Intelligence

**Automated Road Incident Assistant** — an open-source, vendor-neutral operations console and local traffic-event gateway. Built around ARIA's original deep navy, teal, blue and Outfit/Inter visual system.

> **Demonstration and engineering prototype.** Public views show synthetic traffic only. There are no connected government cameras, official speed limits, vehicle identities, automatic fines, real insurance decisions, medical diagnoses or external dispatch actions.

## Experience

- Animated anonymous traffic camera wall with configured speed values and synthetic detection overlays.
- Regional profiles for Telangana, Maharashtra, Karnataka, the United States, United Kingdom, Germany, UAE, Singapore, Australia, Brazil and South Africa. Add any new location and corridor.
- km/h or mph display, per-camera thresholds, speed observations and CSV export.
- Simulate collisions, stopped vehicles, speeding candidates and wrong-way candidates.
- Review and confirm or dismiss incidents; approve internal emergency, police, recovery and claim drafts; inspect audit history.
- Local browser extension launcher for Chrome/Edge.

## Architecture

```mermaid
flowchart LR
  C[Authorized CCTV / ATMS] --> W[Experimental camera worker or partner API]
  W --> G[Loopback Python gateway]
  G --> D[(SQLite)]
  G --> O[Operator console]
  O --> H[Human verification]
  H --> A[Internal workflow drafts]
  A --> D
  S[Synthetic traffic engine] --> P[Public static demo]
```

The public site and local console share the same interface. The site never stores or receives live camera feeds or personal data. The local engine records persistent observations, candidate incidents, workflow decisions and audit events. The current workflow coordinator is deterministic; it does not claim to use a trained accident model or an LLM.

## 1 · Public/demo mode

Requires Node.js 22+ and Python 3.10+; no npm dependencies or API keys.

```bash
npm test
npm run build
npm run dev
```

Open http://localhost:5173. Use **Simulate event → Confirm candidate → Response coordination**. You can configure new regions and speed thresholds from Settings. Public demo state is stored per-browser in localStorage.

For Vercel, import this GitHub repository and select **Other** (no framework). The build command is `npm run build`, output directory `dist`; `vercel.json` supplies both. Vercel hosts the static simulation, not a resident camera process.

## 2 · Run the local engine

Set a strong token before launching. Never commit tokens or camera credentials.

```bash
export ARIA_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
echo "$ARIA_TOKEN" # copy securely for local console sign-in
python backend/engine.py
```

On Windows PowerShell set `$env:ARIA_TOKEN` to a securely generated random value instead. Open http://127.0.0.1:8000, select **Connect local engine**, and enter the token. The local service binds only to loopback. In another terminal using the same token, run:

```bash
python backend/demo_ingest.py
```

This creates a synthetic lab camera and exercise in SQLite. Select its corridor. Local API records are separate from public demo state. API token is held only in browser memory. One common operator token is a local prototype control, not production identity/RBAC.

## 3 · Ingest authorized partner events

The token is required for all operational endpoints. Example (use only authorized assets and a confirmed configured limit):

```bash
curl -X POST http://127.0.0.1:8000/api/cameras \
  -H "Authorization: Bearer $ARIA_TOKEN" -H "Content-Type: application/json" \
  -d '{"id":"C001","region":"in-ts","corridor":"Surveyed test road","label":"Authorized camera","lat":17.38,"lon":78.49,"limit":100,"authorized":true}'
curl -X POST http://127.0.0.1:8000/api/observations \
  -H "Authorization: Bearer $ARIA_TOKEN" -H "Content-Type: application/json" \
  -d '{"cameraId":"C001","kmh":104,"calibrated":true,"source":"atms"}'
curl -X POST http://127.0.0.1:8000/api/incidents \
  -H "Authorization: Bearer $ARIA_TOKEN" -H "Content-Type: application/json" \
  -d '{"cameraId":"C001","type":"Suspected collision","severity":"high","source":"atms"}'
```

| Endpoint | Purpose |
|---|---|
| GET /api/health | Service status |
| GET /api/snapshot | Authenticated camera, speed, incident and audit records |
| POST /api/cameras | Register explicitly authorized source |
| POST /api/observations | Ingest calibrated km/h observation |
| POST /api/incidents | Ingest an incident candidate |
| POST /api/incidents/:id/action | Confirm/dismiss and record internal drafts |
| GET /api/frame/:id | Authenticated optional local preview |

## 4 · Experimental camera processing

```bash
python -m pip install -r backend/requirements-vision.txt
cp backend/camera.example.json camera.local.json
# Configure explicitly authorized video source, compatible SSD detector, class IDs,
# surveyed four-point ground-plane calibration and resolution. Validate first.
python backend/vision_worker.py --config camera.local.json
```

The OpenCV worker actually runs configurable SSD inference, anonymous nearest-centroid tracking, road-plane projection and timestamped displacement-based speed estimates. It refuses uncalibrated settings and excludes points outside the specified calibration polygon. Configure the image/world points in matching non-crossing order. This experimental tracker can lose IDs or misestimate speed due to occlusion, perspective, weather, frame timing and camera movement. It is **not validated** for fines, real emergencies or any official traffic enforcement. The model and video are not bundled; review model licenses and test on an authorized, controlled road before any operational use. Collision detection is supplied by partner ATMS events or manually simulated; no trained crash detector is shipped.

Preview capture is opt-in and local only. It may contain personal information; restrict access and define retention, redaction and consent before enabling it. Never expose the local server directly to the internet.

## 5 · Install optional extension

Chrome/Edge → Extensions → Developer mode → Load unpacked → select `extension/`. The compact launcher opens the local operator console; it does not scrape sites or request camera access. No store submission or developer fee is required for manual development installation.

## Tests

```bash
npm test
python -m unittest discover -s tests -p 'test_*.py'
npm run build
```

CI configuration is provided under .github/workflows. Tests cover speed conversions, thresholds, persistence, authorization, workflow gates, camera registration and export. Optional DNN inference requires OpenCV, an appropriate model and sample footage; the detector requires separate validation.

## Deployment roadmap

Before a pilot: camera access and governance agreements; validate detector and speed accuracy by site and environmental conditions; add RBAC/SSO, TLS, rate limiting, observability, artifact retention and encryption, backups, production database, isolation, verified emergency and recovery adapters and authorized routing protocols. The public demo has no automatic enforcement or emergency integration. An external authority must confirm live speed limits and legal requirements for each corridor.

Apache-2.0 · Open-source software; self-hosting compute, camera access and telecom are separate costs.

## 6 · Connected service network (local pilot)

The public dashboard retains its original **synthetic demo**. Its Service network
tab has fictional hospitals, ambulances, traffic police, OEM/multi-brand garages,
towing providers and insurers, with simulated response progress. No real service
is notified. The Real footage lab plays an authorized local file or webcam stream
privately in the browser; it does not run AI inference or upload that footage.

For actual local integration:

1. Start the Python engine and open its local operator console as described above.
   Connect using the operator token. Register an authorized camera with a region
   and corridor. Ingest events using the ATMS endpoint or create a human-reviewed
   candidate in the Real footage lab. The experimental vision worker supports
   configured local files, devices and RTSP sources (OpenCV support varies).
2. In **Service network**, register each participating provider with verified
   consent, service type, business location, supported brands and operational
   contact. Registration returns a scoped bearer token once. Share securely.
   Mark exercise-only providers as training-only; simulation events and
   operational providers cannot be mixed.
3. Open the local **Responder portal** (`/provider.html`) using that provider's
   token. Report availability and poll the provider-specific internal queue.
   Availability older than 15 minutes is stale, not a confirmed resource.
4. Verify the incident; select the desired provider and approve an internal
   request. Hospital and ambulance suitability must be confirmed independently.
   ARIA ranks registry entries by straight-line distance, brand compatibility
   and fresh reported availability; no road-route ETA or hospital capacity is inferred.
5. The responder reports acknowledgment, en route, arrival and completion (or
   decline). Optional coordinates accompany a status update; they are
   provider-reported, not GPS telemetry. The operator sees these updates on the
   next poll. It remains an internal coordination record, not an official dispatch.

| Endpoint | Authorized caller | Purpose |
|---|---|---|
| POST /api/camera-heartbeat | Operator/integration | Report camera connectivity |
| POST /api/providers | Operator | Register provider and issue its scoped token |
| POST /api/jobs | Operator | Queue a verified case to a registered provider |
| POST /api/jobs/:id/cancel | Operator | Cancel internal request |
| GET /api/provider/jobs | Provider | Poll own assigned requests |
| POST /api/provider/heartbeat | Provider | Report availability |
| POST /api/provider/jobs/:id/status | Provider | Report workflow status and optional position |

Operational provider records and requests persist in SQLite. Public demo records
remain in browser storage. There is no built-in global hospital/garage database:
actual providers must enroll, or an authorized regional directory adapter must be
integrated. The current portal is loopback-only; cross-organization access needs
a securely deployed API, individual identities, TLS, revocation, network access
controls, audit retention and partner agreements. Vercel hosts only the static
demo, not the Python operational engine. No police, EMS, hospital, OEM, policy or
insurance authority is currently connected. Do not use this prototype as the
sole emergency response mechanism. In an actual emergency, use the established
local emergency-response channels.
