/* AlphaVault Quant Lab - Complete 72-Term Quant, Trading, Options, Macro & MT5 Glossary */
/* Flat Graphite aesthetic aligned with heydamir/unslop (no emojis, no em-dashes, no prose exclamation marks). */
(function () {
  "use strict";

  const GROUPS = [
    { id: "perf", label: "1. วัดผลตอบแทน (15)" },
    { id: "risk", label: "2. ความเสี่ยง & DD (13)" },
    { id: "val", label: "3. สถิติ & กัน Overfit (16)" },
    { id: "port", label: "4. จัดพอร์ต & Sizing (12)" },
    { id: "math", label: "5. โมเดล & Regime (12)" },
    { id: "macro", label: "6. ออปชัน & มหภาค (12)" },
    { id: "mt5", label: "7. บอท MT5 & Exness (10)" }
  ];

  const TERMS = [
    // ===================== 1. PERF (10) =====================
    {
      id: "cagr",
      group: "perf",
      term: "CAGR (Compound Annual Growth Rate / อัตราโตทบต้นต่อปี)",
      plain: "บอกว่าเงินลงทุนเติบโตเฉลี่ยกี่เปอร์เซ็นต์ต่อปีแบบคิดดอกเบี้ยทบต้น ถ้าถือต่อเนื่องยาวหลายปี",
      detail: "คำนวณจาก (มูลค่าปลายงวด / มูลค่าต้นงวด)^(1 / จำนวนปี) - 1 ต่างจากค่าเฉลี่ยเลขคณิตตรงที่สะท้อนผลของการขาดทุนแล้วต้องฟื้นตัวจริง (Volatility Drag) จึงเหมาะเทียบกลยุทธ์ที่รันคนละช่วงเวลา",
      benchmark: "เทียบดัชนี SPY ระยะยาว ~10% ถึง 14% ต่อปี | กลยุทธ์ Multi-Asset DD ต่ำดี ~8% ถึง 15% | CAGR สูงเกิน 40% ต่อปีต้องตรวจ Leverage และ Overfit เสมอ",
      example: "ลงทุน 100,000 บาท ผ่านไป 5 ปีเป็น 161,051 บาท จะได้ CAGR = (1.61051)^(1/5) - 1 = 10.0% ต่อปี แต่ถ้าปีแรก -50% แล้วปีที่สอง +50% เฉลี่ยเลขคณิตคือ 0% ส่วน CAGR ติดลบเหลือ -13.4% ต่อปี",
      usedIn: ["view-stock", "view-tiers", "view-academy", "strategy-blender-panel"],
      keywords: "cagr annual return growth rate ทบต้น ต่อปี ผลตอบแทน"
    },
    {
      id: "sharpe",
      group: "perf",
      term: "Sharpe Ratio (SR / ผลตอบแทนต่อความเสี่ยงรวม)",
      plain: "ตัวชี้วัดยอดนิยมบอกว่าได้กำไรส่วนเกินกี่หน่วย ต่อทุก 1 หน่วยความผันผวน (ทั้งขาขึ้นและขาลง)",
      detail: "สูตรคือ (ผลตอบแทนเฉลี่ยต่อปี - ดอกเบี้ยไร้ความเสี่ยง Rf) / ส่วนเบี่ยงเบนมาตรฐานต่อปี (Volatility) ข้อจำกัดคือลงโทษความผันผวนขาขึ้นเหมือนขาลง และอ่อนไหวต่อผลลัพธ์ที่มีหางอ้วน (Fat Tail) หรือลองทดสอบหลายรอบ",
      benchmark: "< 0.4 อ่อน | 0.5 ถึง 0.8 พอใช้ (SPY ~0.8) | 0.8 ถึง 1.2 ดีมากระดับพอร์ตจริง | > 2.0 ต้องระวัง Overfit, Look-Ahead หรือ Martingale",
      example: "กลยุทธ์ A กำไร 20% ความผันผวน 25% (Rf 4%) ได้ Sharpe = (20-4)/25 = 0.64 | กลยุทธ์ B กำไร 14% ความผันผวน 10% ได้ Sharpe = (14-4)/10 = 1.00 แปลว่า B คุ้มความเสี่ยงกว่าและเติมขนาดพอร์ตได้สบายใจกว่า",
      usedIn: ["view-stock", "view-lab", "view-academy", "cockpit-mt5audit-panel"],
      keywords: "sharpe ratio sr volatility risk adjusted return"
    },
    {
      id: "sortino",
      group: "perf",
      term: "Sortino Ratio (ผลตอบแทนต่อความเสี่ยงเฉพาะขาลง)",
      plain: "คล้าย Sharpe Ratio แต่คิดเฉพาะความผันผวนตอนขาดทุน ไม่ลงโทษกลยุทธ์ที่แกว่งแรงเฉพาะตอนกำไรพุ่ง",
      detail: "ใช้ Downside Deviation (วัดเฉพาะวันที่ผลตอบแทนต่ำกว่าเป้าหมายหรือ 0%) เป็นตัวหาร จึงเหมาะมากกับกลยุทธ์ Trend Following หรือ Crypto ที่มีแท่งกำไรพุ่งแรงเป็นระยะ",
      benchmark: "ควรสูงกว่า Sharpe | < 0.8 ต่ำ | 1.0 ถึง 1.8 ดี | > 2.0 แข็งแกร่ง (เทียบควบคู่กับ MaxDD และจำนวนไม้เสมอ)",
      example: "บอททองคำแท่งเขียวพุ่ง +8% บ่อยแต่เวลาขาดทุนตัดสั้น -1% ค่า Sharpe อาจดูแค่ 1.1 แต่ Sortino พุ่งเป็น 2.3 เพราะการแกว่งส่วนใหญ่เกิดฝั่งกำไร",
      usedIn: ["view-stock", "view-academy", "cockpit-mt5audit-panel"],
      keywords: "sortino ratio downside deviation ขาลง"
    },
    {
      id: "calmar",
      group: "perf",
      term: "Calmar Ratio (CAGR เทียบ Max Drawdown)",
      plain: "บอกว่าได้กำไรเฉลี่ยต่อปีกี่เท่า เมื่อเทียบกับจุดขาดทุนลึกที่สุดที่เคยเจอในอดีต",
      detail: "สูตรคือ CAGR / |Max Drawdown| (บางแหล่งใช้ข้อมูล 3 ปีล่าสุด) เป็นตัวเลขที่นักลงทุนเงินจริงชอบมากเพราะวัดความคุ้มค่ากับความเจ็บปวดทางใจสูงสุด",
      benchmark: "< 0.4 เสี่ยงเจ็บหนัก | 0.5 ถึง 1.0 ดี (SPY ~0.42) | > 1.0 ดีมาก | > 3.0 ให้ตรวจว่ามีช่วงวิกฤตใหญ่พอในชุดข้อมูลหรือยัง",
      example: "Omni Meta ทำ CAGR 8.07% และ MaxDD -11.14% ได้ Calmar = 0.72 ส่วนถือ SPY ได้ CAGR 14.5% และ MaxDD -33.7% ได้ Calmar = 0.43 แปลว่า Omni Meta เจ็บตัวน้อยกว่ามากต่อหน่วยกำไร",
      usedIn: ["view-stock", "view-tiers", "omni-meta-panel", "cockpit-mt5audit-panel"],
      keywords: "calmar ratio cagr maxdd drawdown"
    },
    {
      id: "profit_factor",
      group: "perf",
      term: "Profit Factor (PF / กำไรรวมหารขาดทุนรวม)",
      plain: "ทุกๆ 1 ดอลลาร์ที่กลยุทธ์เสียไป มันทำกำไรกลับมาได้กี่ดอลลาร์",
      detail: "สูตรคือ Gross Profit / |Gross Loss| (หลังหักค่าคอมมิชชันและ Swap แล้ว) ใน AlphaVault MT5 Analyzer มีทั้ง PF แบบดอลลาร์และ PF แบบ Equal-Weight (กันพอร์ตทบต้นที่ไม้หลังๆ เงินใหญ่กว่าไม้แรกบิดเบือนค่า PF)",
      benchmark: "< 1.0 ขาดทุน | 1.1 ถึง 1.3 บางเกินไป (แพ้ต้นทุนง่าย) | 1.4 ถึง 2.0 แข็งแรง | > 3.0 ต้องตรวจจำนวนไม้และหางขาดทุนซ่อน",
      example: "ชนะรวม 15,000 USD แพ้รวม 10,000 USD ได้ PF = 1.50 แต่ถ้าเปิด Double-Cost Stress (ต้นทุนเพิ่ม 2 เท่า) แล้ว PF หลุดต่ำกว่า 1.10 แปลว่ากลยุทธ์เปราะบางต่อค่า Spread",
      usedIn: ["cockpit-mt5audit-panel", "mt5-bot-panel", "view-lab"],
      keywords: "profit factor pf gross profit loss eq weight"
    },
    {
      id: "expectancy",
      group: "perf",
      term: "Expectancy (ค่าคาดหวังต่อ 1 ไม้เทรด)",
      plain: "โดยเฉลี่ยแล้ว ทุกครั้งที่กดเปิด 1 ออเดอร์ เราคาดว่าจะได้หรือเสียเงินเท่าไหร่",
      detail: "สูตรคือ (WinRate x กำไรเฉลี่ย) - (LossRate x ขาดทุนเฉลี่ย) สำหรับพอร์ตทบต้นใน MT5 Analyzer จะคำนวณเป็นเปอร์เซ็นต์เทียบ Equity ณ เวลานั้น (% Eq) เพื่อไม่ให้ไม้ท้ายๆ ที่มีเงินหลักล้านบิดเบือนค่าเฉลี่ย",
      benchmark: "ต้อง > 0 อย่างมีนัยสำคัญหลังหักต้นทุน และควรสูงกว่าค่า Spread + Commission เฉลี่ยอย่างน้อย 3 เท่าขึ้นไป",
      example: "ชนะ 40% ได้เฉลี่ย +3% Eq และแพ้ 60% เสียเฉลี่ย -1% Eq จะได้ Expectancy = (0.40 x 3) - (0.60 x 1) = +0.60% Eq ต่อไม้",
      usedIn: ["cockpit-mt5audit-panel", "exness-trade-planner-panel", "view-academy"],
      keywords: "expectancy ev expected value ต่อไม้ eq"
    },
    {
      id: "payoff_ratio",
      group: "perf",
      term: "Payoff Ratio / Reward-to-Risk (AvgWin / AvgLoss)",
      plain: "เวลาชนะได้เงินก้อนใหญ่กว่าเวลาแพ้กี่เท่า",
      detail: "คำนวณจากกำไรเฉลี่ยของไม้ชนะ หารด้วยขนาดขาดทุนเฉลี่ยของไม้แพ้ สาย Trend Following มัก Win Rate ต่ำ (35% ถึง 45%) แต่อยู่รอดและโตแรงเพราะ Payoff สูง 2.0 ถึง 3.5 เท่า",
      benchmark: "Win Rate 35% ต้อง Payoff > 1.9 จึงจะคุ้ม | Win Rate 50% ควร Payoff > 1.2 | Payoff < 0.5 ต้อง Win Rate > 70% จึงไม่พัง",
      example: "บอทชนะเฉลี่ย +240 USD แพ้เฉลี่ย -120 USD ได้ Payoff = 2.00 เท่า ต่อให้ทายถูกแค่ 4 ใน 10 ไม้ก็ยังทำกำไรสุทธิได้",
      usedIn: ["cockpit-mt5audit-panel", "view-academy"],
      keywords: "payoff ratio risk reward rr avg win loss"
    },
    {
      id: "win_rate",
      group: "perf",
      term: "Win Rate (อัตราชนะ %)",
      plain: "จำนวนไม้ที่ปิดกำไรสุทธิเป็นกี่เปอร์เซ็นต์ของไม้ทั้งหมดที่เทรด",
      detail: "Win Rate สูงไม่ได้แปลว่ากำไรดี เพราะถ้าชนะ 90% ครั้งละ 10 USD แต่แพ้ 10% ครั้งละ 200 USD สุทธิยังขาดทุน ต้องอ่านคู่ Payoff Ratio และ Expectancy เสมอ",
      benchmark: "Trend Following ปกติ 30% ถึง 48% | Swing/Mean Reversion 50% ถึง 68% | > 85% ให้สงสัย Grid/Martingale ไม่ตั้ง SL",
      example: "เทรด 100 ไม้ ชนะ 52 ไม้ แพ้ 48 ไม้ Win Rate = 52% หาก Payoff 1.3 จะแข็งแรงมาก แต่หาก Win Rate 92% แต่ไม้แพ้ครั้งเดียว -40% พอร์ตถือว่าอันตราย",
      usedIn: ["cockpit-mt5audit-panel", "mt5-bot-panel", "view-academy"],
      keywords: "win rate hit rate อัตราชนะ"
    },
    {
      id: "sqn",
      group: "perf",
      term: "SQN (System Quality Number / Van Tharp)",
      plain: "คะแนนวัดความเสถียรของค่า Expectancy ต่อไม้ เทียบกับความแกว่งและจำนวนไม้ที่เทรด",
      detail: "สูตรคือ sqrt(min(N, 100)) x (Mean R / Std R) หรือขยายตามจำนวนไม้ในบางรายงาน ยิ่ง SQN สูงแปลว่าผลกำไรต่อไม้สม่ำเสมอและเชื่อถือได้ง่ายขึ้น",
      benchmark: "< 1.6 ยากต่อการเทรด | 1.6 ถึง 2.0 พอใช้ | 2.0 ถึง 2.5 ดี | 2.5 ถึง 3.0 ดีมาก | > 5.0 ระวัง Overfit",
      example: "สองระบบได้ Expectancy +0.4R เท่ากัน แต่ระบบแรกผลแกว่ง -1R ถึง +5R ส่วนระบบสองผลสม่ำเสมอ -1R ถึง +1.5R ระบบสองจะได้ SQN สูงกว่าและปั้นขนาดพอร์ตง่ายกว่า",
      usedIn: ["cockpit-mt5audit-panel", "view-academy"],
      keywords: "sqn system quality number van tharp"
    },
    {
      id: "alpha_beta",
      group: "perf",
      term: "Alpha & Beta (กำไรฝีมือแท้ เทียบแรงเหวี่ยงตามตลาด)",
      plain: "Beta บอกว่าพอร์ตขยับตามตลาดหุ้นกี่เท่า ส่วน Alpha บอกว่าทำกำไรเกินกว่าความเสี่ยงตลาดที่รับมาเท่าไหร่",
      detail: "คำนวณจากสมการถดถอย (Regression) ของผลตอบแทนกลยุทธ์เทียบดัชนีอ้างอิง เช่น SPY หรือ Factor ทั้ง 4 ตัว (Market, Size, Value, Momentum) ค่า R-squared บอกว่ากำไรถูกอธิบายด้วยดัชนีได้กี่เปอร์เซ็นต์",
      benchmark: "Beta ~1.0 คือเกาะตลาด | Beta < 0.4 ช่วยกระจายพอร์ตได้ดี | Alpha > 0 อย่างมีนัยสำคัญ (t-stat > 2) คือของหายาก",
      example: "Omni Meta มี Beta 0.36 และ 4-Factor Alpha +1.45% ต่อปี แปลว่าไม่ได้แค่กู้มาร์จินซื้อ S&P 500 แต่สร้างผลตอบแทนเพิ่มจากการสลับสินทรัพย์และคุมความเสี่ยง",
      usedIn: ["cockpit-factor-panel", "omni-meta-panel", "view-stock"],
      keywords: "alpha beta r squared factor regression capm"
    },

    // ===================== 2. RISK (10) =====================
    {
      id: "max_dd",
      group: "risk",
      term: "Max Drawdown (MaxDD / ขาดทุนสะสมลึกที่สุด)",
      plain: "เปอร์เซ็นต์ที่พอร์ตร่วงลงหนักที่สุดจากยอดสูงสุดเดิม (Peak) ลงไปยังก้นเหว (Trough)",
      detail: "คำนวณจาก min((Equity - Peak) / Peak) ตลอดช่วงทดสอบ สำคัญมากเพราะการฟื้นตัวไม่สมมาตร: ตก -20% ต้องขึ้น +25%, ตก -50% ต้องขึ้น +100%, ตก -80% ต้องขึ้น +400% จึงกลับมาเท่าทุน",
      benchmark: "อนุรักษ์นิยม <= 10% | กลาง/สมดุล 10% ถึง 20% | หุ้น SPY ปกติ ~33% ถึง 55% | > 50% คนส่วนใหญ่มักถอดใจขายก้นเหว",
      example: "พอร์ตโตจาก 100,000 เป็น 200,000 แล้วร่วงลง 140,000 จะได้ Drawdown = (140,000 - 200,000) / 200,000 = -30% แม้ยังกำไรจากทุนตั้งต้นอยู่ก็ตาม",
      usedIn: ["view-tiers", "view-stock", "cockpit-crisis-panel", "cockpit-mt5audit-panel"],
      keywords: "max drawdown maxdd peak trough ขาดทุนสูงสุด"
    },
    {
      id: "ulcer_index",
      group: "risk",
      term: "Ulcer Index (ดัชนีความทรมานจากการติดดอย)",
      plain: "วัดทั้งความลึกและความนานของการติดอยู่ใน Drawdown ตลอดช่วงเวลาที่ถือพอร์ต",
      detail: "คำนวณจากรากที่สองของค่าเฉลี่ยกำลังสองของเปอร์เซ็นต์ Drawdown ในแต่ละวัน จึงสะท้อนความเครียดจริงได้ดีกว่า Volatility เพราะการแกว่งขึ้นไม่นับเป็นความเจ็บปวด",
      benchmark: "ยิ่งต่ำยิ่งถือสบาย | < 5% ราบรื่นมาก | 5% ถึง 12% ปานกลาง | > 18% เครียดสูงจากการติดดอยยาว",
      example: "สองพอร์ต MaxDD -20% เท่ากัน แต่พอร์ต A ฟื้นใน 1 เดือน ส่วนพอร์ต B จมอยู่ -15% นาน 2 ปี พอร์ต B จะมี Ulcer Index สูงกว่าหลายเท่า",
      usedIn: ["view-academy", "view-tiers", "strategy-blender-panel"],
      keywords: "ulcer index pain drawdown duration"
    },
    {
      id: "recovery_factor",
      group: "risk",
      term: "Recovery Factor (กำไรสุทธิเทียบ MaxDD)",
      plain: "ตลอดช่วงทดสอบ กลยุทธ์ทำกำไรสะสมได้กี่เท่าของหลุมขาดทุนที่ลึกที่สุด",
      detail: "สูตรคือ Net Profit / |Max Drawdown| ใช้ประเมินเร็วๆ ว่าระบบคุ้มค่ากับความเสี่ยงที่ต้องทนหรือไม่ โดยเฉพาะในรายงาน MT5 Strategy Tester",
      benchmark: "< 1.5 อ่อน | 2.0 ถึง 4.0 ดี | > 5.0 แข็งแรงมาก (ควรทดสอบยาวเกิน 2 ถึง 3 ปีเพื่อไม่ให้ MaxDD ต่ำหลอกตา)",
      example: "กำไรสะสมสุทธิ +4,500 USD และ MaxDD ที่ลึกที่สุดคือ -1,500 USD ได้ Recovery Factor = 3.0",
      usedIn: ["cockpit-mt5audit-panel", "mt5-bot-panel"],
      keywords: "recovery factor net profit maxdd"
    },
    {
      id: "var",
      group: "risk",
      term: "VaR (Value at Risk / ขาดทุนขั้นต่ำในวันโชคร้าย)",
      plain: "ประเมินว่าจะขาดทุนไม่เกินเท่าไหร่ใน 95% หรือ 99% ของวันเทรดปกติ",
      detail: "เช่น VaR 95% รายวัน = -2.0% แปลว่าใน 100 วัน จะมีประมาณ 95 วันที่ขาดทุนไม่เกิน -2% และอีก 5 วันที่อาจขาดทุนแรงกว่า -2% ข้อเสียคือ VaR ไม่บอกว่าระดับ 5% ที่ทะลุลงไปจะลึกแค่ไหน",
      benchmark: "ใช้ตั้งกรอบงบความเสี่ยงรายวัน/รายเดือน และควรอ่านคู่กับ CVaR (Expected Shortfall) เสมอ",
      example: "พอร์ต 10,000 USD มี VaR 95% รายวัน = -250 USD แปลว่าประมาณเดือนละ 1 วันทำการ (1 ใน 20 วัน) พอร์ตมีโอกาสยุบเกิน 250 USD",
      usedIn: ["view-academy", "cockpit-medsoopa-panel", "cockpit-mt5audit-panel"],
      keywords: "var value at risk quantile 95 99"
    },
    {
      id: "cvar_es",
      group: "risk",
      term: "CVaR / Expected Shortfall (ES / ค่าเฉลี่ยวันวิกฤต)",
      plain: "เมื่อเกิดวันที่แย่ทะลุเส้น VaR (เช่น 5% แย่ที่สุด) โดยเฉลี่ยจะขาดทุนหนักเท่าไหร่",
      detail: "แก้จุดบอดของ VaR โดยเฉลี่ยทุกเหตุการณ์ในหางซ้ายสุด (Left Tail) เป็นมาตรวัดความเสี่ยงมาตรฐานธนาคาร Basel III และใช้ใน System 13 MedSoopa Lab",
      benchmark: "ควรดูอัตราส่วน CVaR / VaR หากเกิน 1.5 เท่าแสดงว่าสินทรัพย์มีหางอ้วน (Fat Tail) ต้องลด Leverage",
      example: "VaR 95% = -2.0% แต่ CVaR 95% = -4.8% แปลว่าวันที่โชคร้ายจริงมักขาดทุนมากกว่าเส้น VaR เกินสองเท่า",
      usedIn: ["cockpit-medsoopa-panel", "view-academy", "cockpit-mt5audit-panel"],
      keywords: "cvar expected shortfall es tail loss basel"
    },
    {
      id: "tail_risk",
      group: "risk",
      term: "Tail Risk / Fat Tail / Skewness & Kurtosis (ความเสี่ยงหางอ้วน)",
      plain: "โอกาสเกิดการกระชากหรือดิ่งรุนแรงกว่าที่กราฟระฆังคว่ำ (Normal Distribution) คาดไว้หลายเท่า",
      detail: "Negative Skew แปลว่ากำไรเล็กบ่อยแต่มีโอกาสขาดทุนก้อนมหึมา ส่วน Kurtosis สูง (> 3) แปลว่าเหตุการณ์หลุดโลกอย่าง COVID 2020 หรือทองคำร่วงวันเดียว 5% เกิดบ่อยกว่าตำราปกติ",
      benchmark: "Skew เป็นบวกดีต่อผู้ถือ (Trend Following) | Skew ติดลบหนัก + Kurtosis สูงพบมากในขายออปชันเปล่าหรือ Grid",
      example: "ในตลาดปกติโอกาสตกเกิน -4 SD ตามตำราคือ 1 ใน 31,500 วัน แต่ในตลาดจริงเกิดได้ทุกไม่กี่ปีเพราะพฤติกรรมบังคับขาย (Margin Call)",
      usedIn: ["cockpit-medsoopa-panel", "cockpit-mt5audit-panel", "view-academy"],
      keywords: "tail risk fat tail skewness kurtosis black swan"
    },
    {
      id: "vol_drag",
      group: "risk",
      term: "Volatility Drag / Ito Drag (ความผันผวนกินกำไรทบต้น)",
      plain: "ยิ่งพอร์ตแกว่งแรง ผลตอบแทนทบต้นจริงยิ่งต่ำกว่าค่าเฉลี่ยเลขคณิตมากขึ้นตามกำลังสองของความผันผวน",
      detail: "ตามสมการประมาณการ g ≈ mu - 0.5 x sigma^2 (มาจาก Ito's Lemma) หากเพิ่ม Leverage มากเกินไปค่า sigma^2 จะโตเร็วกว่ากำไร จนทำลายอัตราโตทบต้นระยะยาว",
      benchmark: "Leverage สูงเกิน Optimal f* จะลด CAGR จริงแม้ Win Rate และ Edge เดิมไม่เปลี่ยน",
      example: "สินทรัพย์ A เฉลี่ย +12% ผันผวน 10% เหลือโตจริง ~11.5% | ใช้ 3x Leverage เฉลี่ย +36% ผันผวน 30% จะเสีย Vol Drag ~4.5% และเสี่ยง Margin Call มากขึ้น",
      usedIn: ["cockpit-qf-panel", "kelly-compounder-panel", "view-academy"],
      keywords: "volatility drag ito variance drag leverage"
    },
    {
      id: "sequence_risk",
      group: "risk",
      term: "Sequence-of-Returns Risk (ความเสี่ยงลำดับผลตอบแทน)",
      plain: "การขาดทุนหนักในช่วงแรกที่เริ่มถอนเงินใช้หลังเกษียณ ทำให้เงินหมดเร็วกว่าตอนขาดทุนท้ายแผนแม้เฉลี่ยเท่ากัน",
      detail: "ช่วงสะสมทุนลำดับปีบวก/ลบสลับกันไม่กระทบมูลค่าสุดท้าย แต่พอเริ่มถอนเงินรายเดือน การขายหุ้นตอนตลาดลงปีแรกๆ ทำให้เหลือหุ้นน้อยเกินจะฟื้นตัวรอบถัดไป",
      benchmark: "ทดสอบด้วยแผน FIRE โดยสุ่มลำดับปีร้ายสุด (Worst Sequence) ก่อนตั้งอัตราถอน 3.5% ถึง 4% ต่อปี",
      example: "มี 10 ล้านบาท ถอนปีละ 400,000 บาท ถ้า 3 ปีแรกตลาด -20% ติดกันพอร์ตอาจหมดในปีที่ 18 แต่ถ้า 3 ปีแรก +20% เงินอาจอยู่เกิน 40 ปี",
      usedIn: ["strategy-blender-panel", "view-tiers"],
      keywords: "sequence of returns fire retirement withdrawal เกษียณ"
    },
    {
      id: "crisis_corr",
      group: "risk",
      term: "Crisis / Tail Correlation (ความสัมพันธ์พุ่งเข้าใกล้ +1.0 ตอนวิกฤต)",
      plain: "สินทรัพย์ที่ดูเหมือนไม่เกี่ยวกันช่วงปกติ กลับดิ่งลงพร้อมกันเมื่อเกิดวิกฤตสภาพคล่องใหญ่",
      detail: "ตอนกองทุนโดน Margin Call จะถูกบังคับขายทุกอย่างที่มีสภาพคล่อง (หุ้น, ทอง, BTC, น้ำมัน) ทำให้ Correlation เฉลี่ยที่ปกติแค่ +0.1 อาจพุ่งเป็น +0.85 ในช่วง Tail 5% ลึกสุด",
      benchmark: "ให้ตรวจเมทริกซ์ช่วงปกติเทียบช่วง Drawdown ลึกสุด 5% ก่อนเชื่อว่าพอร์ตกระจายความเสี่ยงจริงแล้ว",
      example: "XAUUSD + BTC + USTEC ปกติช่วยถ่วงกันได้ แต่เดือนมีนาคม 2020 ดิ่งพร้อมกันทั้งหมด จึงควรกันเงินสด/SHY และคุม Margin รวมเสมอ",
      usedIn: ["hrp-builder-panel", "exness-nexus-panel", "cockpit-mt5audit-panel"],
      keywords: "crisis correlation tail 5% diversification contagion"
    },
    {
      id: "turbulence",
      group: "risk",
      term: "Turbulence Index (Mahalanobis / ดัชนีความปั่นป่วนตลาด)",
      plain: "จับความผิดปกติของราคาและความสัมพันธ์ข้ามสินทรัพย์พร้อมกัน เพื่อเตือนก่อนคลื่นขายตื่นตระหนก",
      detail: "วัดระยะทางทางสถิติ (Mahalanobis Distance) ว่ารูปแบบการเคลื่อนที่ของหลายสินทรัพย์วันนี้ฉีกออกจากค่าเฉลี่ยประวัติศาสตร์มากแค่ไหน แม้ดัชนีหุ้นจะยังไม่ร่วงแรงก็ตาม",
      benchmark: "ค่าพุ่งเข้าโซนเปอร์เซ็นไทล์บน (> 85% ถึง 95%) ควรลด Leverage หรือชะลอเปิดไม้ใหม่ฝั่งเสี่ยง",
      example: "วันหนึ่งที่หุ้นขึ้น +1% พร้อมกับพันธบัตรร่วงหนักและทองพุ่งแรงผิดรูปแบบปกติ Turbulence จะกระโดดเตือนความตึงเครียดเชิงโครงสร้าง",
      usedIn: ["cockpit-frontier-panel", "view-pulse"],
      keywords: "turbulence index mahalanobis regime anomaly"
    },

    // ===================== 3. VALIDATION & ANTI-OVERFIT (12) =====================
    {
      id: "look_ahead",
      group: "val",
      term: "Look-Ahead Bias (อคติแอบมองอนาคต)",
      plain: "ข้อผิดพลาดที่ระบบ Backtest เผลอใช้ข้อมูลที่ยังไม่รู้จริง ณ เวลาตัดสินใจซื้อขาย เช่น งบการเงินที่ยังไม่ประกาศ",
      detail: "ใน AlphaVault แก้ด้วยการส่งคำสั่งแบบ T+1 (เห็นสัญญาณหลังปิดแท่งวัน t ซื้อจริงที่วัน t+1) และใช้ SEC EDGAR Point-in-Time ที่ยึดวันที่ยื่นเอกสาร (filing date) จริงเท่านั้น",
      benchmark: "ถ้า Backtest ดูสวยเกินจริง (เช่น Sharpe > 3 หรือชนะทุกเดือน) ให้ตรวจ Look-Ahead เป็นอย่างแรก",
      example: "ใช้ราคาปิดวันนี้ตัดสินใจและสมมติซื้อได้ที่ราคาปิดเดียวกันเป๊ะ หรือใช้งบไตรมาส 4 วันที่ 31 ธ.ค. ทั้งที่บริษัทยื่นงบจริงวันที่ 15 ก.พ.",
      usedIn: ["view-stock", "view-lab", "quant-vi-panel"],
      keywords: "look ahead bias t+1 point in time future leak"
    },
    {
      id: "survivorship",
      group: "val",
      term: "Survivorship Bias (อคติผู้รอดชีวิต)",
      plain: "การทดสอบย้อนหลังโดยหยิบเฉพาะบริษัทที่วันนี้ยังอยู่รอดและดัง โดยลืมบริษัทที่เจ๊งหรือโดนถอดออกจากตลาดไปแล้ว",
      detail: "ทำให้ผลกำไรหุ้นรายตัวย้อนหลัง 10 ถึง 15 ปีดูสูงเกินความเป็นจริงมาก AlphaVault บรรเทาด้วยการเทียบกับ ETF ตัวแทนทั้งกลุ่ม และรวมหุ้นตกชั้น (Fallen) กับ IPO ตามวันที่เข้าตลาดจริง",
      benchmark: "กลยุทธ์หุ้นรายตัวควรเผื่อส่วนลด (Haircut) ผลตอบแทนคาดหวังลงเทียบกับการทดสอบบน ETF ที่ไม่มีอคตินี้",
      example: "ทดสอบซื้อหุ้น Top 10 ของปี 2026 ย้อนไปปี 2010 จะได้ NVDA/AAPL เต็มพอร์ต แต่ลืมว่าปี 2010 ไม่มีใครรู้ล่วงหน้าว่าใครจะรอด",
      usedIn: ["cockpit-digest-panel", "clenow-adaptive-panel", "view-research"],
      keywords: "survivorship bias delisted fallen stocks haircut"
    },
    {
      id: "is_oos",
      group: "val",
      term: "IS / OOS (In-Sample / Out-of-Sample)",
      plain: "แบ่งข้อมูลเป็น 2 ท่อน: ท่อนแรก (IS) ไว้ออกแบบ/จูนค่า ท่อนหลัง (OOS) เก็บไว้สอบจริงแบบไม่แอบแก้",
      detail: "ถ้ากลยุทธ์เก่งจริง ผลงานช่วง OOS (เช่น 2020 เป็นต้นไป) ควรใกล้เคียงกับช่วง IS หากช่วง IS กำไรสูงแต่ช่วง OOS ดิ่งฮวบ แสดงว่าสูตรจดจำอดีต (Overfitting) มากกว่าจับพฤติกรรมตลาด",
      benchmark: "OOS Sharpe ควรรักษาได้อย่างน้อย 50% ถึง 70% ของ IS Sharpe และยังเป็นบวกชัดเจน",
      example: "IS (2012-2019) Sharpe 1.20 และ OOS (2020-2026) Sharpe 0.85 (รักษาได้ 71%) ถือว่าแข็งแรงกว่าตัวที่ IS 2.10 แต่ OOS 0.20",
      usedIn: ["view-lab", "view-stock", "cockpit-mt5audit-panel"],
      keywords: "is oos in sample out of sample train test split"
    },
    {
      id: "wfa_wfe",
      group: "val",
      term: "Walk-Forward Analysis & WFE (การเลื่อนหน้าต่างสอบ & ประสิทธิภาพ)",
      plain: "แทนที่จะแบ่ง IS/OOS รอบเดียว ให้เลื่อนหน้าต่างเทรนและสอบต่อเนื่องหลายรอบข้ามทุกสภาวะตลาด",
      detail: "WFE (Walk-Forward Efficiency) = ผลตอบแทนต่อปีช่วงสอบ OOS หารด้วยผลตอบแทนช่วงเทรน IS เพื่อวัดว่าความเก่งถ่ายทอดไปยังอนาคตจริงได้ดีแค่ไหน",
      benchmark: "WFE < 40% น่าห่วงว่า Overfit | 45% ถึง 75% แข็งแรงใช้งานได้จริง | > 120% มักเกิดจากช่วงสอบโชคดีมีกระทิงใหญ่",
      example: "เทรน 2 ปี แล้วล็อกพารามิเตอร์ไปสอบ 6 เดือน เลื่อนไปเรื่อยๆ 10 รอบ หากชนะ 7 ใน 10 รอบและ WFE 65% น่าเชื่อถือกว่าสอบครั้งเดียว",
      usedIn: ["view-lab", "alpha-regen-panel", "cockpit-mt5audit-panel"],
      keywords: "walk forward wfa wfe rolling efficiency"
    },
    {
      id: "wf_cadence",
      group: "val",
      term: "WF Cadence (ความถี่ในการปรับค่าพารามิเตอร์: 1M / 3M / 6M / 1Y / 3Y / 5Y)",
      plain: "ทดสอบว่าควรปล่อยค่าเดิมไว้ (Static) หรือควรเปลี่ยนค่า/คัดกลยุทธ์ใหม่ทุกเดือน ไตรมาส หรือปีจึงจะดีที่สุด",
      detail: "ยิ่งปรับค่าบ่อย (เช่น ทุก 1 เดือน) ยิ่งเสี่ยงไล่จูนตาม Noise และเสียต้นทุนสลับเปลี่ยน (Switch Cost) แต่ถ้าตลาดเปลี่ยนโครงสร้างจริงรอบที่เหมาะสมอาจช่วยตัดตัวเสื่อมออกได้ทัน",
      benchmark: "เลือกรอบที่ชนะ Static หลังหักต้นทุนสลับ 2x และผ่านเกณฑ์ PBO + Bootstrap ไม่ใช่เลือกรอบที่กำไร IS สูงสุด",
      example: "ใน MT5 Tab 7 ระบบมักพบว่า 1M จูนถี่ได้คะแนนต่ำกว่า Static (KEEP_STATIC) เพราะผลเดือนก่อนทำนายเดือนหน้าไม่แม่นพอ",
      usedIn: ["alpha-regen-panel", "cockpit-mt5audit-panel"],
      keywords: "wf cadence static 1m 3m 6m 1y 3y 5y reopt"
    },
    {
      id: "dsr_psr",
      group: "val",
      term: "PSR & DSR (Probabilistic & Deflated Sharpe Ratio)",
      plain: "PSR วัดความมั่นใจว่า Sharpe > 0 จริง ส่วน DSR ลดทอนค่า Sharpe ตามจำนวนสูตรที่เราลองสุ่มทั้งหมด",
      detail: "เป็นทฤษฎีของ Bailey & Lopez de Prado เพื่อแก้ปัญหา Multiple-Testing Bias (ยิ่งรัน Backtest 100 แบบ ยิ่งมีโอกาสเจอตัวที่บังเอิญสวยแม้จะไม่มีฝีมือเลย) โดยนำ Skewness, Kurtosis และจำนวนครั้งที่ลอง N_trials มาคิดลดทอน",
      benchmark: "PSR >= 95% (มั่นใจว่าเก่งกว่า 0) | DSR >= 50% (รอดเกณฑ์ Data Mining)",
      example: "ลองสร้างบอท 500 แบบแล้วหยิบตัวที่ดีสุด Sharpe 1.60 มาดูอาจได้ DSR แค่ 18% (มีโอกาสสูงว่าดวงดี) แต่ถ้ารัน 10 แบบตามทฤษฎีแล้วได้ 1.60 อาจได้ DSR 98%",
      usedIn: ["view-lab", "cockpit-mt5audit-panel", "view-academy"],
      keywords: "dsr psr deflated probabilistic sharpe multiple testing data mining"
    },
    {
      id: "pbo_cscv",
      group: "val",
      term: "PBO & CSCV (Probability of Backtest Overfitting)",
      plain: "โอกาสกี่เปอร์เซ็นต์ที่ตัวที่ชนะอันดับ 1 ในอดีต (IS) จะกลับไปแพ้ค่ากลางในอนาคต (OOS)",
      detail: "CSCV (Combinatorially Symmetric Cross-Validation) แบ่งข้อมูลเป็น S ก้อนแล้วจับสลับครึ่งเทรน/ครึ่งสอบทุกแบบที่เป็นไปได้ C(S, S/2) เช่น 70 แบบ เพื่อวัดความน่าจะเป็นที่การเลือกตัวท็อปจะกลายเป็น Overfit",
      benchmark: "PBO <= 25% ดีมาก | 25% ถึง 45% พอรับได้ | > 50% แปลว่าการเลือกตัวชนะ IS แทบเหมือนโยนเหรียญหรือแย่กว่าสุ่ม",
      example: "ใน MT5 Tab 7 ถ้า CSCV PBO = 78.6% ระบบจะเตือนให้ KEEP_STATIC แทนที่จะกระโดดสลับ Overlay ตามผลย้อนหลัง",
      usedIn: ["cockpit-mt5audit-panel", "cockpit-quantleak-panel", "view-lab"],
      keywords: "pbo cscv overfitting probability bailey lopez de prado"
    },
    {
      id: "monte_carlo",
      group: "val",
      term: "Monte Carlo & Block Bootstrap (จำลองเส้นทางนับพันรอบ)",
      plain: "สลับลำดับไม้เทรดหรือสุ่มช่วงวันเป็นพันรอบ เพื่อดูช่วงผลลัพธ์ที่เป็นไปได้จริงตั้งแต่ดวงดีสุด (P95) ถึงดวงซวยสุด (P5)",
      detail: "Paired Block Bootstrap เก็บกลุ่มวันที่ติดกันไว้เพื่อรักษาโครงสร้าง Volatility Clustering สำหรับพอร์ตทบต้นใน MT5 Analyzer จะคูณเป็นผลตอบแทน % (COMPOUND_PCT_RETURN) พร้อม Stop-Out จึงไม่เกิด MaxDD เกิน 100%",
      benchmark: "เช็ก MC P95 MaxDD (ต้องรับไหว) และ P(Ruin / Stop-Out) ควรใกล้ 0% | Paired Boot P ที่ชนะ Static ควร >= 55%",
      example: "ผล Backtest จริง MaxDD -18% แต่พอสุ่มสลับลำดับ 2,000 รอบพบ P95 MaxDD = -31% แปลว่าถ้าโชคร้ายแพ้ติดกันตั้งแต่ต้นต้องลดขนาด Lot ลง",
      usedIn: ["cockpit-mt5audit-panel", "view-lab", "view-academy"],
      keywords: "monte carlo bootstrap p50 p95 p99 ruin compound"
    },
    {
      id: "e_values",
      group: "val",
      term: "Anytime-Valid E-Values (Safe t-Test & ONS)",
      plain: "ตัวชี้วัดความแข็งแรงของหลักฐานกำไรที่สามารถเปิดดูซ้ำได้ทุกวันโดยไม่ทำให้ค่า p-value พัง",
      detail: "ต่างจาก p-value ดั้งเดิมที่ห้ามแอบเปิดดูผลกลางทาง (p-hacking) E-Value คูณสะสมไปเรื่อยๆ เมื่อข้อมูลใหม่เข้ามา ภายใต้สมมติฐานว่าไม่มี Edge ค่าคาดหวังจะไม่เกิน 1 ใช้ใน System 19 และ MT5 Tab 7",
      benchmark: "E >= 20 เทียบเท่าหลักฐานระดับ p <= 0.05 (EDGE_CONFIRMED) | E >= 100 แข็งแรงมาก | E < 1 ยังไม่พบ Edge",
      example: "กราฟ E-Value ของบอทหนึ่งทะลุเส้น E=20 ขึ้นไป 57.1 (p=0.018) แปลว่าต่อให้เปิดดูผลทุกเดือนก็ยังมีหลักฐานมั่นคงว่าไม่ได้ฟลุ๊ก",
      usedIn: ["cockpit-sys19-panel", "cockpit-mt5audit-panel"],
      keywords: "e-value evalue anytime valid safe t-test ons growth"
    },
    {
      id: "bocpd",
      group: "val",
      term: "BOCPD (Bayesian Online Changepoint Detection)",
      plain: "ระบบตรวจจับจุดเปลี่ยนโครงสร้างตลาดแบบสดๆ ว่าพฤติกรรมเดิมเพิ่งจบลงและเริ่มยุคใหม่แล้วหรือยัง",
      detail: "รุ่นใน AlphaVault เป็น Outlier-Robust Log-Space พร้อม IMQ Damping จึงไม่ตื่นตกใจกับแท่งราคาผิดปกติแท่งเดียว และยืนยัน 2 จังหวะก่อนประกาศ Structural Break",
      benchmark: "0 shifts แปลว่าความสัมพันธ์/Edge ยังนิ่ง | พบ Break ซ้ำๆ แสดงว่าสภาวะตลาดเปลี่ยน ต้องตรวจ Decay หรือลดขนาดไม้",
      example: "ค่าความคาดหวังอายุยุคเดิม E[r_t] อยู่ระดับ 116 วันและ P(r<=5) = 0.02 แปลว่ายังไม่พบจุดเปลี่ยนโครงสร้างใหม่",
      usedIn: ["cockpit-sys19-panel", "cockpit-mt5audit-panel"],
      keywords: "bocpd bayesian changepoint structural break imq"
    },
    {
      id: "cusum_decay",
      group: "val",
      term: "CUSUM & Alpha Decay (สัญญาณเตือนกลยุทธ์เริ่มเสื่อม)",
      plain: "จับการค่อยๆ ลดลงของกำไรสะสมแบบทีละน้อยก่อนที่พอร์ตจะเสียหายหนักจนเห็นได้ด้วยตาเปล่า",
      detail: "One-Sided Negative CUSUM สะสมเฉพาะช่วงที่ผลตอบแทนต่ำกว่าค่าคาดหวังในอดีต ช่วยแยกความต่างระหว่างแกว่งขาดทุนปกติชั่วคราวกับ Alpha เสื่อมถาวร ออกเป็นสถานะ GREEN / YELLOW / RED",
      benchmark: "GREEN ถือปกติ | YELLOW เฝ้าระวังหรือทบทวน Overlay | RED พิจารณาลดขนาดหรือเข้าศูนย์กู้คืน Alpha",
      example: "กลยุทธ์เคยเฉลี่ย Sharpe 2.0 แต่ 6 เดือนล่าสุดแพ้บ่อยขึ้นเล็กน้อยจนเส้น CUSUM หลุดเกณฑ์เตือน RED ระบบจะเรียก Root-Cause Forensics มาชี้จุดอ่อน",
      usedIn: ["alpha-regen-panel", "cockpit-mt5audit-panel", "rebalance-tracker-panel"],
      keywords: "cusum alpha decay green yellow red forensics"
    },
    {
      id: "stat_tests",
      group: "val",
      term: "Spearman Rank, Runs Test & t-stat / Bayes Factor",
      plain: "ชุดทดสอบสถิติเสริมเพื่อเช็กว่าผลดีเกิดต่อเนื่องเป็นระบบ ไม่ใช่โชคช่วยหรือกระจุกตัวผิดปกติ",
      detail: "Spearman ตรวจว่าอันดับตัวชนะช่วง IS ยังเป็นตัวชนะช่วง OOS หรือไม่ (-1 ถึง +1) | Runs Test เช็กว่าไม้แพ้/ชนะกระจุกตัวเป็นรอบยาวกว่าสุ่มไหม | t-stat (> 2.0) และ Bayes Factor ชั่งน้ำหนักหลักฐานว่า Edge > 0 จริง",
      benchmark: "Spearman > +0.25 ดี | Runs Test z < -1.96 ระวังแพ้ติดกันเป็นชุดยาว (ควรมี Streak Brake) | t-stat >= 2.0 แน่น",
      example: "หาก Runs Test พบการแพ้ติดกันสูงสุด 12 ไม้ (Loss-Streak Clustering) ให้ใส่กติกาลด Lot ครึ่งหนึ่งเมื่อแพ้ติด 3 ถึง 4 ไม้",
      usedIn: ["cockpit-mt5audit-panel", "cockpit-medsoopa-panel", "view-lab"],
      keywords: "spearman runs test t-stat p-value bayes factor clustering"
    },

    // ===================== 4. PORTFOLIO & SIZING (10) =====================
    {
      id: "kelly",
      group: "port",
      term: "Kelly Criterion (สูตรคำนวณขนาดเดิมพันโตสูงสุด)",
      plain: "สูตรคณิตศาสตร์หาว่าควรวางเงินกี่เปอร์เซ็นต์ต่อไม้หรือต่อพอร์ต เพื่อให้เติบโตทบต้นสูงสุดระยะยาว",
      detail: "Full Kelly = WinRate - (1 - WinRate) / PayoffRatio แม้ให้ค่าโตทบต้นทฤษฎีสูงสุดแต่ Drawdown ลึกมากและพังเร็วถ้าประมาณ Edge สูงเกินจริง นักลงทุนสถาบันจึงใช้ Fractional Kelly (1/4 ถึง 1/2 Kelly) เสมอ",
      benchmark: "Full Kelly <= 0 แปลว่าไม่มี Edge ห้ามเทรด | ใช้งานจริงแนะนำไม่เกิน 0.25x ถึง 0.50x ของ Full Kelly",
      example: "Win Rate 50% Payoff 2.0 ได้ Full Kelly = 0.5 - 0.5/2 = 25% แต่เพื่อกันความคลาดเคลื่อนจริงให้ใช้ Quarter Kelly (~6%) ถึง Half Kelly (~12%)",
      usedIn: ["kelly-compounder-panel", "cockpit-mt5audit-panel", "view-academy"],
      keywords: "kelly criterion full half quarter fractional sizing"
    },
    {
      id: "hrp",
      group: "port",
      term: "HRP (Hierarchical Risk Parity)",
      plain: "วิธีจัดน้ำหนักพอร์ตสมัยใหม่ที่จัดกลุ่มสินทรัพย์คล้ายกันเป็นต้นไม้ แล้วกระจายความเสี่ยงอย่างเท่าเทียม",
      detail: "พัฒนาโดย Marcos Lopez de Prado เพื่อแก้ปัญหา Markowitz Mean-Variance ที่ชอบเทน้ำหนักไปตัวเดียวจนพัง Out-of-Sample โดย HRP ใช้ Correlation Distance จัด Cluster ก่อนแบ่งความเสี่ยงแบบ Recursive Bisection",
      benchmark: "เหมาะกับพอร์ต 4 ถึง 20 กลยุทธ์/สินทรัพย์ที่มีความสัมพันธ์ซับซ้อน เช่น หุ้น + ทอง + บอนด์ + BTC",
      example: "หากใส่ SPY, QQQ, VOO (คล้ายกันมาก) และ GLD (ต่างออกไป) HRP จะรวมกลุ่มหุ้นสหรัฐไว้ด้วยกันแล้วแบ่งน้ำหนักให้สมดุลกับทอง ไม่เท 75% ใส่หุ้นสหรัฐ",
      usedIn: ["hrp-builder-panel", "omni-meta-panel", "view-factory"],
      keywords: "hrp hierarchical risk parity clustering lopez de prado"
    },
    {
      id: "erc_rp",
      group: "port",
      term: "ERC / Risk Parity (สมดุลสัดส่วนความเสี่ยงเท่ากัน)",
      plain: "แบ่งน้ำหนักให้ทุกสินทรัพย์หรือบอทสร้างความเสี่ยงต่อพอร์ตเท่าๆ กัน ไม่ใช่แบ่งเป็นเงินดอลลาร์เท่ากัน",
      detail: "Equal Risk Contribution (ERC) คำนึงทั้งความผันผวนและความสัมพันธ์ระหว่างกัน ต่างจากพอร์ต 60/40 ที่ดูเหมือนสมดุลเงินแต่จริงๆ ความเสี่ยงกว่า 90% มาจากฝั่งหุ้น",
      benchmark: "ตรวจค่า Risk Contribution ของแต่ละตัว หากมีตัวใดเกิน 50% ของความเสี่ยงรวมแสดงว่าพอร์ตเอียงเกินไป",
      example: "ถือหุ้น (Vol 16%) กับพันธบัตร (Vol 5%) แบบ Risk Parity จะลงเงินในพันธบัตรมากกว่าหุ้นเพื่อให้วันเหวี่ยงแรงทั้งคู่ส่งผลต่อพอร์ตพอๆ กัน",
      usedIn: ["all-weather-panel", "cockpit-mt5audit-panel", "view-academy"],
      keywords: "erc equal risk contribution risk parity all weather"
    },
    {
      id: "inv_vol",
      group: "port",
      term: "Inverse-Volatility Weighting (น้ำหนักผกผันความผันผวน)",
      plain: "สูตรกระจายน้ำหนักง่ายๆ ที่ให้เงินตัวแกว่งน้อยเยอะหน่อย และให้เงินตัวแกว่งแรงน้อยลง",
      detail: "น้ำหนัก w_i แปรผันตาม 1 / sigma_i เป็นวิธีที่เสถียรมากเพราะไม่ต้องประมาณค่า Correlation (ลด Error จากการประมาณค่า) ใช้เป็น Baseline ใน MT5 Tab 6 และ Clenow",
      benchmark: "มักชนะ Equal-Weight ในด้าน Sharpe และ MaxDD เมื่อผสมสินทรัพย์ที่ความผันผวนต่างกันมาก เช่น ทอง + BTC + หุ้น",
      example: "บอททอง Vol 10% และบอท BTC Vol 30% จะได้น้ำหนักประมาณ 75% ทอง และ 25% BTC",
      usedIn: ["clenow-adaptive-panel", "cockpit-mt5audit-panel"],
      keywords: "inverse volatility inv vol weighting sizing"
    },
    {
      id: "div_ratio_loo",
      group: "port",
      term: "Diversification Ratio & LOO Sharpe (อัตราการกระจายความเสี่ยง)",
      plain: "DR บอกว่าการผสมหลายสินทรัพย์ช่วยลดความผันผวนลงได้กี่เท่า ส่วน LOO วัดว่าถ้าตัดบอทตัวนี้ออกพอร์ตดีขึ้นหรือแย่ลง",
      detail: "DR = (น้ำหนักเฉลี่ยถ่วงความผันผวนรายตัว) / (ความผันผวนรวมของพอร์ต) ยิ่งสูงยิ่งกระจายได้ดี | Leave-One-Out (LOO) Sharpe ช่วยคัดบอทตัวถ่วงพอร์ตออกได้ตรงจุด",
      benchmark: "DR = 1.0 แปลว่าไม่ช่วยกระจายเลย | DR >= 1.3 ดี | >= 1.6 แข็งแรงมาก",
      example: "พอร์ต 3 บอทได้ Sharpe 1.60 พอคำนวณ LOO ตัดบอท C ออก Sharpe พุ่งเป็น 1.85 แสดงว่าบอท C อาจเป็นตัวถ่วงที่ควรปรับปรุงหรือลดน้ำหนัก",
      usedIn: ["cockpit-mt5audit-panel", "hrp-builder-panel"],
      keywords: "diversification ratio dr loo leave one out sharpe"
    },
    {
      id: "rebal_netting",
      group: "port",
      term: "Rebalance Turnover & Trade Netting (หักกลบคำสั่งก่อนซื้อขาย)",
      plain: "ก่อนส่งคำสั่งปรับพอร์ต ระบบนำฝั่งซื้อและขายของสินทรัพย์เดียวกันจากทุกเครื่องยนต์มาหักลบกันก่อน",
      detail: "ช่วยประหยัดค่าคอมมิชชัน ค่า Spread และภาษีได้มาก โดยเฉพาะใน Omni Meta ที่รวม 5 กลยุทธ์ย่อยไว้ด้วยกัน",
      benchmark: "ยิ่ง Netting ลด Turnover ได้ 10% ถึง 30% ยิ่งเพิ่มผลตอบแทนสุทธิจริงแบบไร้ความเสี่ยงเพิ่ม",
      example: "เครื่องยนต์ A สั่งซื้อ GLD +10% แต่เครื่องยนต์ B สั่งขาย GLD -6% ระบบจึงส่งคำสั่งจริงแค่ซื้อ GLD สุทธิ +4%",
      usedIn: ["omni-meta-panel", "rebalance-tracker-panel", "cockpit-trade-panel"],
      keywords: "rebalance turnover trade netting ค่าธรรมเนียม"
    },
    {
      id: "ec_breaker",
      group: "port",
      term: "Equity-Curve Circuit Breaker (ตัวเบรกเมื่อกราฟพอร์ตหลุดเส้นเฉลี่ย)",
      plain: "กฎลดขนาดไม้ลงครึ่งหนึ่งหรือหยุดพักชั่วคราว เมื่อเส้นเงินทุนพอร์ตตกต่ำกว่าค่าเฉลี่ยเคลื่อนที่ของตัวเอง",
      detail: "ช่วยป้องกันไม่ให้บอทสายเทรนด์หรือทบต้นขาดทุนลุกลามในช่วงตลาดไซด์เวย์ยาวที่ไม่เข้าทางระบบ (ใน MT5 Tab 7 คือ ec_ma_half / ec_pause)",
      benchmark: "ช่วยกด MaxDD ลงได้มากในช่วงตลาดเปลี่ยนทิศ แต่ต้องทดสอบ WFA เพื่อไม่ให้เข้า-ออกบ่อยเกินไป (whipsaw)",
      example: "ตั้งกฎถ้า Equity < SMA(25 ไม้) ให้ลด Lot เหลือ 0.5x พอ Equity กลับขึ้นยืนเหนือ SMA(25) จึงคืนกลับ 1.0x",
      usedIn: ["rebalance-tracker-panel", "cockpit-mt5audit-panel"],
      keywords: "equity curve circuit breaker de-risking ec_ma_half sma"
    },
    {
      id: "profit_skim",
      group: "port",
      term: "Profit-Skimming / High-Water Mark Sweep (รินกำไรออกพักสินทรัพย์ปลอดภัย)",
      plain: "ทุกครั้งที่พอร์ตทำจุดสูงสุดใหม่ครบตามเป้า ให้ดึงกำไรบางส่วนแยกไปเก็บในสินทรัพย์เสี่ยงต่ำ เช่น พันธบัตรสั้น SHY",
      detail: "แก้จุดตายของบอททบต้นที่มักเพิ่มขนาด Lot จนชนเพดาน Margin แล้วโดน Drawdown ครั้งเดียวกินกำไรที่สะสมมาทั้งปี",
      benchmark: "นิยมตั้งริน 20% ถึง 35% ของกำไรส่วนเกินทุกครั้งที่ทำ New High +10% ถึง +25%",
      example: "เริ่ม 1,000 USD โตถึง 1,200 USD (+20%) รินกำไร 50 USD ไปเก็บพักในกระเป๋าปลอดภัย แล้วใช้ 1,150 USD รันต่อ",
      usedIn: ["rebalance-tracker-panel", "cockpit-mt5audit-panel"],
      keywords: "profit skimming sweep high water mark hwm shy"
    },
    {
      id: "cppi",
      group: "port",
      term: "CPPI Cushion (Constant Proportion Portfolio Insurance)",
      plain: "กลไกจัดพอร์ตแบบการันตีพื้นเงินต้น โดยลงสินทรัพย์เสี่ยงเท่ากับทวีคูณของส่วนเกินเหนือพื้น (Cushion)",
      detail: "Cushion = Equity - Floor หากตลาดร่วงเข้าใกล้พื้น เงินจะถูกย้ายเข้าสินทรัพย์ปลอดภัยอัตโนมัติจนเหลือความเสี่ยงเกือบศูนย์เพื่อไม่ให้หลุดพื้น",
      benchmark: "ตั้งพื้นเช่น 85% ถึง 90% ของยอดสูงสุดเดิม และ Multiplier 3x ถึง 5x ตามความผันผวนของสินทรัพย์เสี่ยง",
      example: "ทุน 100,000 ตั้งพื้น 85,000 Cushion = 15,000 ใช้ Multiplier 4x จะลงสินทรัพย์เสี่ยง 60,000 และกัน 40,000 ในพันธบัตรระยะสั้น",
      usedIn: ["cockpit-tb-panel", "view-tiers"],
      keywords: "cppi cushion floor portfolio insurance"
    },
    {
      id: "dca_fire",
      group: "port",
      term: "DCA vs Lump Sum & FIRE (ทยอยลงทุน vs ลงก้อนเดียว & แผนเกษียณ)",
      plain: "Lump Sum ลงเงินก้อนทันทีมักชนะเฉลี่ยในระยะยาว แต่ DCA ช่วยลดความเสี่ยงติดดอยและเหมาะกับรายได้รายเดือน",
      detail: "FIRE (Financial Independence, Retire Early) คำนวณเงินก้อนเป้าหมายจากค่าใช้จ่ายต่อปีหารอัตราถอนปลอดภัย (เช่น กฎ 4% หรือ 25 เท่าของรายจ่ายต่อปี) แล้วทดสอบกับ Sequence-of-Returns",
      benchmark: "อัตราถอนยั่งยืนปลอดภัย 3.25% ถึง 4.0% ต่อปี (ปรับลดลงหากตลาดแพงหรือคาดหวังผลตอบแทนต่ำ)",
      example: "ต้องการใช้เดือนละ 30,000 บาท (ปีละ 360,000 บาท) เป้าหมาย FIRE แบบ 4% คือประมาณ 9,000,000 บาท",
      usedIn: ["view-academy", "broker-planner-panel", "strategy-blender-panel"],
      keywords: "dca lump sum fire 4% rule เกษียณ"
    },

    // ===================== 5. MODELS & REGIME (10) =====================
    {
      id: "regime",
      group: "math",
      term: "Market Regime (4 สภาวะตลาดหลัก)",
      plain: "แบ่งสภาพแวดล้อมตลาดออกเป็นกลุ่ม เช่น กระทิงนิ่ง, กระทิงผันผวน, ไซด์เวย์ (Chop) และวิกฤตหมี/เงินเฟ้อพุ่ง",
      detail: "กลยุทธ์แต่ละประเภทเก่งคนละยุค เช่น Trend Following เก่งยุคมีเทรนด์ชัด, Mean Reversion เก่งยุค Chop ส่วน Inflation Canary ช่วยหลบยุคดอกเบี้ยพุ่งปี 2022",
      benchmark: "ใช้ปรับน้ำหนักอย่างนุ่มนวลตามความน่าจะเป็น ไม่ใช่สวิตช์ล้างพอร์ตเข้าออกทุกวัน",
      example: "หากเข้าสู่ Inflation & Rate Shock (ยีลด์ 10Y พุ่งแรง) ระบบจะลดบอนด์ยาวแล้วเพิ่ม GLD, DBC และเงินสดระยะสั้น",
      usedIn: ["view-pulse", "omni-meta-panel", "cockpit-sys19-panel"],
      keywords: "market regime low vol bull high vol chop bear inflation"
    },
    {
      id: "hmm_markov",
      group: "math",
      term: "HMM & Markov Transition Matrix (โมเดลซ่อนสถานะ & ความน่าจะเปลี่ยนยุค)",
      plain: "คาดการณ์โอกาสที่ตลาดจะอยู่ในสภาวะเดิมต่อ หรือกำลังจะพลิกข้ามไปอีกสภาวะหนึ่งในรอบถัดไป",
      detail: "Hidden Markov Model (HMM) อนุมานสถานะตลาดจากผลตอบแทนและความผันผวนที่สังเกตได้ ส่วน Markov Matrix สรุปเปอร์เซ็นต์เปลี่ยนสถานะจากอดีตจริง",
      benchmark: "ดูความคงทนในแนวทแยง (Diagonal Probability) หากสูง 80%+ แปลว่าสภาวะตลาดมักลากต่อเนื่อง",
      example: "ถ้าวันนี้ตลาดอยู่ High-Vol Bear และตาราง Markov บอกว่ามีโอกาส 75% ที่เดือนหน้าจะยังอยู่โหมดเดิม ไม่ควรรีบอัด Leverage ช้อน",
      usedIn: ["view-academy", "omni-meta-panel", "view-pulse"],
      keywords: "hmm hidden markov transition matrix state switching"
    },
    {
      id: "garch_rough",
      group: "math",
      term: "GARCH & Rough Volatility (โมเดลคาดการณ์ความผันผวน)",
      plain: "จับธรรมชาติที่ว่าช่วงตลาดผันผวนสูงมักกระจุกตัวต่อกันเป็นคลื่น (Volatility Clustering)",
      detail: "GARCH(1,1) พยากรณ์ความผันผวนพรุ่งนี้จากแรงเหวี่ยงวันนี้บวกกับความผันผวนเมื่อวาน ส่วน Rough Volatility ใช้ Hurst Exponent (H < 0.5) เพื่ออธิบายความขรุขระของ IV ระยะสั้นในตลาดออปชัน",
      benchmark: "alpha + beta ใกล้ 1 แปลว่าแรงกระแทกความผันผวนจะค้างอยู่นานหลายสัปดาห์",
      example: "หลังวันที่ตลาดตกแรง -4% GARCH จะพยากรณ์ Vol วันพรุ่งนี้สูงขึ้นทันที ทำให้ระบบลดขนาดไม้ก่อนเกิดคลื่นซ้ำ",
      usedIn: ["view-academy", "cockpit-quantleak-panel"],
      keywords: "garch rough volatility hurst clustering"
    },
    {
      id: "mr_tsmom",
      group: "math",
      term: "TSMOM vs Mean Reversion (ตามเทรนด์ vs สวนกรอบ)",
      plain: "TSMOM ซื้อของที่กำลังขึ้นต่อเนื่องและตัดลงเมื่อพลิกกลับ ส่วน Mean Reversion ซื้อตอนร่วงเกินพอดีแล้วรอดีดกลับค่ากลาง",
      detail: "สองแนวคิดนี้สร้าง Correlation กันเองต่ำหรือติดลบ จึงเหมาะนำมาผสมในพอร์ตเดียว (เช่น Trend ยาว + RSI-2 / Bollinger Reversion สั้น)",
      benchmark: "Trend มัก Win Rate ต่ำ Payoff สูง | Reversion มัก Win Rate สูงแต่ต้องมี SL ป้องกันวันตลาดทะลุกรอบ",
      example: "เวลาหุ้น S&P 500 ย่อติดกัน 3 วันจน RSI-2 ต่ำกว่า 10 แต่ยังเหนือ SMA200 กลยุทธ์ Mean Reversion จะเข้าซื้อรอกลับตัวสั้นๆ",
      usedIn: ["view-stock", "omni-meta-panel", "cockpit-dsl-panel"],
      keywords: "tsmom time series momentum mean reversion rsi2 bollinger trend"
    },
    {
      id: "residual_mom",
      group: "math",
      term: "Residual Momentum & Clenow Score (โมเมนตัมบริสุทธิ์)",
      plain: "วัดแรงขึ้นของหุ้นหลังหักแรงหนุนตลาดรวมออกแล้ว หรือวัดความชันกราฟคูณความเรียบสวย (R-squared)",
      detail: "Residual Momentum ช่วยไม่ให้เผลอซื้อหุ้นที่พุ่งเพราะแค่ Beta สูงตามตลาด ส่วน Clenow Score = Annualized Slope x R^2 ให้คะแนนหุ้นที่ไต่ขึ้นอย่างสม่ำเสมอ",
      benchmark: "Clenow R^2 ควรสูงเพื่อหลบหุ้นกระโดดจากข่าวครั้งเดียว",
      example: "หุ้น A ขึ้น +30% แบบเรียบสวย (R^2 = 0.90) ชนะหุ้น B ที่ขึ้น +32% แต่เหวี่ยงแรงลงครึ่งทางแล้วดีดกลับ (R^2 = 0.35)",
      usedIn: ["clenow-adaptive-panel", "cockpit-tb-panel", "velocity-surge-panel"],
      keywords: "residual momentum clenow slope regression r2"
    },
    {
      id: "kalman_pairs",
      group: "math",
      term: "Kalman Filter & Pairs Trading (เทรดส่วนต่างแบบปรับตัวสด)",
      plain: "จับคู่สินทรัพย์พี่น้องที่มักเดินคู่กัน (เช่น KO กับ PEP) แล้วเทรดเมื่อราคาฉีกห่างกันชั่วคราว",
      detail: "Kalman Filter อัปเดตสัดส่วน Hedge Ratio ใหม่ทุกวันอัตโนมัติแทนค่าคงที่ จึงทนต่อการเปลี่ยนโครงสร้างได้ดีกว่า Pairs แบบดั้งเดิม และใน AlphaVault เพิ่ม NIS Guard ตัดขาดทุนถ้าคู่เริ่มแยกทางถาวร",
      benchmark: "เหมาะเป็นตัวถ่วงพอร์ตความเสี่ยงต่ำ (MaxDD เดี่ยวในคลัง ~-5.9%)",
      example: "เมื่อ KO พุ่งแรงผิดปกติแต่ PEP นิ่งจนส่วนต่าง Z-Score เกิน +2.0 ระบบจะ Short KO และ Long PEP รอส่วนต่างหดกลับ",
      usedIn: ["view-stock", "omni-meta-panel", "strategy-blender-panel"],
      keywords: "kalman filter pairs trading nis guard z-score ko pep"
    },
    {
      id: "pca",
      group: "math",
      term: "PCA (Principal Component Analysis / จับเดิมพันแฝง)",
      plain: "เปิดเผยว่าในพอร์ตที่ถืออยู่ 10 ตัว จริงๆ แล้วกำลังเดิมพันกับปัจจัยหลักแค่กี่ตัว",
      detail: "แยกเมทริกซ์ความสัมพันธ์ออกเป็นแกนอิสระ (Principal Components) ถ้าแกนแรก (PC1) อธิบายความแปรปรวนเกิน 70% แปลว่าแม้จะถือหลายชื่อแต่ทั้งหมดวิ่งขึ้นลงตามข่าวเดียวกันหมด",
      benchmark: "Effective Bets สูงและ PC1 ไม่สูงเกิน 50% แปลว่ากระจายความเสี่ยงจริง",
      example: "ถือ AAPL, MSFT, NVDA, QQQ, XLK ครบ 5 ตัว แต่ PCA ฟ้องว่า PC1 กินความเสี่ยง 89% แปลว่าแทบไม่ต่างจากถือเดิมพันเดียว",
      usedIn: ["view-academy", "cockpit-tb-panel"],
      keywords: "pca principal component hidden bets eigenvalue"
    },
    {
      id: "rmt_rie",
      group: "math",
      term: "RMT & Optimal RIE (Marchenko-Pastur กรองสัญญาณรบกวน)",
      plain: "แยกค่าความสัมพันธ์ที่มีความหมายจริงออกจากสัญญาณรบกวนสุ่ม (Noise) ในเมทริกซ์ขนาดใหญ่",
      detail: "ตามทฤษฎี Marchenko-Pastur (RMT) ค่า Eigenvalue ที่ตกอยู่ใต้ขอบบน MP+ มักเป็นแค่ความบังเอิญทางสถิติ ระบบใน Textbook Lab และ System 19 จึงใช้ Optimal RIE ปรับลด Noise ก่อนนำไปคำนวณน้ำหนักพอร์ต",
      benchmark: "Effective Rank ที่เพิ่มหลัง Denoising บอกถึงมิติการกระจายความเสี่ยงจริงของสินทรัพย์",
      example: "พอร์ต 10 สินทรัพย์ใน System 19 วัด Effective Rank ได้ ~5.21 ก่อนปรับและ ~5.28 หลังทำ BBP Optimal RIE",
      usedIn: ["cockpit-tb-panel", "cockpit-sys19-panel"],
      keywords: "rmt marchenko pastur optimal rie bbp effective rank"
    },
    {
      id: "spillover_tci",
      group: "math",
      term: "Diebold-Yilmaz GFEVD Spillover & TCI (ดัชนีส่งผ่านความเสี่ยงข้ามตลาด)",
      plain: "วัดว่าแรงกระแทกของสินทรัพย์หนึ่ง (เช่น บอนด์หรือดอลลาร์) ลุกลามไปกระทบสินทรัพย์อื่นทั่วโลกมากแค่ไหน",
      detail: "Total Connectedness Index (TCI) สรุปเปอร์เซ็นต์ของความแปรปรวนรวมทั้งหมดที่เกิดจากแรงส่งต่อข้ามตลาด (ไม่ใช่เกิดจากตัวเอง) ยิ่ง TCI สูงตลาดยิ่งผูกติดกันแน่น",
      benchmark: "TCI < 35% กระจายความเสี่ยงได้ดี | TCI > 55% ถึง 70% ตลาดเริ่มเชื่อมถึงกันแรงแบบช่วงวิกฤต",
      example: "System 19 รายงาน TCI 51.8% แปลว่าเกินครึ่งหนึ่งของแรงเหวี่ยงข้ามสินทรัพย์มาจากอิทธิพลส่งผ่านซึ่งกันและกัน",
      usedIn: ["cockpit-sys19-panel"],
      keywords: "diebold yilmaz gfevd spillover tci connectedness"
    },
    {
      id: "wasserstein",
      group: "math",
      term: "Wasserstein-1 Distance (ระยะทางวัดการเปลี่ยนระบอบตลาด)",
      plain: "วัดว่าการกระจายตัวของผลตอบแทนช่วงล่าสุดต่างจากสภาวะปกติในอดีตมากแค่ไหน",
      detail: "หรือ Earth Mover's Distance คือต้นทุนในการเคลื่อนย้ายรูปทรงกราฟการแจกแจงหนึ่งไปทับอีกรูปหนึ่ง ไวต่อการเปลี่ยนรูปร่างหางและความผันผวนมากกว่าค่าเฉลี่ยเฉยๆ",
      benchmark: "ระยะทางยิ่งกว้างยิ่งแปลว่าตลาดปัจจุบันแปลกไปจากยุคปกติ เช่น เข้าสู่โซน Chop หรือ Stress",
      example: "System 19 ชี้ระยะทางจากสภาวะปัจจุบันถึงกลุ่ม Chop อยู่ที่ ~31.4 bps/วัน ทำให้เห็นว่าตลาดใกล้เคียงสภาวะไหนที่สุด",
      usedIn: ["cockpit-sys19-panel"],
      keywords: "wasserstein earth mover regime distance bps"
    },

    // ===================== 6. OPTIONS, FLOW & MACRO (10) =====================
    {
      id: "atm_iv_surface",
      group: "macro",
      term: "ATM IV & 3D Volatility Surface (ความผันผวนแฝงตลาดออปชัน)",
      plain: "ตัวเลขที่บอกว่าตลาดออปชันคาดว่าราคาสินค้าจะแกว่งแรงกี่เปอร์เซ็นต์ต่อปีในช่วงข้างหน้า",
      detail: "At-the-Money Implied Volatility (ATM IV) ถอดจากราคาออปชันจริงบน Deribit เมื่อเรียงทุก Strike และทุกวันหมดอายุเข้าด้วยกันจะได้กราฟ 3D Volatility Surface ช่วยมองเห็นโซนความกลัวของตลาด",
      benchmark: "IV สูงผิดปกติ = ค่าเบี้ยประกันแพง | IV ต่ำมาก = ตลาดชะล่าใจก่อนเกิดแรงระเบิด",
      example: "BTC ATM IV 30 วันพุ่งจาก 45% เป็น 78% แปลว่าตลาดกำลังเตรียมรับแรงเหวี่ยงใหญ่หรือข่าวสำคัญ",
      usedIn: ["cockpit-aidesk-panel", "view-academy"],
      keywords: "atm iv implied volatility surface deribit 3d options"
    },
    {
      id: "skew_term",
      group: "macro",
      term: "25d Skew & Term Structure (ความกลัวขาลง & โครงสร้างอายุออปชัน)",
      plain: "25d Skew เทียบราคาประกันขาลง (Put) กับเก็งขาขึ้น (Call) ส่วน Term Structure เทียบ IV ระยะสั้นกับระยะยาว",
      detail: "Put แพงกว่า Call แปลว่าคนกลัวร่วงหนัก | ปกติ IV ระยะสั้นต่ำกว่าระยะยาว (Contango) แต่ถ้า IV ระยะสั้นพุ่งแซงระยะยาว (Backwardation / Inverted) แปลว่ากำลังตื่นตระหนกเฉพาะหน้า",
      benchmark: "25d Skew ติดลบหนัก + Backwardation คือสัญญาณให้ลด Leverage คริปโตทันที",
      example: "ถ้า BTC 25d Skew พลิก -12% และ IV 7 วันสูงกว่า IV 90 วัน ถือเป็นสัญญาณป้องกันความเสี่ยงก่อนเปิดบอท Long",
      usedIn: ["cockpit-aidesk-panel"],
      keywords: "25d skew term structure contango backwardation put call"
    },
    {
      id: "max_pain_vrp",
      group: "macro",
      term: "Max Pain & VRP (จุดเจ็บปวดออปชัน & ส่วนต่างเบี้ยความเสี่ยง)",
      plain: "Max Pain คือระดับราคาที่ผู้ซื้อออปชันส่วนใหญ่ขาดทุนสูงสุดตอนหมดอายุ ส่วน VRP คือส่วนต่าง IV ลบ RV",
      detail: "Variance Risk Premium (VRP) มักเป็นบวกเพราะคนยอมจ่ายเบี้ยประกันแพงกว่าความผันผวนจริง (Realized Vol) ในอนาคต แต่หากขายประกันเปล่าโดยไม่จำกัดความเสี่ยงจะเจ็บหนักตอนเกิดวิกฤต",
      benchmark: "ดู Max Pain เป็นจุดสังเกตช่วง 24 ถึง 48 ชม. ก่อนหมดอายุศุกร์ใหญ่ ไม่ใช่สัญญาณฟันธงทิศทาง",
      example: "BTC เทรดที่ 94,000 USD แต่ Max Pain สัปดาห์นี้อยู่ 90,000 USD และ Open Interest หนาแน่น ให้ระวังแรงดึงราคาช่วงใกล้หมดอายุ",
      usedIn: ["cockpit-aidesk-panel", "view-academy"],
      keywords: "max pain vrp variance risk premium realized volatility expiry"
    },
    {
      id: "dix_gex",
      group: "macro",
      term: "DIX & GEX (Dark Pool Index & Gamma Exposure)",
      plain: "DIX ชี้แรงซื้อแอบแฝงของสถาบันใน Dark Pool ส่วน GEX ชี้ว่าดีลเลอร์ออปชันจะช่วยพยุงตลาดหรือเร่งแรงเหวี่ยง",
      detail: "GEX บวกสูง: ดีลเลอร์ต้องขายตอนขึ้นและซื้อตอนลง (ตลาดมักนิ่งซึมขึ้น) | GEX ติดลบ: ดีลเลอร์ต้องซื้อตามตอนขึ้นและขายซ้ำตอนลง (ตลาดเหวี่ยงแรงมาก)",
      benchmark: "DIX > 45% สัญญาณสถาบันทยอยสะสม | GEX < 0 เตือนระวังความผันผวนพุ่งสองทาง",
      example: "วันที่ S&P 500 ย่อแต่ DIX พุ่ง 47% มักบ่งชี้ว่ามีแรงซื้อสถาบันแอบรับของ ขณะที่ GEX ลบหนักแปลว่าห้ามประมาท Stop Loss",
      usedIn: ["cockpit-quantleak-panel"],
      keywords: "dix gex dark pool gamma exposure dealer positioning"
    },
    {
      id: "vpin",
      group: "macro",
      term: "VPIN (Volume-Synchronized Probability of Informed Trading)",
      plain: "วัดว่ากระแสคำสั่งซื้อขายช่วงล่าสุดมีแรงซื้อขายจากผู้รู้ข้อมูลจริง (Toxic Flow) หนาแน่นแค่ไหน",
      detail: "แบ่งข้อมูลตามปริมาณการซื้อขาย (Volume Buckets) แทนเวลา เพื่อจับความไม่สมดุลระหว่างแรงซื้อกับแรงขายก่อนที่สภาพคล่องจะหดหายกะทันหัน",
      benchmark: "VPIN พุ่งสูงเข้าเปอร์เซ็นไทล์บน (> 90%) เตือนความเสี่ยง Flash Crash หรือ Slippage ถ่าง",
      example: "ช่วงข่าวด่วนหรือก่อนเทขายใหญ่ VPIN จะพุ่งขึ้นก่อนราคาดิ่งเพราะฝั่ง Maker ถอยออเดอร์หนี",
      usedIn: ["cockpit-quantleak-panel"],
      keywords: "vpin toxic flow order flow microstructure liquidity"
    },
    {
      id: "funding_rate",
      group: "macro",
      term: "Funding Rate & Open Interest (อัตราค่าถือ Futures & ยอดสัญญาคงค้าง)",
      plain: "ดอกเบี้ยที่ฝั่ง Long และ Short จ่ายให้กันทุก 8 ชม. ในสัญญา Perpetual เพื่อดึงราคาไม่ให้หนีราคา Spot",
      detail: "Funding บวกสูงมาก = คนแห่ Long แน่นตลาด (เสี่ยงถูกบีบขาย Long Squeeze) | Funding ติดลบ = คนแห่ Short แน่น (เสี่ยง Short Squeeze)",
      benchmark: "ปกติ ~0.01% ต่อ 8 ชม. (~10.9%/ปี) | หากพุ่ง > 0.05% ต่อ 8 ชม. ต่อเนื่องแปลว่าตลาดร้อนแรงเกินไป",
      example: "Open Interest ทำสถิติสูงสุดพร้อม Funding พุ่ง +0.08% ให้ระวังแรงเทขายล้างพอร์ตฝั่ง Long รุนแรง",
      usedIn: ["cockpit-intraday-panel", "cockpit-sys19-panel"],
      keywords: "funding rate open interest oi perpetual futures squeeze hyperliquid"
    },
    {
      id: "fred_macro",
      group: "macro",
      term: "FRED Credit & Macro (HY OAS, STLFSI4, Sahm Rule, Term Premium)",
      plain: "ชุดดัชนีสุขภาพเศรษฐกิจและตลาดสินเชื่อจริงจากธนาคารกลางสหรัฐ (Federal Reserve)",
      detail: "HY OAS (BAMLH0A0HYM2) วัดส่วนต่างดอกเบี้ยหุ้นกู้เสี่ยงสูง | STLFSI4 วัดความเครียดการเงิน | Sahm Rule จับสัญญาณเศรษฐกิจถดถอยจากการว่างงาน | T5YIFR วัดเงินเฟ้อคาดการณ์ | THREEFYTP10 วัดส่วนชดเชยความเสี่ยงบอนด์ยาว",
      benchmark: "HY OAS พุ่งเกิน 4.5% ถึง 5.0% หรือ Sahm Rule >= 0.50 เป็นสัญญาณเตือน Risk-Off สำคัญ",
      example: "หุ้นยังไม่ลงแต่ HY OAS ถ่างกว้างขึ้นเร็วและ STLFSI4 ขยับเหนือ 0 แปลว่าตลาดหนี้เริ่มกังวลก่อนตลาดหุ้น",
      usedIn: ["cockpit-sys19-panel", "cockpit-globalintel-panel", "view-sources"],
      keywords: "fred hy oas stlfsi4 sahm rule t5yifr icsa macro credit"
    },
    {
      id: "sec_pit_roic",
      group: "macro",
      term: "SEC EDGAR Point-in-Time & ROIC / Magic Formula",
      plain: "งบการเงิน 10-K/10-Q ทางการของสหรัฐที่ล็อกตามวันที่ยื่นจริง และสูตรวัดคุณภาพกิจการต่อเงินทุน",
      detail: "ROIC (Return on Invested Capital) วัดว่าบริษัทสร้างกำไรได้ดีแค่ไหนต่อเงินลงทุนทั้งหมด ส่วน Magic Formula จับคู่บริษัทที่ ROIC สูงกับราคาที่ไม่แพง (Earnings Yield สูง)",
      benchmark: "ROIC > 15% ต่อเนื่อง + Free Cash Flow เป็นบวก + หนี้น้อย เป็นลักษณะ Quality Compounder",
      example: "ใช้ข้อมูลวันที่ยื่นงบ 10-Q จริงทำให้ไม่เกิด Look-Ahead Bias และกรองหุ้นที่แค่ราคาถูกแต่กิจการเสื่อม (Value Trap) ออกได้",
      usedIn: ["quant-vi-panel", "view-sources"],
      keywords: "sec edgar 10-k 10-q point in time roic magic formula fcf value"
    },
    {
      id: "whale_13f_tic",
      group: "macro",
      term: "13F, TIC & SOMA Balance Sheet (ตามรอยสถาบันและภาครัฐ)",
      plain: "เอกสารเปิดเผยการถือหุ้นของกองทุนยักษ์ (13F), พันธบัตรสหรัฐของต่างชาติ (TIC) และงบดุลเฟด (SOMA)",
      detail: "ช่วยดูทิศทางกระแสเงินใหญ่ระดับประเทศและกองทุน แต่ต้องเข้าใจว่า 13F รายงานช้าหลังจบไตรมาส 45 วัน และ TIC มีความล่าช้าประมาณ 2 เดือน",
      benchmark: "ใช้ยืนยันแนวโน้มการสะสมระยะไตรมาสถึงปี ไม่ใช้จับจังหวะแท่งเทียนรายวัน",
      example: "หากงบดุล SOMA ลดลงต่อเนื่อง (QT) แปลว่าสภาพคล่องดอลลาร์กำลังถูกดูดออก ควรระวังการถือสินทรัพย์เสี่ยงสูง",
      usedIn: ["cockpit-whaleflow-panel"],
      keywords: "13f tic soma whale gov flows institutional fed balance sheet"
    },
    {
      id: "pred_finra",
      group: "macro",
      term: "Prediction Markets & FINRA Reg SHO (Polymarket / Kalshi / Short Vol)",
      plain: "อัตราต่อรองด้วยเงินจริงบนเหตุการณ์เศรษฐกิจ และสัดส่วนวอลุ่มขายชอร์ตรายวันในตลาดหุ้นสหรัฐ",
      detail: "Polymarket และ Kalshi สะท้อนความน่าจะเป็นของตลาดเงินจริง (เช่น เฟดลดดอกเบี้ย) ส่วน FINRA Reg SHO บอกแรงชอร์ตประจำวัน และ DefiLlama ตรวจสุขภาพ Stablecoin กับ DEX TVL",
      benchmark: "กรองเฉพาะตลาดเศรษฐกิจมหภาคที่มีสภาพคล่องจริง (ตัดตลาดกีฬาออก) แล้วเทียบกับสัญญาณสินเชื่อ FRED",
      example: "หาก Polymarket ให้โอกาสเฟดลดดอกเบี้ยพุ่งจาก 35% เป็น 75% พร้อม Treasury Yield ร่วง แปลว่าตลาดกำลังเปลี่ยนมุมมองนโยบายการเงิน",
      usedIn: ["cockpit-sys19-panel"],
      keywords: "polymarket kalshi finra reg sho short volume defillama mempool stablecoin"
    },

    // ===================== 7. MT5 & EXNESS EXECUTION (10) =====================
    {
      id: "lot_contract",
      group: "mt5",
      term: "Lot Size & Contract Size (ขนาดสัญญาซื้อขาย)",
      plain: "หน่วยสั่งซื้อขายบน MT5 โดยขนาด 1.00 Lot มีมูลค่าแตกต่างกันไปตามแต่ละสินค้า",
      detail: "เช่น Forex 1.00 Lot = 100,000 หน่วย | XAUUSD 1.00 Lot = 100 ออนซ์ (ทองขยับ 1 USD ได้/เสีย 100 USD) | บัญชี Cent 1.00 Lot = 1/100 ของบัญชี Standard",
      benchmark: "คำนวณจากระยะ SL และความเสี่ยงเป็น % Equity เสมอ ห้ามกะ Lot เองจากความรู้สึก",
      example: "XAUUSD 0.01 Lot ทองขยับ 10 USD = กำไร/ขาดทุน 10 USD ดังนั้นงบ 1,000 USD ที่เสี่ยง 1% (10 USD) และ SL 10 USD ควรออกแค่ 0.01 Lot",
      usedIn: ["exness-trade-planner-panel", "mt5-bot-panel", "cockpit-mt5audit-panel"],
      keywords: "lot size contract size xauusd btcusd forex pip point"
    },
    {
      id: "acct_types",
      group: "mt5",
      term: "Standard vs Pro vs Cent Account (ประเภทบัญชี Exness)",
      plain: "Standard/Pro ใช้หน่วยเงินจริง USD ส่วน Cent แปลง 1 USD เป็น 100 USC เพื่อให้ซอยขนาด Lot เล็กลงได้ 100 เท่า",
      detail: "บัญชี Pro เด่นเรื่อง Spread แคบมากเหมาะกับกลยุทธ์ที่รัน Lot ปกติขึ้นไป ส่วนบัญชี Cent เหมาะทดสอบบอท Grid หรือ DCA หลายไม้ด้วยงบเล็ก 100 ถึง 1,000 USD ให้รอด Drawdown ได้ละเอียด",
      benchmark: "แปลง Pro เป็น Cent ไม่ได้ด้วยการกดปุ่มเดิม แต่เปิดบัญชีใหม่ประเภท Standard Cent แล้วโอนเงินภายใน (Internal Transfer)",
      example: "งบ 1,000 USD ในบัญชี Standard ออกต่ำสุดได้ 0.01 Lot แต่ใน Cent แสดงเป็น 100,000 USC จึงออกเทียบเท่า 0.0001 Lot Standard ได้",
      usedIn: ["mt5-bot-panel", "exness-trade-planner-panel"],
      keywords: "standard pro cent usc account exness บัญชีเซ็นต์"
    },
    {
      id: "lev_margin_so",
      group: "mt5",
      term: "Leverage, Margin Level & Stop-Out (อัตราทด & จุดบังคับปิดออเดอร์)",
      plain: "Leverage ยิ่งสูงยิ่งวางเงินค้ำ (Margin) น้อย แต่ไม่ได้ลดความเสี่ยงเมื่อราคาสวนทางแม้แต่นิดเดียว",
      detail: "Margin Level % = (Equity / Used Margin) x 100 หากขาดทุนจน Margin Level ร่วงแตะระดับ Stop-Out (เช่น 0% ถึง 20% บน Exness ตามเงื่อนไขบัญชี) ระบบจะบังคับปิดไม้ทันทีและอาจติด NBP (Negative Balance Protection)",
      benchmark: "คุม Margin Level ช่วงปกติให้สูงกว่า 1,000% และตอนจำลองทุกบอทโดน SL พร้อมกันควรเหลือสูงกว่า 300% ถึง 500%",
      example: "บอท 3 ตัวที่ดูปลอดภัยเมื่อรันเดี่ยว อาจกิน Margin รวมจนชน Stop-Out หากทอง BTC และดัชนีโดนกระแทกพร้อมกัน",
      usedIn: ["cockpit-mt5audit-panel", "exness-nexus-panel", "exness-trade-planner-panel"],
      keywords: "leverage margin level stop out nbp free margin call"
    },
    {
      id: "cost_drag",
      group: "mt5",
      term: "Cost Drag (Spread + Commission + Swap กินกำไร)",
      plain: "ต้นทุนการเทรดจริงทั้งหมดคิดเป็นเปอร์เซ็นต์ของกำไรขั้นต้น (Gross Profit)",
      detail: "กลยุทธ์ที่เข้าออกถี่มาก (Scalping) อาจดูดีบน Backtest แต่กำไรหายเกือบหมดเมื่อเจอบวก Spread ถ่างช่วงข่าว ค่าคอมไปกลับ และ Swap ข้ามคืน (Triple Swap คืนวันพุธ)",
      benchmark: "Cost Drag ควร < 15% ถึง 25% ของ Gross Profit และต้องรอด Double-Cost Stress (ต้นทุนเพิ่ม 2x) โดย PF ยัง > 1.15",
      example: "กำไรขั้นต้น 10,000 USD แต่เสียค่าคอมกับ Swap รวม 3,500 USD แปลว่า Cost Drag 35% เสี่ยงพังทันทีหากตลาดแกว่งแคบลง",
      usedIn: ["cockpit-mt5audit-panel", "cockpit-medsoopa-panel", "velocity-surge-panel"],
      keywords: "cost drag spread commission swap double cost stress"
    },
    {
      id: "slippage",
      group: "mt5",
      term: "Slippage & Execution Delay (ราคาคลาดเคลื่อนเวลาส่งคำสั่ง)",
      plain: "ส่วนต่างระหว่างราคาที่กดสั่งหรือราคาที่ตั้ง SL กับราคาที่ได้จับคู่จริงในตลาด",
      detail: "มักเกิดตอนข่าวแรง (CPI/NFP) หรือช่วงตลาดเปิดวันจันทร์ที่สภาพคล่องบาง ใน MT5 Strategy Tester ควรเปิดจำลอง Delay (เช่น 10 ถึง 100 ms) และใช้โหมด Every Tick based on real ticks",
      benchmark: "กลยุทธ์ที่ตายเพราะ Slippage 2 ถึง 3 pip ไม่เหมาะนำไประดับเงินจริงบนบัญชี Retail",
      example: "ตั้ง SL ทองคำที่ 2,650.00 ช่วงข่าว CPI ราคาอาจกระโดดไปปิดจริงที่ 2,646.50 ขาดทุนหนักกว่าที่คำนวณไว้หลายเท่า",
      usedIn: ["cockpit-mt5audit-panel", "cockpit-events-panel", "mt5-bot-panel"],
      keywords: "slippage delay latency every tick real ticks execution"
    },
    {
      id: "martingale_comp",
      group: "mt5",
      term: "Martingale vs Equity Compounding (เบิ้ลไม้หลังแพ้ เทียบ ทบต้นตามทุน)",
      plain: "Martingale เพิ่มขนาด Lot ทันทีหลังไม้แพ้ (อันตรายมาก) ส่วน Equity Compounding เพิ่ม Lot อย่างช้าๆ ตามพอร์ตที่โตขึ้นจริง",
      detail: "ใน MT5 Analyzer เวอร์ชันแก้ใหม่แยก 2 แบบนี้ออกจากกันด้วยค่าสหสัมพันธ์ระหว่าง Lot กับ Balance (lot_bal_corr) และตัวคูณเฉลี่ยหลังแพ้ (mean_loss_step) เพื่อไม่ให้จับผิดพอร์ตทบต้นปกติว่าเป็น Martingale",
      benchmark: "mean_loss_step > 1.25x พร้อม lot_bal_corr ต่ำ = สัญญาณ Martingale อันตราย | lot_bal_corr สูง + mean_loss_step ~1.0x = Compounding ปกติ",
      example: "ทุน 250 USD โตเป็น 10 ล้าน USD Lot เลยขยับจาก 0.01 เป็น 53.33 แต่ไม่ได้เบิ้ลหลังแพ้ (หลังแพ้/ชนะ = 0.92x, Corr = 0.88) จัดเป็น EQUITY_COMPOUNDING ไม่ใช่ Martingale",
      usedIn: ["cockpit-mt5audit-panel", "mt5-bot-panel"],
      keywords: "martingale grid equity compounding lot_bal_corr mean_loss_step"
    },
    {
      id: "tilt_toxic",
      group: "mt5",
      term: "Toxic Hours & Anti-Tilt Streak Brake (ชั่วโมงเสีย & เบรกหลังแพ้ติด)",
      plain: "ตรวจหาชั่วโมงเทรดที่บอทหรือคนแพ้ซ้ำซาก (เช่น ช่วงเปิด/ปิดตลาด Spread ถ่าง) และเบรก Lot เมื่อแพ้ติดกันเป็นชุด",
      detail: "Root-Cause Forensics ใน MT5 Tab 7 สแกนแยกชั่วโมงปิดไม้ (>= 8 ไม้) ที่ PF < 0.85 เพื่อสร้างรายการ InpSkipHours และจำลองการลด Lot เมื่อแพ้ติดกัน 3 ถึง 5 ไม้แบบ Causal ไม่มองอนาคต",
      benchmark: "การตัดชั่วโมงเสียจะมีน้ำหนักน่าเชื่อถือเมื่อแต่ละชั่วโมงมีจำนวนไม้มากพอและยังคงได้ผลในหน้าต่าง OOS",
      example: "หากบอทขาดทุนหนักช่วงเวลา server 03h และ 13h (-5.4% Eq) สามารถนำตัวแปร InpSkipHours = \"3,13\" จากโค้ด MQL5 ใน Tab 7 ไปทดลองกรองต่อได้",
      usedIn: ["cockpit-mt5audit-panel", "view-portfolio"],
      keywords: "toxic hours anti-tilt streak brake skip hours mql5"
    },
    {
      id: "freeroll_antistack",
      group: "mt5",
      term: "FreeRoll & Anti-Stack (กันทุน & ห้ามเปิดไม้ซ้อนจุดเดิม)",
      plain: "FreeRoll เลื่อน SL กันทุนหลังราคาไปทางกำไร ส่วน Anti-Stack ห้ามเปิดออเดอร์เพิ่มถ้าระยะห่างใกล้ไม้เดิมเกินไป",
      detail: "เป็นกลไกหลักในบอท ApexQuad / HyperFusion และรุ่น Guarded เพื่อป้องกันไม่ให้บอทเปิดหลายออเดอร์อัดแน่นในราคาเดียวกันจนแพ้รวดเดียวหมดพอร์ต",
      benchmark: "ต้องระวัง FreeRoll เร็วเกินไปในตลาดเหวี่ยงแรง เพราะอาจถูกสะบัดชนกันทุนก่อนวิ่งไปเป้า TP",
      example: "AntiStack(1.00/0.55) บังคับไม่ให้ไม้ที่สองซ้อนใกล้เกินกว่าค่า ATR ที่กำหนด ทำให้กระจายความเสี่ยงต่อรอบได้ดีกว่า",
      usedIn: ["mt5-bot-panel"],
      keywords: "freeroll anti stack pyramiding ea apexquad hyperfusion"
    },
    {
      id: "ea_tester",
      group: "mt5",
      term: "MT5 Strategy Tester & .xlsx / .csv Audit",
      plain: "เครื่องมือจำลองการวิ่งย้อนหลังของบอทใน MetaTrader 5 ก่อนนำไฟล์ผลลัพธ์มาตรวจละเอียดใน AlphaVault",
      detail: "ข้อผิดพลาดพบบ่อยคือ Backtest บนข้อมูล Open Price Only หรือไม่ตั้ง Spread/Delay และไม่พบกราฟเมื่อบัญชีทดสอบไม่มีประวัติแท่งราคาหรือ Lot ขั้นต่ำไม่ตรงกับเงินทุน (เช่น 100,000 USD vs 1,000 USD)",
      benchmark: "ใช้ Every Tick based on real ticks, Delay >= 10ms, แล้วนำ Report .xlsx ไปรันตรวจครบ 7 แท็บใน System 18",
      example: "ก่อนลงเงินจริงต้องผ่านครบ 3 ด่าน: (1) Strategy Tester (2) System 18 Tab 3 MC & Tab 7 Overfit (3) รัน Demo / Cent Forward-Test อย่างน้อย 1 ถึง 3 เดือน",
      usedIn: ["cockpit-mt5audit-panel", "mt5-bot-panel", "cockpit-forward-panel"],
      keywords: "mt5 strategy tester xlsx csv report backtest ea"
    },
    {
      id: "fx_thai_tax",
      group: "mt5",
      term: "FX Drag & Thai Foreign Tax (ความเสี่ยงค่าเงิน & ภาษีนำเข้าเงินได้)",
      plain: "ผลกระทบจากอัตราแลกเปลี่ยน USD/THB และภาษีเงินได้บุคคลธรรมดาเมื่อโอนกำไรจากการลงทุนต่างประเทศกลับไทย",
      detail: "แม้พอร์ต USD จะกำไร +10% แต่ถ้าเงินบาทแข็งขึ้นจาก 36 เป็น 33 บาท/USD (-8.3%) กำไรจริงเป็นเงินบาทจะเหลือแค่ราว +0.8% ก่อนหักภาษีและค่าโอน",
      benchmark: "คำนวณผลตอบแทนสุทธิเป็นเงินบาท (THB Net) เสมอ และวางแผนจังหวะโอนกลับให้สอดคล้องกับฐานภาษีประจำปี",
      example: "กำไรต่างประเทศที่นำกลับไทย 300,000 บาทที่ฐานภาษี 15% จะเสียภาษีเพิ่ม 45,000 บาท (ควรตรวจสอบเกณฑ์กรมสรรพากรล่าสุดทุกปีก่อนยื่นจริง)",
      usedIn: ["cockpit-thai-panel", "broker-planner-panel"],
      keywords: "fx drag usd thb thai tax ภาษีต่างประเทศ ค่าเงิน"
    },

    // ===================== +18 QUANT ACADEMY DEEP-DIVE TERMS (TOTAL 90) =====================
    {
      id: "omega_ratio",
      group: "perf",
      term: "Omega Ratio (อัตราส่วนผลตอบแทนฝั่งได้เทียบฝั่งเสียทั้งกราฟ)",
      plain: "รวมพื้นที่ของกำไรทั้งหมดที่สูงกว่าเป้าหมาย หารด้วยพื้นที่ของขาดทุนทั้งหมดที่ต่ำกว่าเป้าหมาย โดยไม่สมมติว่ากราฟเป็นระฆังคว่ำ",
      detail: "ต่างจาก Sharpe Ratio ที่สนใจแค่ค่าเฉลี่ยกับความเบี่ยงเบนมาตรฐาน Omega นำข้อมูลทุกโมเมนต์ (Skewness และ Kurtosis) มาคำนวณครบ จึงเหมาะกับกลยุทธ์ที่ผลตอบแทนเบ้หรือไม่ปกติ",
      benchmark: "= 1.0 เสมอตัว | 1.15 ถึง 1.35 ดี | >= 1.5 แข็งแกร่งมาก",
      example: "กลยุทธ์ A ได้กำไรรวมเหนือ 0% เท่ากับ 180 หน่วย และขาดทุนรวมต่ำกว่า 0% เท่ากับ 120 หน่วย ได้ Omega = 180 / 120 = 1.50 แปลว่าฝั่งบวกหนักแน่นกว่าฝั่งลบ 1.5 เท่า",
      usedIn: ["view-academy", "view-stock", "view-lab"],
      keywords: "omega ratio threshold non-normal skewness kurtosis"
    },
    {
      id: "gain_to_pain",
      group: "perf",
      term: "Gain-to-Pain Ratio (Jack Schwager / กำไรสุทธิเทียบขาดทุนรวม)",
      plain: "วัดว่าผลกำไรสุทธิทั้งหมดที่ทำได้ คิดเป็นกี่เท่าของผลขาดทุนทุกเดือนรวมกัน",
      detail: "สูตรคือ (ผลรวมกำไรทุกเดือน) / |ผลรวมเฉพาะเดือนที่ขาดทุน| เป็นตัวชี้วัดยอดฮิตจากหนังสือ Hedge Fund Market Wizards เพราะสะท้อนความคุ้มค่ากับการผ่านเดือนแดงทั้งหมด",
      benchmark: "< 0.8 อ่อน | 1.0 ถึง 1.5 ดี | >= 2.0 ระดับยอดเยี่ยม",
      example: "ตลอด 1 ปี บวกสุทธิรวม +24% และผลรวมเฉพาะเดือนที่ติดลบคือ -12% จะได้ Gain-to-Pain = 24 / 12 = 2.0",
      usedIn: ["view-academy", "view-stock", "view-lab"],
      keywords: "gain to pain schwager monthly loss sum"
    },
    {
      id: "treynor_ratio",
      group: "perf",
      term: "Treynor Ratio (ผลตอบแทนส่วนเกินต่อ 1 หน่วย Beta)",
      plain: "คล้าย Sharpe แต่เปลี่ยนตัวหารจากความผันผวนรวมเป็น Beta เทียบตลาดหุ้น เพื่อวัดความคุ้มค่าต่อความเสี่ยงระบบ",
      detail: "สูตรคือ (R_p - R_f) / Beta เหมาะใช้เทียบกลยุทธ์ที่ถูกนำไปผสมในพอร์ตใหญ่อยู่แล้ว เพราะความเสี่ยงเฉพาะตัวถูกกระจายหายไปบ้างแล้ว เหลือแต่แรงเหวี่ยงตามตลาด (Beta)",
      benchmark: "ต้องระวังกรณี Beta ใกล้ 0 หรือติดลบ เพราะตัวหารจะทำให้ค่า Treynor พุ่งผิดปกติ",
      example: "กลยุทธ์ A กำไรส่วนเกิน 10% มี Beta = 0.50 ได้ Treynor = 0.10 / 0.50 = 0.20 ชนะกลยุทธ์ B ที่กำไรส่วนเกิน 12% แต่ Beta = 1.00 (Treynor 0.12)",
      usedIn: ["view-academy", "cockpit-factor-panel"],
      keywords: "treynor ratio beta systematic risk"
    },
    {
      id: "information_ratio",
      group: "perf",
      term: "Information Ratio (IR / ความสม่ำเสมอในการชนะ Benchmark)",
      plain: "บอกว่ากลยุทธ์สร้างผลตอบแทนชนะดัชนีอ้างอิง (Active Return) ได้สม่ำเสมอแค่ไหนเมื่อเทียบกับความเหวี่ยงที่ฉีกจากดัชนี",
      detail: "สูตรคือ (R_p - R_benchmark) / Tracking Error ต่างจาก Sharpe ตรงที่วัดเทียบกับดัชนี เช่น SPY ไม่ใช่เทียบดอกเบี้ยเงินฝาก",
      benchmark: "< 0 ไม่ชนะตลาด | 0.4 ถึง 0.7 ดี | >= 0.8 ระดับผู้จัดการกองทุนชั้นนำ",
      example: "พอร์ตชนะ SPY เฉลี่ย +4% ต่อปี โดยส่วนต่างผลตอบแทนแกว่ง (Tracking Error) 5% จะได้ IR = 4 / 5 = 0.80",
      usedIn: ["view-academy", "cockpit-factor-panel", "view-stock"],
      keywords: "information ratio ir tracking error active return benchmark"
    },
    {
      id: "capture_ratio",
      group: "perf",
      term: "Upside / Downside Capture & Capture Ratio",
      plain: "บอกว่าเวลาตลาดขึ้น 1% เราขึ้นตามกี่ % (Upside) และเวลาตลาดลง 1% เราลงตามกี่ % (Downside)",
      detail: "Capture Ratio = Upside Capture / Downside Capture เป้าหมายของนักลงทุนคือ Upside สูงกว่า Downside ให้มากที่สุด เพื่อเก็บขาขึ้นและกันขาลงได้จริง",
      benchmark: "Downside Capture <= 40% (กันชนดีมาก) | Capture Ratio > 1.3 ดี, > 2.0 ยอดเยี่ยม",
      example: "กลยุทธ์มี Upside 65% และ Downside 25% ได้ Capture Ratio = 2.60 แปลว่าตลาดขึ้น 10% เราขึ้น +6.5% แต่เวลาตลาดตก -10% เราลงแค่ -2.5%",
      usedIn: ["view-academy", "view-stock", "cockpit-crisis-panel"],
      keywords: "upside capture downside capture ratio asymmetry"
    },
    {
      id: "martin_ratio",
      group: "risk",
      term: "Martin Ratio (Ulcer Performance Index)",
      plain: "เหมือน Calmar หรือ Sharpe แต่ใช้ Ulcer Index เป็นตัวหาร เพื่อลงโทษทั้งการขาดทุนลึกและการติดดอยนาน",
      detail: "สูตรคือ (R_p - R_f) / Ulcer Index เหมาะมากสำหรับคนลงทุนเงินก้อนที่ทนถือแดงยาวนานๆ ไม่ไหว",
      benchmark: "< 0.8 อ่อน | 1.2 ถึง 2.0 ดี | >= 2.5 นุ่มนวลมากถือสบายใจ",
      example: "ผลตอบแทนส่วนเกิน 10% และ Ulcer Index 4% ได้ Martin Ratio = 2.5 สูงกว่าพอร์ตที่กำไร 10% เท่ากันแต่ Ulcer 10% (Martin 1.0)",
      usedIn: ["view-academy", "view-tiers"],
      keywords: "martin ratio ulcer performance index upi"
    },
    {
      id: "underwater_days",
      group: "risk",
      term: "Max Underwater Days (จำนวนวันติดดอยนานที่สุด)",
      plain: "ระยะเวลานานที่สุดตั้งแต่พอร์ตร่วงจากจุดสูงสุดเดิมจนกว่าจะกลับมาทำยอดสูงสุดใหม่ได้อีกครั้ง",
      detail: "วัดเป็นวันทำการ (Trading Days) เช่น ~252 วัน = 1 ปี ช่วยเตรียมใจล่วงหน้าว่าถ้ากลยุทธ์เข้าช่วงพักฐานอาจต้องรอกี่เดือนหรือกี่ปีจึงจะเห็น New High",
      benchmark: "< 180 วัน ฟื้นไว | 250 ถึง 500 วัน ปานกลาง | > 750 วัน (3 ปี+) ต้องมั่นใจในวินัยสูงมาก",
      example: "SPY หลังปี 2008 และ 2022 เคยติดใต้น้ำนานกว่า 500 วันทำการ หากรับไม่ไหวควรผสมทองคำหรือกลยุทธ์ Trend/Pairs เพื่อลดเวลาฟื้นตัว",
      usedIn: ["view-academy", "view-tiers", "cockpit-crisis-panel"],
      keywords: "max underwater days recovery duration time in drawdown"
    },
    {
      id: "tail_ratio",
      group: "risk",
      term: "Tail Ratio (P95 / |P5| / เทียบแรงพุ่งหางขวาต่อแรงดิ่งหางซ้าย)",
      plain: "เทียบขนาดของวันกำไรแรงสุด (เปอร์เซ็นไทล์ที่ 95) กับขนาดของวันขาดทุนแรงสุด (เปอร์เซ็นไทล์ที่ 5)",
      detail: "ค่า > 1.0 แปลว่าวันดวงดีสุดมักบวกแรงกว่าวันดวงซวยสุด (โครงสร้างแบบTrend Following) ส่วนค่า < 1.0 แปลว่ากำไรจำกัดแต่ขาดทุนเปิดกว้าง",
      benchmark: "< 0.85 เสี่ยงหางลบ | 1.0 สมดุล | >= 1.15 ถึง 1.3 ได้เปรียบฝั่งหางขวา",
      example: "วันดีระดับ P95 บวก +2.4% และวันแย่ระดับ P5 ลบ -1.6% จะได้ Tail Ratio = 2.4 / 1.6 = 1.50",
      usedIn: ["view-academy", "cockpit-medsoopa-panel"],
      keywords: "tail ratio p95 p5 skew asymmetry"
    },
    {
      id: "smart_sharpe",
      group: "val",
      term: "Smart Sharpe (Sharpe ปรับแก้ Autocorrelation)",
      plain: "ค่า Sharpe ที่หักผลลวงจากข้อมูลที่วิ่งต่อกันเป็นชุด (Serial Correlation) ออกไป เพื่อให้ไม่ดูดีเกินจริง",
      detail: "สินทรัพย์ที่มี Lag-1 Autocorrelation เป็นบวก (เช่น บอนด์สั้นหรือพอร์ตปรับมูลค่าช้า) จะทำให้ Volatility ดูต่ำหลอกและดัน Sharpe สูงเกินจริง Smart Sharpe จึงใส่ตัวคูณปรับแก้ความเสี่ยงที่แท้จริง",
      benchmark: "เทียบคู่กับ Sharpe ปกติ หาก Smart Sharpe ร่วงต่ำกว่า Sharpe ปกติมากแสดงว่ามีการเรียงตัวติดกันสูง",
      example: "กลยุทธ์ได้ Sharpe ปกติ 1.40 แต่ผลตอบแทนรายวันมีความเชื่อมโยงกันเองสูง (+0.25) ค่า Smart Sharpe จึงถูกลดทอนเหลือ ~1.05",
      usedIn: ["view-academy", "view-lab"],
      keywords: "smart sharpe autocorrelation adjusted lo 2002"
    },
    {
      id: "lag1_autocorr",
      group: "val",
      term: "Lag-1 Autocorrelation (ความเชื่อมโยงกับวันก่อนหน้า)",
      plain: "บอกว่าถ้าวันนี้ผลตอบแทนเป็นบวก พรุ่งนี้มีแนวโน้มบวกต่อ (โมเมนตัม) หรือมักดีดกลับ (Mean Reversion) มากแค่ไหน",
      detail: "วัดค่าสหสัมพันธ์ระหว่าง r_t กับ r_{t-1} (ค่าระหว่าง -1 ถึง +1) ค่าใกล้ 0 แปลว่าสุ่มอิสระ, บวกสูงแปลว่ามีแนวโน้มต่อเนื่อง (หรือราคาขยับช้า), ลบสูงแปลว่าเหวี่ยงสลับไปมา",
      benchmark: "ใกล้ 0 (+/-0.05) เป็นธรรมชาติ | > +0.15 ทำให้ Sharpe เดิมอาจพองหลอก (ต้องตรวจ Smart Sharpe)",
      example: "กลยุทธ์ที่มี Lag-1 Autocorr = +0.20 มักเกิดเป็นรอบชนะติดกันและแพ้ติดกันเป็นชุดยาว จึงควรมี Streak Brake ไว้คุมความเสี่ยง",
      usedIn: ["view-academy", "cockpit-mt5audit-panel"],
      keywords: "lag 1 autocorrelation serial correlation momentum reversion"
    },
    {
      id: "sharpe_ci95",
      group: "val",
      term: "Sharpe 95% CI Lower (ขอบล่างช่วงความเชื่อมั่น 95% ของ Sharpe)",
      plain: "ค่า Sharpe แบบอนุรักษ์นิยมที่สุดที่ยังเชื่อมั่นได้ถึง 95% เมื่อหักความคลาดเคลื่อนจากจำนวนปีข้อมูลที่จำกัด",
      detail: "ข้อมูลยิ่งสั้น (เช่น 2 ปี) ช่วงความคลาดเคลื่อนยิ่งกว้างมาก แม้ค่า Sharpe เฉลี่ยจะดูสูง 1.50 แต่ขอบล่าง CI 95% อาจยังติดลบได้",
      benchmark: "ต้อง > 0.0 จึงเริ่มเชื่อมั่นได้ว่ากลยุทธ์ไม่ได้ชนะเพราะความบังเอิญในช่วงสั้น",
      example: "กลยุทธ์มี Sharpe 0.90 จากข้อมูล 15 ปี ได้ขอบล่าง CI 95% = +0.35 (มั่นใจสูง) เทียบกับตัวที่ Sharpe 1.20 จากข้อมูล 1 ปีซึ่งขอบล่างอาจอยู่ที่ -0.75",
      usedIn: ["view-academy", "view-lab"],
      keywords: "sharpe ci 95 confidence interval lower bound"
    },
    {
      id: "min_trl",
      group: "val",
      term: "MinTRL (Minimum Track Record Length / จำนวนปีขั้นต่ำที่ต้องมี)",
      plain: "บอกว่าต้องมีประวัติข้อมูลยาวอย่างน้อยกี่ปีจึงจะมั่นใจได้ว่ากลยุทธ์นี้เก่งเกินศูนย์จริง (95% Confidence)",
      detail: "คำนวณจาก Sharpe, Skewness และ Kurtosis ยิ่ง Sharpe ต่ำหรือผลตอบแทนมีหางอ้วนติดลบ (Negative Skew) ยิ่งต้องใช้ประวัติข้อมูลยาวขึ้นหลายเท่าจึงจะเชื่อถือได้",
      benchmark: "ควรมีจำนวนปีข้อมูลจริงมากกว่า MinTRL เสมอ (เช่น ข้อมูลจริง 14 ปี และ MinTRL <= 5 ถึง 8 ปี)",
      example: "กลยุทธ์ Sharpe 0.50 ต้องรอ ~11 ปีจึงมั่นใจระดับ 95% แต่ถ้า Sharpe 1.10 และหางสวยอาจใช้แค่ ~2.5 ปี",
      usedIn: ["view-academy", "view-lab"],
      keywords: "mintrl minimum track record length bailey lopez"
    },
    {
      id: "efficient_frontier_cal",
      group: "port",
      term: "Efficient Frontier, Tangency Portfolio & CAL (เส้นขอบพอร์ตมีประสิทธิภาพ)",
      plain: "กราฟแสดงชุดพอร์ตทั้งหมดที่ให้ผลตอบแทนสูงสุดต่อแต่ละระดับความผันผวน พร้อมเส้น CAL ที่ผสมกับเงินสด/พันธบัตรสั้น",
      detail: "Min-Variance คือจุดที่ผันผวนต่ำที่สุด | Max-Sharpe Tangency คือจุดที่เส้นตรงจากดอกเบี้ยไร้ความเสี่ยง (Rf) แตะขอบโค้งได้ชันที่สุด (CAL: Capital Allocation Line)",
      benchmark: "ในทางปฏิบัติการปรับตามจุด Max-Sharpe ย้อนหลังมักกระจุกตัว จึงนิยมเทียบกับ HRP และ Equal-Weight เสมอ",
      example: "พอร์ต 6 สินทรัพย์ใน Academy Panel 7 แสดงเมฆพอร์ตสุ่มเทียบกับจุด Min-Var, Max-Sharpe และสัดส่วนน้ำหนักที่ใช้ได้จริง",
      usedIn: ["view-academy", "hrp-builder-panel"],
      keywords: "efficient frontier markowitz cal capital allocation line tangency min variance"
    },
    {
      id: "asset_quilt_phases",
      group: "port",
      term: "Asset Quilt & 4 Market Phases (ตารางผลตอบแทนรายปี & 4 สภาวะ)",
      plain: "Quilt Chart แสดงอันดับผู้ชนะ/ผู้แพ้รายปีของสินทรัพย์แต่ละกลุ่ม พิสูจน์ว่าไม่มีสินทรัพย์ใดชนะทุกปีตลอดไป",
      detail: "แบ่งวงจรตลาดเป็น 4 ช่วง: Bull (กระทิง), Correction (พักฐาน), Recovery (ฟื้นตัว), และ Bear (หมี) เพื่อให้เห็นชัดว่ากลุ่มไหนเป็นตัวแบกหรือตัวกันชนในแต่ละยุค",
      benchmark: "อย่าไล่ซื้อสินทรัพย์ที่เป็นแชมป์ปีล่าสุดแบบ 100% เพราะมักหมุนเปลี่ยนอันดับในรอบถัดไป",
      example: "ปี 2022 น้ำมันและพลังงานนำตลาดขณะที่หุ้น Tech และบอนด์ยาวร่วงหนัก แต่ปี 2023 หุ้น Tech กลับมาเป็นแชมป์อีกครั้ง",
      usedIn: ["view-academy", "all-weather-panel"],
      keywords: "asset quilt periodic table market phases bull bear correction recovery"
    },
    {
      id: "variance_ratio",
      group: "math",
      term: "Lo-MacKinlay Variance Ratio (VR / กฎรากที่สองของเวลา)",
      plain: "ทดสอบว่าตลาดกำลังเดินเป็นเทรนด์ (VR > 1), วิ่งแบบสุ่ม (VR ≈ 1), หรือชอบเด้งกลับกรอบเดิม (VR < 1)",
      detail: "ตามหลัก Random Walk ความแปรปรวนของผลตอบแทน q วันควรเท่ากับ q เท่าของความแปรปรวน 1 วัน (กฎ sqrt(T)) หากเบี่ยงเบนอย่างมีนัยสำคัญแสดงว่ามีโอกาสเชิงกลยุทธ์ซ่อนอยู่",
      benchmark: "VR > 1.05 เหมาะสาย Trend/Momentum | VR ≈ 1.0 ใกล้สุ่ม | VR < 0.95 เหมาะสาย Mean Reversion",
      example: "ใน Academy Panel 9 หากทองคำมี VR(10 วัน) > 1.10 แปลว่าแนวโน้มมีแรงหนุนต่อเนื่อง ส่วนคู่ FX ที่ VR < 0.90 มักเหวี่ยงกลับกรอบ",
      usedIn: ["view-academy", "cockpit-qf-panel"],
      keywords: "variance ratio lo mackinlay random walk sqrt t"
    },
    {
      id: "enb_absorption",
      group: "math",
      term: "Absorption Ratio & ENB (Effective Number of Bets)",
      plain: "Absorption บอกว่าปัจจัยหลัก 2 ตัวแรกดูดกลืนความเสี่ยงรวมกี่ % ส่วน ENB บอกว่าพอร์ตมีเดิมพันอิสระจริงๆ กี่ขา",
      detail: "คำนวณจาก Eigenvalue ของ PCA: หาก Absorption Ratio ของ PC1+PC2 พุ่งสูงใกล้ 80% ถึง 90% ตลาดกำลังเปราะบางเพราะทุกสินทรัพย์พร้อมลงพร้อมกัน และ ENB จะหดเหลือใกล้ 1",
      benchmark: "ถือ 10 ตัวแต่ ENB < 3 = กระจุกความเสี่ยงสูง | ENB >= 4 ถึง 6 = กระจายความเสี่ยงแท้จริง",
      example: "พอร์ตใน Academy Panel 10 รวม ETF 10 ตัว แต่ถ้า PC1+PC2 ดูดความเสี่ยงไป 78% จะเหลือเดิมพันอิสระจริงแค่ประมาณ 2 ถึง 3 ขา",
      usedIn: ["view-academy", "hrp-builder-panel", "cockpit-sys19-panel"],
      keywords: "absorption ratio enb effective number of bets pca systemic fragility"
    },
    {
      id: "black_scholes_parity",
      group: "macro",
      term: "Black-Scholes & Put-Call Parity (สมการราคาออปชัน)",
      plain: "สูตรมาตรฐานคำนวณราคายุติธรรมของ Call และ Put Option จากราคาหุ้น, Strike, เวลาคงเหลือ (DTE), IV และดอกเบี้ย",
      detail: "Put-Call Parity (C - P = S - K*e^(-rT)) เป็นกฎกันกำไรไร้ความเสี่ยง (Arbitrage) ที่เชื่อมราคา Call และ Put ที่ Strike และวันหมดอายุเดียวกันไว้ด้วยกันเสมอ",
      benchmark: "เหมาะใช้ทำความเข้าใจผลกระทบของเวลา (DTE) และความผันผวน (IV) ก่อนเปิดดูข้อมูล Deribit จริง",
      example: "Spot = 100, Strike = 100, DTE = 45 วัน, IV = 20% ลองปรับ IV จาก 20% เป็น 40% ใน Academy Panel 11 จะเห็นราคา Call และ Put แพงขึ้นเกือบเท่าตัวทันที",
      usedIn: ["view-academy", "cockpit-aidesk-panel"],
      keywords: "black scholes call put option parity dte strike spot"
    },
    {
      id: "option_greeks",
      group: "macro",
      term: "5 Option Greeks (Delta, Gamma, Vega, Theta, Rho)",
      plain: "ตัวชี้วัดความไวทั้ง 5 ด้านที่บอกว่าถ้าตลาดขยับ ราคาออปชันจะเปลี่ยนไปกี่ดอลลาร์",
      detail: "Delta = ขยับตามราคา Spot 1 USD (Call 0 ถึง +1, Put -1 ถึง 0) | Gamma = ความเร็วที่ Delta เปลี่ยน | Vega = ไวต่อ IV เปลี่ยน 1% | Theta = ค่าเสื่อมเวลาต่อวัน (ผู้ซื้อจ่ายทุกวัน) | Rho = ไวต่อดอกเบี้ย",
      benchmark: "ใกล้หมดอายุ (DTE น้อย) ค่า Gamma และ Theta จะพุ่งแรงมาก ส่วน ATM มี Gamma/Vega สูงสุด",
      example: "ถือ Call ที่ Delta 0.50, Vega 0.14, Theta -0.05: ถ้าราคา Spot ขึ้น +2 USD กำไร ~+1.00, ถ้า IV ขึ้น +1% กำไร ~+0.14, แต่ถ้าผ่านไป 1 วันราคาไม่ขยับจะเสียเวลา -0.05",
      usedIn: ["view-academy", "cockpit-aidesk-panel"],
      keywords: "option greeks delta gamma vega theta rho iv decay"
    }
  ];

  const METRIC_TO_TERM = {
    sharpe: "sharpe",
    sortino: "sortino",
    calmar: "calmar",
    omega_ratio: "omega_ratio",
    gain_to_pain: "gain_to_pain",
    ulcer_index: "ulcer_index",
    martin_ratio: "martin_ratio",
    recovery_factor: "recovery_factor",
    max_underwater_days: "underwater_days",
    cvar_95_daily_pct: "cvar_es",
    var_99_daily_pct: "var",
    skewness: "tail_risk",
    excess_kurtosis: "tail_risk",
    tail_ratio: "tail_ratio",
    up_capture_pct: "capture_ratio",
    down_capture_pct: "capture_ratio",
    capture_ratio: "capture_ratio",
    ann_alpha_pct: "alpha_beta",
    correlation_spy: "crisis_corr",
    half_kelly_x: "kelly",
    profit_factor_monthly: "profit_factor",
    expectancy_bps_day: "expectancy",
    psr_0_pct: "dsr_psr",
    dsr: "dsr_psr",
    smart_sharpe: "smart_sharpe",
    treynor_ratio: "treynor_ratio",
    information_ratio: "information_ratio",
    lag1_autocorr: "lag1_autocorr",
    sharpe_ci95_low: "sharpe_ci95",
    min_trl_years: "min_trl"
  };

  window.AV_QUANT_GLOSSARY = {
    groups: GROUPS,
    terms: TERMS,
    metricToTerm: METRIC_TO_TERM
  };
})();
