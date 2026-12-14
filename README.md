# AlphaVault Quant Lab

แพลตฟอร์มคลังวิจัยกลยุทธ์เชิงปริมาณ 52 กลยุทธ์ (Zero Future Look-Ahead), Anti-Overfitting Firewall (DSR / CPCV / PBO / Block Bootstrap), Alpha Decay Governance, Multi-Asset & Stock/ETF-Only Portfolio Engines และ DCA Planner

## การรันบนเครื่อง (Local Full Compute Mode)
```powershell
pip install -r requirements-backtest.txt
python -u app.py --port 8787
```
เปิดเบราว์เซอร์ที่ `http://127.0.0.1:8787/` (รองรับ Simulate ปรับพารามิเตอร์สด + Auto-Sync ทุก 1 ชั่วโมง)

## การ Deploy ฟรีบน GitHub + Vercel
- `api/index.py` ใช้ Pure Python 3.11 stdlib เท่านั้น (ขนาด < 25 MB, อยู่ในลิมิต Vercel Hobby Free 100%)
- แสดงผลครบทั้ง 52 กลยุทธ์, Strategy Stock, Risk Tiers, All Weather, Clenow 2.0, Global+BTC, Apex Kelly, Rebalance & DD-Brake Tracker 6 แทร็ก และเครื่องคำนวณเงินต้น + DCA รายเดือนแบบสดบนเว็บ
- `.github/workflows/auto-sync.yml` อัปเดตข้อมูลตลาด 10 แหล่ง + เรท `USD/THB` + Backtest ทั้ง 52 ตัวอัตโนมัติหลังปิดตลาดสหรัฐฯ ทุกวันจันทร์–ศุกร์ แล้ว Commit ลง `api/_snapshot/` ให้ Vercel Deploy ใหม่อัตโนมัติ

### อัปเดต Snapshot ด้วยตนเองก่อน Push (ถ้าต้องการ)
```powershell
python -u build_vercel_snapshot.py
```
