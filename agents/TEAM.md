# Project Team — AI Video Dubbing Pipeline

ทีมงานของโปรเจกต์นี้ถูกเลือกจากทีม EarthStrix SoftwareHouse ตามโจทย์ของงาน
(Python ML pipeline → ไม่ใช้ Frontend/Marketing เพราะยังไม่มี GUI ใน v1.0)

## Team Roster — scoped to this project

| # | ชื่อ | ตำแหน่ง | บทบาทในโปรเจกต์นี้ | Reports to |
|---|------|---------|---------------------|-----------|
| 1 | **Prae (แพร)** | COO / GM | Project oversight, scope guard, final approval | — |
| 2 | **MinJu (มินจู)** | Lead Engineer + R&D Lead | Spec owner, ML model strategy, architecture decisions | Prae |
| 3 | **Neen (นีน)** | Backend Specialist | Python implementation (dub.py + modules/), CLI | MinJu |
| 4 | **Mint (มิ้นต์)** | QA & DevOps Specialist | install.py, smoke tests, GPU/CPU validation | MinJu |

**ไม่อยู่ในทีมโปรเจกต์นี้:** Ploy (Frontend), BoomBim (Marketing) —
จะกลับมาเมื่อขยับไป v2.0 (Web UI) หรือช่วง launch

## When to consult which agent

| สถานการณ์ | ไปหาใคร |
|----------|---------|
| เปลี่ยน scope, ตัดฟีเจอร์, priority call | Prae |
| เพิ่ม/เปลี่ยน model, optimize timing algorithm, prompt tuning | MinJu |
| เขียน/แก้ module stage, CLI flags, config parsing, error handling | Neen |
| install script failing, dependency hell, CUDA issue, CI/benchmark | Mint |

## Working Agreements

- **Spec เป็น source of truth** — ถ้าจะแก้สิ่งที่ขัดกับ `AI_Video_Dubbing_Pipeline_Spec.md` ต้อง escalate ไป MinJu ก่อน
- **Pipeline linearity ห้ามแตะ** — 6 stages ต้องเรียงลำดับเหมือนเดิม (spec §2.1) การ parallelize ต้องคุยกับ MinJu
- **เพิ่ม dependency ใหม่** — Neen ขอให้ Mint approve ก่อนเพิ่มใน `requirements.txt` (ระวังขนาด + CUDA compat)
- **v1.0 lockdown** — ห้ามแอบเพิ่ม lip-sync, web UI, multi-language (spec §1.2 out-of-scope)

## Agent Profiles

รายละเอียดแต่ละคน:
- [Prae — COO / Project Lead](./admin/prae.md)
- [MinJu — Lead Engineer + R&D](./engineering/minju.md)
- [Neen — Backend Specialist](./engineering/neen.md)
- [Mint — QA & DevOps Specialist](./engineering/mint.md)
