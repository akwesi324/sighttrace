# Use policy & scope

SightTrace is a **defensive** toolkit. It is built so that each tool only acts on something the
operator is entitled to act on, and so that it cannot be turned into a surveillance system.

## What SightTrace does

- **recon** — maps the attack surface of domains/IPs listed in an **authorized scope file**. Passive
  by default (certificate-transparency logs, DNS, document metadata). Active service probing is
  opt-in and still refused for any host outside the scope. Every target check is written to an
  append-only audit log (`~/.sighttrace/audit.log`).
- **faceauth** — **1:1** verification ("is this the enrolled person?") and passive liveness for an
  authentication flow you operate, on images provided to it.
- **privacy** — reports what metadata **your own** image files leak (GPS, device, timestamps).
- **defense** — flags possible image manipulation, and estimates how re-identifiable the faces in a
  dataset **you own** are, so you can reduce that exposure.

## What SightTrace does NOT do — by design

- It does **not** identify unknown people. There is no 1:N face search and no identity gallery.
- It does **not** locate or track any individual. It has no person-geolocation feature; the only
  location data it ever surfaces is the GPS tag inside an image **you** hand to the privacy tool, so
  you can remove it.
- It does **not** scrape social media, people-search sites, or any population-scale data.
- Recon has **no "scan anything" mode**. No scope file, no attestation, no run.

These are deliberate limits. Requests to add face-search, people-location, or cross-the-web tracing
are out of scope for this project and will not be implemented here.

## Your responsibilities

- Only list targets in a scope file that you are **authorized in writing** to test.
- For face verification, enroll and compare only people who have **consented** (e.g. your own users
  logging in).
- Follow the laws that apply to you — biometric-privacy (BIPA, GDPR Art. 9), computer-misuse, and
  anti-stalking laws among them. Authorization to test a system is not authorization to surveil a
  person.
