/* AlphaVault Quant Lab - Deep 45-System Encyclopedia, 5 Usage Playbooks & 128-Term Cross-Linked Glossary Controller */
/* Flat Graphite aesthetic aligned with heydamir/unslop (no emojis, no em-dashes, no prose exclamation marks). */
(function () {
  "use strict";

  const PLAYBOOKS = [
    {
      id: "pb-longterm-etf",
      title: "1. จัดพอร์ตหุ้นและ ETF ถือระยะยาว (มือใหม่ถึงกลาง)",
      audience: "เหมาะสำหรับคนที่มีเงินลงทุนสม่ำเสมอ เช่น เดือนละ 5,000 ถึง 30,000 บาท และต้องการถือสบายใจไม่เฝ้าจอ",
      goal: "คัดกลยุทธ์ที่ผ่านเกณฑ์ความทนทาน ผสมกัน 2 ถึง 3 ตัว คุม Drawdown แล้วแปลงเป็นจำนวนหุ้น/เงินซื้อรายเดือน",
      steps: [
        {
          label: "Strategy Stock",
          detail: "เลือกกลยุทธ์ป้าย PASS ที่ Sharpe สูงและ MaxDD รับไหว เช่น Apex ETF-Only 1.0x หรือ Omni Meta",
          target: { view: "stock", selector: "#view-stock" }
        },
        {
          label: "Risk Tiers",
          detail: "เทียบระดับความเจ็บปวด 6 ระดับ เพื่อไม่เผลอหยิบกลยุทธ์เสี่ยงสูงเกินที่ใจรับได้",
          target: { view: "tiers", selector: "#view-tiers" }
        },
        {
          label: "ผสม 2-5 กลยุทธ์ & FIRE",
          detail: "นำ 2 ถึง 3 กลยุทธ์มาผสมสัดส่วน เช่น 50/30/20 แล้วเช็กโอกาสเกษียณและลำดับผลตอบแทนร้ายสุด",
          target: { view: "factory", selector: "#strategy-blender-panel" }
        },
        {
          label: "คำนวณ DCA & ETF",
          detail: "แปลงสัดส่วนเปอร์เซ็นต์เป็นจำนวนหุ้น/ดอลลาร์ต่อเดือนที่ต้องกดซื้อจริงใน Dime, Webull หรือ IBKR",
          target: { view: "factory", selector: "#broker-planner-panel" }
        },
        {
          label: "My Portfolio",
          detail: "บันทึกไม้ที่ซื้อจริงเพื่อติดตามกำไรขาดทุน สัดส่วนเบี่ยงเบน และเทียบผลจริงกับโมเดล",
          target: { view: "portfolio", selector: "#view-portfolio" }
        }
      ]
    },
    {
      id: "pb-mt5-bot",
      title: "2. สร้างและตรวจบอท Exness MT5 (XAUUSD / BTCUSD / พอร์ตหลายบอท)",
      audience: "เหมาะสำหรับสาย EA ที่เทรดทอง บิตคอยน์ หรือดัชนีบนบัญชี Standard, Pro หรือ Cent",
      goal: "กันบอทสาย Martingale ลวงตา ตรวจความเสี่ยง Leverage และหาจุดตัดขาดทุน/รอบปรับค่าที่ไม่ Overfit",
      steps: [
        {
          label: "บอท Exness MT5 (.mq5)",
          detail: "โหลดและเทียบสเปก EA แบบ Guarded กับแบบ Raw สำหรับงบ 1,000 USD หรือบัญชี Cent",
          target: { view: "factory", selector: "#mt5-bot-panel" }
        },
        {
          label: "คำนวณ Lot Exness",
          detail: "ป้อนเงินทุน สัญลักษณ์ และระยะ SL เพื่อหา Lot และความเสี่ยงเป็นดอลลาร์ก่อนเปิดเทรดจริง",
          target: { view: "factory", selector: "#exness-trade-planner-panel" }
        },
        {
          label: "18. MT5 Excel Analyzer",
          detail: "อัปโหลดไฟล์ .xlsx จาก Strategy Tester เพื่อตรวจครบ 7 แท็บ ทั้ง Monte Carlo ทบต้น พอร์ตหลายสินทรัพย์ และ Walk-Forward Cadence",
          target: { view: "cockpit", selector: "#cockpit-mt5audit-panel" }
        },
        {
          label: "12. AI Trading Desk",
          detail: "เช็ก Deribit Options IV/Skew และสัญญาณ AI ก่อนปล่อยบอท Crypto วิ่งช่วงข่าวแรง",
          target: { view: "cockpit", selector: "#cockpit-aidesk-panel" }
        },
        {
          label: "2. Macro Guard",
          detail: "ดูวันข่าวแรง CPI, NFP, FOMC เพื่อตั้งเวลาหยุดบอทหลบ Spread ถ่าง",
          target: { view: "cockpit", selector: "#cockpit-events-panel" }
        }
      ]
    },
    {
      id: "pb-daily-routine",
      title: "3. เช็กทิศทางตลาดรายวันก่อนเทรด (5-Minute Daily Routine)",
      audience: "เหมาะสำหรับคนที่อยากจับจังหวะ Risk-On / Risk-Off ของตลาดโลกอย่างเป็นระบบใน 5 นาที",
      goal: "รู้ว่าวันนี้ควรเปิดความเสี่ยงเต็ม ลดพอร์ตครึ่งหนึ่ง หรือถือเงินสดรอจังหวะ",
      steps: [
        {
          label: "Market Pulse",
          detail: "ดูคะแนนสภาวะตลาดสด VIX, ค่าสหสัมพันธ์หุ้น-บอนด์ และข่าวเด่นรอบโลก",
          target: { view: "pulse", selector: "#view-pulse" }
        },
        {
          label: "2. Macro Guard",
          detail: "ตรวจปฏิทินเศรษฐกิจวันนี้ว่ามีเหตุการณ์กระแทกความผันผวนหรือไม่",
          target: { view: "cockpit", selector: "#cockpit-events-panel" }
        },
        {
          label: "14. Global Free Intel",
          detail: "เช็กสภาวะสภาพคล่อง FRED, ผลตอบแทนพันธบัตร และแรงเก็งกำไรจากแหล่งข้อมูลฟรีทั่วโลก",
          target: { view: "cockpit", selector: "#cockpit-globalintel-panel" }
        },
        {
          label: "15. Whale & Gov Flows",
          detail: "ดูว่าสถาบันขนาดใหญ่และรัฐบาลกำลังทยอยเพิ่มหรือลดสินทรัพย์ตัวไหน",
          target: { view: "cockpit", selector: "#cockpit-whaleflow-panel" }
        },
        {
          label: "19. Global Frontier",
          detail: "ดูความน่าจะเป็นข่าวเศรษฐกิจจาก Polymarket/Kalshi คู่กับสัญญาณ FRED Credit และ RMT",
          target: { view: "cockpit", selector: "#cockpit-sys19-panel" }
        }
      ]
    },
    {
      id: "pb-anti-overfit",
      title: "4. จับผิด Overfitting และกู้คืนกลยุทธ์ที่เริ่มแผ่ว",
      audience: "เหมาะสำหรับนักวิจัยและสาย Quant ที่ไม่อยากหลงเชื่อ Backtest สวยแต่ขาดทุนในตลาดจริง",
      goal: "แยกแยะผลกำไรจากฝีมือจริงออกจากดวง Data Mining และวางแผนเปลี่ยนค่าอย่างมีวินัย",
      steps: [
        {
          label: "Validation Lab",
          detail: "ตรวจค่า DSR, OOS (2020+), Rolling Walk-Forward และ Monte Carlo ของกลยุทธ์ทั้งคลัง",
          target: { view: "lab", selector: "#view-lab" }
        },
        {
          label: "กู้คืน & แทนที่ Alpha",
          detail: "เช็กสัญญาณ Alpha Decay แล้วเทียบผลของการปรับค่าใหม่ทุก 1M / 3M / 1Y / 3Y / 5Y",
          target: { view: "factory", selector: "#alpha-regen-panel" }
        },
        {
          label: "18. MT5 Excel Analyzer",
          detail: "เปิดแท็บ 7 Alpha Recovery & WF Cadence เพื่อดู E-Value, BOCPD, CSCV PBO และคำแนะนำ KEEP_STATIC หรือ ADOPT",
          target: { view: "cockpit", selector: "#cockpit-mt5audit-panel" }
        },
        {
          label: "13. MedSoopa Lab",
          detail: "ทดสอบสมมติฐานด้วย Bayes Factor, Expected Shortfall และโมเดลปรับขนาดไม้แบบระวังหาง",
          target: { view: "cockpit", selector: "#cockpit-medsoopa-panel" }
        }
      ]
    },
    {
      id: "pb-crisis-shield",
      title: "5. จำลองวิกฤตและวางเกราะกันพอร์ตแตก",
      audience: "เหมาะสำหรับพอร์ตที่มีเงินก้อนใหญ่หรือผสมหลายสินทรัพย์ (หุ้น + ทอง + BTC + บอนด์)",
      goal: "รู้ล่วงหน้าว่าถ้าเกิดเหตุการณ์แบบปี 2008, COVID-19 หรือดอกเบี้ยพุ่งปี 2022 พอร์ตจะยุบเท่าไหร่และต้องกันเงินสดแค่ไหน",
      steps: [
        {
          label: "4. Crisis Lab",
          detail: "จำลองผลขาดทุนย้อนหลังในวิกฤตใหญ่พร้อมเทียบกับการถือ SPY แบบดั้งเดิม",
          target: { view: "cockpit", selector: "#cockpit-crisis-panel" }
        },
        {
          label: "HRP Factory",
          detail: "ดูความสัมพันธ์ช่วงปกติเทียบกับช่วงตลาดล่ม (Crisis Correlation) แล้วให้น้ำหนักแบบ HRP",
          target: { view: "factory", selector: "#hrp-builder-panel" }
        },
        {
          label: "ปรับพอร์ต & DD Brake",
          detail: "ตั้งกฎลดความเสี่ยงอัตโนมัติเมื่อ Equity หลุดเส้นเฉลี่ย และจำลองการรินกำไร (Profit-Skimming)",
          target: { view: "factory", selector: "#rebalance-tracker-panel" }
        },
        {
          label: "6. Thai Tax / FX",
          detail: "คำนวณภาษีเงินได้ต่างประเทศและผลกระทบค่าเงิน THB/USD เมื่อต้องการโอนกำไรกลับไทย",
          target: { view: "cockpit", selector: "#cockpit-thai-panel" }
        }
      ]
    }
  ];

  const SYSTEMS = [
    // ===================== 10 MAIN TABS =====================
    {
      id: "view-stock",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Strategy Stock (คลังกลยุทธ์ที่ผ่านเกณฑ์)",
      location: "แท็บหลักที่ 1",
      what: "รวบรวมเฉพาะกลยุทธ์ที่ทดสอบด้วย Python แบบ T+1 ไร้ Look-Ahead แล้วผ่านครบทุกด่านคัดกรองระดับสถาบัน (Sharpe, Drawdown, OOS 2020+, และเกณฑ์ความทนทาน) แสดงเปรียบเทียบกับดัชนี SPY, QQQ, DIA, GLD, DBC และน้ำมันดิบ WTI",
      howItWorks: "แต่ละกลยุทธ์อ่านสัญญาณหลังปิดตลาดวัน t แล้วส่งคำสั่งจำลองที่ราคาวัน t+1 หักค่าธรรมเนียมแล้วคำนวณผลลัพธ์จริงทั้งช่วงเต็ม (Full), ช่วง Out-of-Sample (2020+) และวิกฤตสำคัญ เพื่อคัดเฉพาะตัวที่สมดุลขึ้นคลัง PASS",
      inputsOutputs: "Input: เลือกดัชนีอ้างอิง (SPY/QQQ/GLD ฯลฯ) และตัวกรองสาขากลยุทธ์ | Output: การ์ดสรุป CAGR, Sharpe, MaxDD, OOS, ป้าย Grade และ Tear-Sheet 5 แท็บเต็มพร้อมโค้ด Python",
      when: "เปิดเป็นหน้าแรกเมื่อต้องการคัดกลยุทธ์ที่น่าเชื่อถือไปจัดพอร์ตหรือต่อยอด",
      example: "1) คลิกการ์ด Nasdaq-100 (QQQ) ด้านบนเพื่อตั้งเป็นเกณฑ์เปรียบเทียบ\n2) คัดกลยุทธ์กลุ่ม Growth/Low-DD เช่น Sharpe > 0.90 และ MaxDD ดีกว่า -20%\n3) กดเข้า Tear-Sheet อ่านกฎเข้าออกและโค้ดจริง หาก OOS ยังนิ่งจึงนำไปผสมต่อใน Strategy Blender",
      readout: "ดูป้าย Grade, OOS Sharpe และ Calmar ควบคู่กัน หาก Full Sharpe สูงมากแต่ OOS ตกแรงแสดงว่าอาจเก่งเฉพาะอดีต",
      keyTerms: ["cagr", "sharpe", "sortino", "calmar", "max_dd", "look_ahead", "is_oos"],
      keywords: "strategy stock คลัง กลยุทธ์ pass benchmark spy qqq dia gld dbc wti tear sheet",
      target: { view: "stock", selector: "#view-stock" }
    },
    {
      id: "view-lab",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Validation Lab (ห้องแล็บทดสอบ & จับผิด Overfit)",
      location: "แท็บหลักที่ 2",
      what: "แสดงผลกลยุทธ์ทั้งหมดที่เคยทดลองรันทั้งตัวที่ผ่าน (PASS) และตัวที่ไม่ผ่าน (LAB/FAIL) เพื่อป้องกัน Survivorship Bias และ Data Mining พร้อมด่านทดสอบความทนทานเชิงสถิติเต็มรูปแบบ",
      howItWorks: "นำผลลัพธ์ทั้งหมดเข้าเทียบด่าน DSR (ลดทอนตามจำนวนสูตรที่ลองทั้งหมด), Rolling Walk-Forward และ Monte Carlo Stress เพื่อแยกฝีมือจริงออกจากดวงสุ่ม",
      inputsOutputs: "Input: ช่องค้นหาชื่อ/รหัส (#QP), ตัวกรองสถานะ และการเรียงลำดับคอลัมน์ | Output: ตารางผลลัพธ์เต็ม เหตุผลการคัดตก และกราฟเปรียบเทียบ",
      when: "ใช้ตรวจสอบว่ากลยุทธ์ที่สนใจชนะตลาดจริงหรือแค่ฟลุ๊กจากการลองหลายสิบแบบ",
      example: "1) เรียงคอลัมน์ตาม DSR หรือ OOS Sharpe\n2) สมมติเจอกลยุทธ์หนึ่งที่ Full Sharpe 1.50 แต่ไม่ผ่านด่านเพราะ DSR < 50% หรือ MC DD95 ลึกเกิน -45% จะเห็นป้ายเหตุผลคัดออกชัดเจน\n3) ใช้ผลนี้คัดเฉพาะกลยุทธ์ที่รอดทุกด่านไปใช้งานจริง",
      readout: "DSR ควรใกล้เคียงหรือสูงกว่า 50% และส่วนต่าง IS เทียบ OOS ไม่ควรร่วงเกินครึ่ง",
      subtabs: [
        { name: "All Backtests Table", desc: "ตารางรวมทุกกลยุทธ์ทั้งตัวที่ผ่านและตกเกณฑ์ พร้อมเหตุผลคัดออกแบบโปร่งใส" },
        { name: "Quantpedia Screener (#QP)", desc: "กลยุทธ์คัดกรองจากฐานงานวิจัย Quantpedia ที่แปลงมาทดสอบในระบบจริง" },
        { name: "DSR & Rolling Walk-Forward", desc: "ลดทอน Sharpe จาก Multiple-Testing Bias และทดสอบหน้าต่างเลื่อนหลายรอบ" },
        { name: "Monte Carlo Robustness", desc: "จำลองสลับลำดับและ Parameter Perturbation เพื่อดูความแกว่งและโอกาสพัง" }
      ],
      keyTerms: ["dsr_psr", "is_oos", "wfa_wfe", "monte_carlo", "look_ahead", "survivorship", "profit_factor"],
      keywords: "validation lab แล็บ ทดสอบ dsr overfit walk forward monte carlo quantpedia qp",
      target: { view: "lab", selector: "#view-lab" }
    },
    {
      id: "view-tiers",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Risk Tiers (แผนที่ความเสี่ยง 6 ระดับ)",
      location: "แท็บหลักที่ 3",
      what: "จัดกลุ่มกลยุทธ์ทั้งหมดตามความเจ็บปวดและเพดาน Max Drawdown จากระดับอนุรักษ์นิยมสุดไปจนถึงสายเร่งพอร์ตดุดัน พร้อมเมทริกซ์เทียบผลตอบแทนต่อความเสี่ยง",
      howItWorks: "จัดหมวดหมู่ตาม MaxDD, Annualized Volatility และความหนักหน่วงช่วงวิกฤต ทำให้เห็นการแลกเปลี่ยน (Risk-Return Tradeoff) ชัดเจนในหน้าเดียว",
      inputsOutputs: "Input: เพดานขาดทุนที่ใจรับไหว | Output: รายชื่อกลยุทธ์ที่อยู่ในโซนความเสี่ยงนั้นพร้อม CAGR, Sharpe, Calmar, MaxDD",
      when: "ใช้เลือกกลยุทธ์ให้ตรงกับใจและระยะเวลาถือของตัวเองก่อนเริ่มลงเงินจริง",
      example: "1) หากรับขาดทุนชั่วคราวได้ไม่เกิน -15% ให้เลือกดู Tier ต่ำถึงกลางเท่านั้น\n2) เทียบในกลุ่มเดียวกัน เช่น Kalman Pairs (-5.9% DD) เทียบ Omni Meta (-11.1% DD)\n3) ตัดสินใจเลือกตัวที่ถือข้ามปีแดงได้โดยไม่ขายก้นเหว",
      readout: "จำไว้ว่าขาดทุน -50% ต้องทำกำไรกลับ +100% จึงเท่าทุน เลือก Tier ที่ถือข้ามช่วงแดงได้จริง",
      keyTerms: ["max_dd", "ulcer_index", "calmar", "cagr", "sequence_risk", "cppi"],
      keywords: "risk tiers เสี่ยง max drawdown calmar ระดับความเสี่ยง conservative aggressive",
      target: { view: "tiers", selector: "#view-tiers" }
    },
    {
      id: "view-research",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Research Papers (คลังงานวิจัยฟรี & External Gauntlet)",
      location: "แท็บหลักที่ 4",
      what: "รวบรวมแหล่งงานวิจัยเชิงปริมาณแบบเปิดฟรี (SSRN, arXiv, Quantpedia, Alpha Architect, AQR) พร้อมระบบทดสอบคัดกรองกลยุทธ์จากอินเทอร์เน็ตและ YouTube ก่อนรับเข้าคลัง",
      howItWorks: "คัดกรองไอเดียภายนอกผ่านด่าน Gauntlet (5 ด่าน) ด้วยข้อมูลราคาจริงและหักต้นทุน หากผ่านจึงนำมาพิจารณาเพิ่มเป็นกลยุทธ์ในระบบ",
      inputsOutputs: "Input: คำค้นหัวข้อวิจัยหรือสถานะผ่าน/ไม่ผ่าน | Output: รายการเปเปอร์พร้อมลิงก์อ่านฟรีและผลทดสอบ Gauntlet",
      when: "เปิดเมื่อต้องการหาไอเดียกลยุทธ์ใหม่ๆ หรือตรวจที่มาทางวิชาการของโมเดลในระบบ",
      example: "1) กรองเฉพาะสถานะผ่านเกณฑ์ Gauntlet เพื่อดูว่ากลยุทธ์จากเว็บ/YouTube ตัวไหนทำเงินได้จริง\n2) ค้นคำว่า momentum หรือ volatility เพื่อเปิดอ่านเปเปอร์ต้นทาง\n3) นำตัวที่รอดไปเทียบกับคู่แข่งเดิมใน Strategy Stock",
      readout: "งานวิจัยที่มีเหตุผลทางเศรษฐกิจรองรับ (Risk Premia หรือพฤติกรรมคน) มักอยู่รอดนานกว่าสูตรหาจุดตัดบังเอิญ",
      keyTerms: ["survivorship", "dsr_psr", "is_oos", "mr_tsmom", "alpha_beta"],
      keywords: "research papers งานวิจัย ssrn arxiv quantpedia external gauntlet youtube",
      target: { view: "research", selector: "#view-research" }
    },
    {
      id: "view-sources",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Data Hub (ศูนย์ข้อมูลตลาด & ตั้งค่า Auto-Sync)",
      location: "แท็บหลักที่ 5",
      what: "มอนิเตอร์สถานะฟีดข้อมูลฟรีทั้งหมดในระบบ (หุ้นสหรัฐ, ETF, ทองคำ, น้ำมัน, คริปโต, งบการเงิน SEC EDGAR, ดอกเบี้ย FRED) แสดงจำนวนแท่งราคา วันที่ล่าสุด และสถานะ ONLINE/ERROR",
      howItWorks: "Local Server อัปเดตอัตโนมัติรายชั่วโมง ส่วน Vercel Cloud Production อัปเดตทุก 4 ชั่วโมงผ่าน GitHub Actions (รวมวันเสาร์อาทิตย์สำหรับ BTC 24/7) แล้วสร้าง Snapshot ชุดใหม่ส่งขึ้นเว็บ",
      inputsOutputs: "Input: สวิตช์ Auto-Sync (โหมด Local) | Output: ตารางสถานะทุกฟีด, วันอัปเดตล่าสุด และจำนวนแท่งข้อมูล",
      when: "เปิดเช็กเมื่อสงสัยว่าข้อมูลเก่าไหม หรือต้องการดูว่าแหล่งข้อมูลไหนกำลังล่ม",
      example: "1) เช็กวันที่ล่าสุดของกลุ่ม US Equities และ Gold/Forex หากช้ากว่าวันทำการเกิน 2 วันให้ตรวจ log\n2) ตรวจสถานะ SEC EDGAR และ FRED Macro ว่ายังมีแคชสำรองพร้อมใช้งานหรือไม่\n3) บน Vercel ดูเวลาซิงค์รอบถัดไปที่แถบบนหรือในหน้านี้",
      readout: "ถ้าฟีดหนึ่งขึ้น ERROR ชั่วคราว ระบบจะใช้แคชล่าสุดรองรับไว้ไม่ให้หน้าเว็บล่ม",
      keyTerms: ["fred_macro", "sec_pit_roic", "look_ahead"],
      keywords: "data hub ข้อมูล auto sync sec edgar fred yfinance online error snapshot",
      target: { view: "sources", selector: "#view-sources" }
    },
    {
      id: "view-factory",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Quant Factory (โรงงานสร้างพอร์ต & บอท 15 เครื่องมือ)",
      location: "แท็บหลักที่ 6",
      what: "ศูนย์ปฏิบัติการแปลงงานวิจัยให้ลงมือทำได้จริง รวม 15 เครื่องมือใหญ่ตั้งแต่ Omni Meta 5-in-1, บอท Exness MT5 (.mq5), เครื่องคิดเลข Lot/DCA, กลยุทธ์หุ้นและ VI, HRP Portfolio, ศูนย์กู้คืน Alpha ไปจนถึงตัวผสม 2 ถึง 5 กลยุทธ์พร้อมจำลอง FIRE",
      howItWorks: "เชื่อมข้อมูลสดจากคลังกลยุทธ์และราคาตลาดล่าสุดเข้ากับเครื่องคำนวณและตัวจำลองเฉพาะทาง เพื่อให้คุณนำไปกดซื้อขายหรือออกโค้ดบอทได้ทันที",
      inputsOutputs: "Input: เลือกเครื่องมือจากแถบปุ่มลัดด้านบน | Output: แผนจัดน้ำหนัก, รายการซื้อ DCA, ขนาด Lot หรือโค้ดบอท",
      when: "ใช้ทุกครั้งก่อนจัดพอร์ต ปรับน้ำหนักรายเดือน หรือสร้างโค้ดบอทไปรัน MT5",
      example: "1) กดแถบปุ่มลัดด้านบนสุดเพื่อกระโดดไปเครื่องมือที่ต้องการทันทีโดยไม่ต้องเลื่อนหา\n2) บนมือถือปัดแถบปุ่มลัดแนวนอนได้ในแถวเดียว\n3) ถ้าไม่แน่ใจว่าจะใช้ตัวไหน กดปุ่มคู่มือ 15 เครื่องมือที่อยู่ท้ายแถบ",
      readout: "ไม่ต้องใช้ครบทั้ง 15 ตัว ให้เลือกเฉพาะ 2 ถึง 3 เครื่องมือที่ตรงกับโบรกเกอร์และสินทรัพย์ของคุณ",
      keyTerms: ["hrp", "kelly", "rebal_netting", "lot_contract", "dca_fire"],
      keywords: "quant factory โรงงาน hrp บอท mt5 dca lot exness omni meta",
      target: { view: "factory", selector: "#view-factory" }
    },
    {
      id: "view-portfolio",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "My Portfolio (บันทึกพอร์ตจริง & Trade Journal)",
      location: "แท็บหลักที่ 7",
      what: "สมุดพอร์ตส่วนตัวสำหรับบันทึกสินทรัพย์ที่ถืออยู่จริง ราคาต้นทุน เงินสด และหลายพอร์ตย่อย (เช่น พอร์ตหุ้นยาว vs พอร์ต Exness) คำนวณกำไรขาดทุนและเทียบผลจริงกับโมเดล Backtest",
      howItWorks: "จับคู่รายการถือจริงกับน้ำหนักเป้าหมายของกลยุทธ์ในคลัง แล้วคำนวณ Real-vs-Model Attribution พร้อมบันทึกพฤติกรรมอารมณ์เทรดใน Trade Journal",
      inputsOutputs: "Input: รายการซื้อ/ขายจริง ราคา เงินสด และหมายเหตุอารมณ์ | Output: PnL สุทธิ, สัดส่วนเบี่ยงเบน และส่วนต่างจริงเทียบโมเดล",
      when: "ใช้หลังกดซื้อขายจริงเพื่อเช็กว่าผลพอร์ตจริงเดินตามโมเดล หรือหลุดแผนเพราะอารมณ์",
      example: "1) สร้างพอร์ตย่อย Long-Term ETF แล้วใส่ซื้อ QQQ 5 หุ้น และ GLD 3 หุ้น\n2) เปิด Attribution เพื่อเช็กว่าผลต่างมาจากค่าคอม slippage หรือการเข้าช้ากว่าสัญญาณ\n3) จดอารมณ์ตอนเปิด/ปิดไม้ (เช่น กลัวตกรถ) เพื่อตรวจสถิติแพ้ซ้ำปลายเดือน",
      readout: "หากผลจริงแพ้โมเดลสม่ำเสมอเกิน 2% ต่อปี ให้เช็กที่ค่า Spread, ภาษี และการแหกกฎตัวเองก่อนโทษกลยุทธ์",
      keyTerms: ["cost_drag", "slippage", "tilt_toxic", "rebal_netting", "alpha_beta"],
      keywords: "my portfolio พอร์ตจริง trade journal attribution pnl กำไรขาดทุน",
      target: { view: "portfolio", selector: "#view-portfolio" }
    },
    {
      id: "view-pulse",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Market Pulse (เรดาร์สภาวะตลาด & ข่าวสด)",
      location: "แท็บหลักที่ 8",
      what: "สรุปบรรยากาศตลาดโลกแบบเรียลไทม์ รวมดัชนีหลัก ค่า VIX ความสัมพันธ์หุ้นกับบอนด์ สถานะ Regime (Low-Vol Bull / High-Vol Bull / Chop / Bear Crash) แผนที่แปลงสภาวะตลาดเป็นน้ำหนักพอร์ตแนะนำ และกระดานข่าวคัดกรองตาม Ticker",
      howItWorks: "ดึงสัญญาณความผันผวน แนวโน้ม และอัตราผลตอบแทนพันธบัตรมาจัดสภาวะตลาด แล้วแมปเข้ากับน้ำหนักแนะนำของแต่ละกลุ่มกลยุทธ์ (Trend / Mean Reversion / เงินสด)",
      inputsOutputs: "Input: คำค้น Ticker ข่าวหรือเลือกดูโหมด Regime | Output: ป้ายสภาวะตลาด, แผนที่น้ำหนักแนะนำ และข่าวเด่นรอบโลก",
      when: "เปิดเช็กสั้นๆ วันละ 1 ครั้งก่อนตัดสินใจเพิ่มหรือลดความเสี่ยง",
      example: "1) ดูป้ายสภาวะตลาด หากเปลี่ยนจาก Low-Vol Bull เป็น High-Vol Chop\n2) เปิด Regime Allocation Map ระบบจะแนะนำลดกลุ่ม Trend แล้วเพิ่ม Mean Reversion หรือเงินสด\n3) ค้นข่าว XAU หรือ NVDA เพื่อดูปัจจัยกระทบสินทรัพย์ที่ถืออยู่",
      readout: "สัญญาณ Regime เหมาะไว้ปรับน้ำหนักอย่างค่อยเป็นค่อยไป ไม่ใช่ไว้ล้างพอร์ตเข้าออกทุกวัน",
      keyTerms: ["regime", "hmm_markov", "turbulence", "fred_macro"],
      keywords: "market pulse ตลาด live vix regime allocation ข่าว สภาวะตลาด",
      target: { view: "pulse", selector: "#view-pulse" }
    },
    {
      id: "view-cockpit",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Live Cockpit (ห้องบังคับการ 19 ระบบระดับกองทุน)",
      location: "แท็บหลักที่ 9",
      what: "รวบรวมเครื่องมือเฉพาะทาง 19 ระบบ แบ่งเป็น 3 แผนก: Execution & Risk (1-6), Quant Labs (7-11), และ Live Intelligence (12-19) พร้อมแบนเนอร์ 6-Pillar Command Consensus ด้านบนสุดสรุปคะแนน Risk-On/Risk-Off รวม 0 ถึง 100",
      howItWorks: "แบนเนอร์ Consensus อ่านผลสรุปจาก Macro/VIX (15%), Sys 12 AI Desk (20%), Sys 13 MedSoopa (15%), Sys 14 Global Intel (15%), Sys 15 Whale Flows (15%) และ Sys 16 Frontier (20%) มารวมเป็นคะแนนเดียวและแจ้งเตือน Conflict Flag หากโหวตสวนทางกัน",
      inputsOutputs: "Input: กรองแผนกหรือเปิดโหมดโฟกัสทีละระบบ | Output: คะแนน Risk Budget แนะนำ, Systemic Risk และการเข้าถึงทั้ง 19 เครื่องมือ",
      when: "ใช้สำหรับวิเคราะห์เชิงลึก ตรวจบอท MT5 อ่านข่าวสถาบัน และดูสัญญาณออปชันหรือความเสี่ยงก่อนลงมือเทรดจริง",
      example: "1) กดเลือกแผนก Live Intelligence (12-19) เพื่อซ่อนแผงที่ไม่เกี่ยวข้อง\n2) เปิดปุ่มโหมดโฟกัสทีละระบบเพื่อให้หน้าจอสั้นและอ่านง่ายบนมือถือ\n3) กดปุ่มคู่มือระบบนี้บนแถบ dock เพื่ออ่านวิธีใช้และคำศัพท์เฉพาะระบบที่กำลังดูอยู่",
      readout: "ดู Composite Score ร่วมกับ Conflict Flag หากแต่ละเสาหลักโหวตสวนทางกันมากควรลดขนาดไม้",
      keyTerms: ["regime", "fred_macro", "whale_13f_tic", "atm_iv_surface", "turbulence"],
      keywords: "live cockpit 19 tools consensus focus mode execution quant live intelligence",
      target: { view: "cockpit", selector: "#view-cockpit" }
    },
    {
      id: "view-academy",
      category: "main",
      groupLabel: "หน้าหลัก (Main Tabs)",
      title: "Quant Academy (คู่มือ 30 ค่าวัดผล, 12 Infographics & 72 คำศัพท์)",
      location: "แท็บหลักที่ 10",
      what: "ห้องเรียน Quant ฉบับข้อมูลจริงปี 2012 ถึง 2026 รวมสารบัญ 45 ระบบ พจนานุกรม 128 คำศัพท์ สารานุกรม 30 ตัวชี้วัดระดับสถาบัน และ 12 ภาพกราฟอินเทอร์แอกทีฟพร้อมเครื่องคิดเลขสด",
      howItWorks: "เชื่อมตรงกับข้อมูลผล Backtest จริงของคลัง 69 กลยุทธ์ ให้คุณเลือกฉาย X-Ray ดูจุดแข็ง/จุดอ่อนครบ 30 ค่าวัดผลของกลยุทธ์ใดก็ได้เทียบค่ากลางคลัง",
      inputsOutputs: "Input: เลือกกลยุทธ์ใน X-Ray, ค้นหาคำศัพท์ หรือลองเปลี่ยนตัวแปรในเครื่องคิดเลข | Output: เกจวัดคะแนนทั้ง 30 ตัวและกราฟเข้าใจง่าย",
      when: "เปิดเมื่ออ่านตัวเลขในหน้าอื่นแล้วอยากเข้าใจความหมายลึกๆ หรืออยากส่อง X-Ray กลยุทธ์ทีละตัว",
      example: "1) เปิด Panel 0 ค้นคำศัพท์ที่ไม่คุ้น เช่น PBO, GEX หรือ Martingale\n2) เลือกกลยุทธ์ใน Panel 1 X-Ray เพื่อเทียบ Sortino, Ulcer และ DSR กับค่ากลางคลัง\n3) ลองกดเครื่องคิดเลข Lump Sum vs DCA ใน Panel 12",
      readout: "อย่าดู Sharpe ตัวเดียว ลองดูคู่ Sortino, Ulcer Index และ Tail Risk ไปพร้อมกันเสมอ",
      subtabs: [
        { name: "Panel 0: 45 Systems + 5 Playbooks + 128 Glossary", desc: "สารบัญครบทั้งเว็บ เส้นทางใช้งาน และพจนานุกรมคำศัพท์ค้นไว" },
        { name: "Panel 1: 30-Metric X-Ray", desc: "ฉายคะแนน 30 ค่าวัดผลของกลยุทธ์ที่เลือกเทียบค่ากลางคลังและเกณฑ์สถาบัน" },
        { name: "Panel 2-6: Quilt, DD, Risk Parity, Screener, Lifecycle", desc: "Asset Quilt 15 ปี กฎฟื้นตัว DD และแผนภาพ 4 สภาวะตลาด" },
        { name: "Panel 7-12: EF, Markov, GARCH, PCA, VRP & DCA", desc: "โมเดลคณิตศาสตร์และเครื่องคิดเลข Lump Sum vs DCA" }
      ],
      keyTerms: ["sharpe", "sortino", "ulcer_index", "erc_rp", "hmm_markov", "garch_rough", "pca", "max_pain_vrp", "option_greeks", "dca_fire"],
      keywords: "quant academy คู่มือ 30 metrics infographic x-ray sortino ulcer kelly garch pca vrp dca",
      target: { view: "academy", selector: "#view-academy" }
    },

    // ===================== 15 QUANT FACTORY TOOLS =====================
    {
      id: "mt5-bot-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "บอท Exness MT5 (.mq5)",
      location: "Quant Factory > #mt5-bot-panel",
      what: "เปรียบเทียบและจัดเตรียมสเปกบอท EA สำหรับ MetaTrader 5 บนโบรกเกอร์ Exness (รองรับแนวคิด Guarded vs Raw Grid และ Trend/Breakout) แสดงผล Backtest เทียบงบ 1,000 USD ทั้งบัญชี Standard และ Cent",
      howItWorks: "เปรียบเทียบผลลัพธ์ของบอทที่มีตัวเบรก DD, FreeRoll และ Anti-Stack กับแบบปล่อย Grid ดิบในช่วงตลาดวิ่งแรงและทองคำลงหนัก -18%",
      inputsOutputs: "Input: เลือกประเภทบัญชี (Standard / Cent) และโหมด EA | Output: ตารางเทียบผลรอดชีวิต, MaxDD, กำไรสุทธิ และคำแนะนำตั้งค่า",
      when: "ใช้ก่อนดาวน์โหลดหรือคอมไพล์ไฟล์ EA (.mq5) ไปติดตั้งบน MT5 / VPS",
      example: "1) เทียบ Guarded (มี DD-Stop และ Anti-Stack) กับ Raw บนช่วงทองคำลงแรง -18%\n2) งบ 1,000 USD หากต้องการซอย Lot ละเอียดให้เปิดบัญชี Standard Cent (100,000 USC)\n3) นำไฟล์รายงาน .xlsx จาก Strategy Tester ไปตรวจต่อใน System 18",
      readout: "บอทที่รอดตลาดผันผวนหนักโดยไม่ชน Stop-Out สำคัญกว่าบอทที่กราฟพุ่งชันแต่ตายตอนทองดิ่งรอบเดียว",
      keyTerms: ["acct_types", "freeroll_antistack", "martingale_comp", "ea_tester", "lot_contract"],
      keywords: "mt5 bot exness mq5 ea standard cent guarded raw xauusd btcusd",
      target: { view: "factory", selector: "#mt5-bot-panel" }
    },
    {
      id: "mt5-internet-lab-panel",
      category: "factory",
      groupLabel: "Quant Factory (16 เครื่องมือ)",
      title: "วิจัยและคิดค้นบอท MT5 หลาย TF, All-Regime & Pyramid Suite (× 6 DD Tiers)",
      location: "Quant Factory > #mt5-internet-lab-panel",
      what: "รวมกลยุทธ์งานวิจัยสากล + กลยุทธ์ AlphaVault L/S เดิม 21 ตัว พร้อมชุด All-Regime Multi-Engine Suite 8 ตัว (origin: all_regime_swarm) และชุด Pyramid เร่งกำไรใหม่ (origin: pyramid_turbo) ที่ใช้การทบไม้แบบ Free-Roll House-Money ครอบคลุม 6 Timeframe (M30, H1, H2, H4, D1, W1) พร้อมตารางสูตรคัดตกกัน Survivorship Bias และจำลองแบบ MT5 Parity (Open→Open, Hard SL, Max Trade Risk 8%/16%, Inertia 25%, PartialClose) เทียบ 6 ระดับ Drawdown และปุ่มเทียบ Exness MT5 2018+",
      howItWorks: "แยกตัวกรองชัดเจน 4 แหล่งที่มา (Pyramid เร่งกำไร / All-Regime ใหม่ / คิดค้นเอง L/S / งานวิจัยเน็ต) โดยชุด All-Regime ใช้ 5-State Regime Router สลับเอนจินเฉพาะทางที่ผ่านผลทดสอบจริง ส่วนชุด Pyramid เร่งกำไรเริ่มไม้แรกขนาดเล็กเพื่อลดความเสียหายช่วงไซด์เวย์ แล้วค่อยทบไม้ L2 ถึง L4 เมื่อกำไรลอยตัวล็อกเหนือ Breakeven (Free-Roll) พร้อมบีบ Chandelier Trail แน่นขึ้น ภายใต้ Exness Shadow HMR (1:50 BTC / 1:100 XAU / 1:100 USTEC) และ Auto Order-Splitter บนฟิสิกส์ AV_BARS_PER_YEAR + 3-Stage DD Brake",
      inputsOutputs: "Input: เลือกระดับ DD (1 ถึง 6), ช่วงเวลา (Full / เทียบ Exness MT5 2018+), ทุน (USD), ประเภทบัญชี (Standard/Cent), ตัวกรอง Pyramid เร่งกำไร / All-Regime ใหม่ / AlphaVault L/S / งานวิจัยเน็ต / คู่เทรด และ Timeframe | Output: ตารางเปรียบเทียบพร้อมป้าย Pyramid Turbo / All-Regime Suite, Infographic SVG + SL Hits, กราฟ 6-Tier Frontier/Equity/Yearly, ค่าวัดผลระดับสถาบัน + Exness MT5 Parity (2018+), ตารางคัดตก และไฟล์ .mq5 / .set",
      when: "ใช้เมื่อต้องการเลือกบอท MT5 ครบทุกสภาวะตลาด หรือเลือกสายทบไม้ Pyramid Accelerators ที่เร่งอัตราโตทบต้นโดยยังคง Dynamic Blow-Up ต่ำบน Exness จริง",
      example: "1) กดชิปตัวกรอง Pyramid เร่งกำไร เพื่อแยกดูเฉพาะชุดทบไม้ Free-Roll ทั้ง BTCUSD, XAUUSD และ USTEC\n2) กดปุ่ม All-Regime ใหม่ เพื่อเทียบกับเอนจินพื้นฐานเดิมและ Meta-EA\n3) กดปุ่ม เทียบ Exness MT5 2018+ แล้วตรวจ SL Hits, Dyn Blow-Up% และ 2x Cost Stress\n4) ดาวน์โหลด .mq5/.set แล้วตั้ง Strategy Tester ให้ตรงกับ InpTimeframe และตรวจเพดาน HMR",
      readout: "ใน Timeframe สั้นอย่าง H1/H2 ให้ตรวจ 2x Cost Sharpe เสมอ สำหรับ ar_session_raid_xau_h1 (ENG-B1 H1) ใช้ Swap-Free Chandelier Trail 4.0x/3.2x ATR24 พร้อมฟังก์ชัน UK/US DST แทน M30 EOD flatten ที่แพ้ Spread และถูกคัดตก ส่วนสาย Pyramid ให้เทียบผลบน Tier 5-6 คู่กับ MaxDD เสมอและเช็กว่าทบไม้เฉพาะเมื่อกำไรลอยตัวล็อก BE แล้วเท่านั้น",
      subtabs: [
        { name: "Pyramid Accelerators (origin: pyramid_turbo)", desc: "ชุดทบไม้ Free-Roll Multi-Layer ทั้ง Rocket H4, Fractal Dip XAU, D1 Coil Super-Cycle, Session Impulse, House-Money Turbo Meta-Bot และ USTEC Dip-to-Breakout" },
        { name: "All-Regime Suite (ENG-A2 / A3 / B1 / C1+C3 / C2 / E1)", desc: "เอนจินเฉพาะทางแก้จุดบอดแต่ละสภาวะตลาด ทั้งไซด์เวย์ หลอกเบรก ทุบแรง+เด้ง V-Bottom เซสชันทอง H1 และเทรนด์ซึมช้า" },
        { name: "Unified Single-Bot Meta-EA (BTC / XAU H4)", desc: "บอทไฟล์เดียวที่ใช้ 5-State Regime Router (S4 Panic > S3 Squeeze > S1 Up > S2 Down > S0 Range) สลับเอนจินอัตโนมัติ" },
        { name: "Exness Shadow HMR & Auto Order-Splitter", desc: "จำกัดความเสี่ยง Leverage ปลอม/จริงช่วงข่าวและวันหยุด (1:50 BTC / 1:100 XAU) พร้อมซอยออเดอร์อัตโนมัติเมื่อเกิน Max Lot" }
      ],
      keyTerms: [
        "v2_discrete_vs_churn",
        "v2_be_choke_myth",
        "v2_bps_swapfree_servers",
        "apex_dna_penta_quad",
        "apex_cme_ratio_fx",
        "apex_multi_horizon_donchian",
        "apex_mc95_guard",
        "pyr_freeroll_rocket",
        "pyr_fractal_dip",
        "pyr_coil_supercycle",
        "pyr_session_compound",
        "pyr_housemoney_turbo",
        "pyr_dip_to_breakout",
        "ar_regime_router",
        "ar_unified_meta_ea",
        "ar_trap_fade",
        "ar_crash_waterfall",
        "ar_session_raid",
        "ar_keltner_chop",
        "ar_grind_rsi2",
        "ar_vol_panic_short",
        "ar_exness_hmr_split",
        "cagr",
        "max_dd",
        "sharpe",
        "dsr_psr",
        "monte_carlo",
        "lev_margin_so",
        "ea_tester"
      ],
      keywords: "mt5 parity partial close open execution sl hits 2018 exness multi timeframe m30 h1 h2 h4 d1 w1 internet lab original long short all-regime all_regime_swarm multi-engine suite pyramid pyramid_turbo free-roll house money rocket fractal dip coil super-cycle session compound dip to breakout ustec regime router er chop adx rvp eng-a2 eng-a3 eng-b1 eng-c1 eng-c3 eng-c2 eng-e1 failed breakout trap fade crash waterfall v-bottom capitulation reclaim judas raid session impulse chandelier trail keltner chop ema360 mean reversion rsi2 grind sniper vol breakout asymmetric panic short meta-ea shadow hmr 1:50 1:100 order splitter mql5",
      target: { view: "factory", selector: "#mt5-internet-lab-panel" }
    },
    {
      id: "exness-trade-planner-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "คำนวณ Lot Exness",
      location: "Quant Factory > #exness-trade-planner-panel",
      what: "เครื่องคำนวณขนาด Lot ที่ถูกต้องสำหรับ XAUUSD, BTCUSD, Forex และดัชนี US บน Exness ตามเงินทุนจริง เปอร์เซ็นต์ความเสี่ยงต่อไม้ และระยะ Stop Loss พร้อมประเมิน Margin ที่ต้องใช้",
      howItWorks: "ใช้ Contract Size จริงของแต่ละสัญลักษณ์และ Leverage แปลงจากงบความเสี่ยงดอลลาร์ (Equity x Risk%) และระยะ SL ให้เป็นขนาด Lot ที่แม่นยำ",
      inputsOutputs: "Input: เงินทุน, Risk%, สัญลักษณ์, ราคาเข้า/SL และ Leverage | Output: Lot แนะนำ, ความเสี่ยงเป็น USD และ Margin ที่ใช้",
      when: "ใช้ทุกครั้งก่อนเปิดออเดอร์มือหรือตั้งค่า Lot คงที่ในบอท เพื่อกันการออกไม้ใหญ่เกินตัว",
      example: "1) ใส่ Equity = 1,000 USD, Risk = 1.0% (10 USD), XAUUSD, SL = 5.0 USD\n2) ระบบคำนวณ Lot = 0.02 เพื่อให้หากโดน SL จะเสียประมาณ 10 USD พอดี\n3) ลองจำลองแพ้ติดกัน 5 ไม้ เพื่อเช็กว่าเงินทุนยังเหลือเกิน 95%",
      readout: "มือใหม่และสายคุมความเสี่ยงไม่ควรเกิน 0.5% ถึง 1.5% ต่อไม้ และอย่าออก Lot ตามความมั่นใจ",
      keyTerms: ["lot_contract", "lev_margin_so", "acct_types", "expectancy"],
      keywords: "lot calculator exness position sizing stop loss margin risk xauusd btcusd",
      target: { view: "factory", selector: "#exness-trade-planner-panel" }
    },
    {
      id: "broker-planner-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "คำนวณ DCA & ETF",
      location: "Quant Factory > #broker-planner-panel",
      what: "แปลงน้ำหนักกลยุทธ์ที่เลือกเป็นแผนการซื้อจริงรายเดือนหรือรายงวดสำหรับโบรกเกอร์หุ้นและ ETF (Dime, Webull, IBKR, InnovestX) คำนวณเงินและจำนวนหุ้นย่อยพร้อมค่าเงิน THB/USD",
      howItWorks: "ดึงน้ำหนักล่าสุดจากโมเดล คูณด้วยงบลงทุนรอบนี้ หักประมาณการค่าธรรมเนียมและอัตราแลกเปลี่ยน USD/THB แล้วแปลงเป็นใบรายการซื้อทีละ Ticker",
      inputsOutputs: "Input: กลยุทธ์ที่เลือก, งบเงินบาทหรือดอลลาร์ และโปรไฟล์โบรกเกอร์ | Output: จำนวน USD และจำนวนหุ้นที่ต้องกดซื้อจริง",
      when: "ใช้ทุกวันเงินเดือนออกเมื่อต้องการกดซื้อหุ้นตามน้ำหนักล่าสุดของกลยุทธ์",
      example: "1) เลือกกลยุทธ์ Omni Meta หรือ Apex ETF-Only 1.0x\n2) ใส่งบลงทุนรอบนี้ 20,000 บาท (~580 USD)\n3) อ่านตารางรายการซื้อ เช่น SPY, GLD, SHY กี่ USD แล้วกดซื้อตามได้ทันที",
      readout: "ถ้าเศษเงินน้อยกว่าขั้นต่ำค่าคอมมิชชัน ให้สะสมเป็นเงินสดไว้ซื้อตัวที่น้ำหนักขาดมากที่สุดในรอบถัดไป",
      keyTerms: ["dca_fire", "fx_thai_tax", "rebal_netting"],
      keywords: "dca etf broker planner dime webull ibkr ซื้อหุ้นรายเดือน",
      target: { view: "factory", selector: "#broker-planner-panel" }
    },
    {
      id: "rebalance-tracker-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "ปรับพอร์ต & DD Brake (Profit-Skimming / HWM)",
      location: "Quant Factory > #rebalance-tracker-panel",
      what: "ติดตามรอบการ Rebalance พร้อมระบบ Equity-Curve Circuit Breaker (ลดความเสี่ยงครึ่งหนึ่งเมื่อกราฟพอร์ตหลุดค่าเฉลี่ยเคลื่อนที่) และจำลองการรินกำไรส่วนเกินออกพักในสินทรัพย์ปลอดภัย (Profit-Sweep / HWM Ledger)",
      howItWorks: "เทียบ Equity Curve กับ SMA ของตัวเองแบบ Causal และทุกครั้งที่ทำจุดสูงสุดใหม่ครบเกณฑ์ที่ตั้งจะแยกกำไรบางส่วนไปเก็บในสินทรัพย์ปลอดภัยอย่าง SHY หรือ S&P 500",
      inputsOutputs: "Input: กฎ SMA De-risking และสัดส่วนรินกำไร (%) | Output: กราฟเทียบปล่อยทบต้นกับมีเบรก/รินกำไร และยอดเงินพักปลอดภัยสะสม",
      when: "ใช้ป้องกันบอทหรือพอร์ตทบต้นที่มักเสียกำไรสะสมทั้งหมดเมื่อเจอไซด์เวย์ยาวหรือ Drawdown ใหญ่",
      example: "1) ตั้งกฎรินกำไร 25% ออกพักทุกครั้งที่พอร์ตโตทำ New High ครบ +10%\n2) เปิด Rule-based De-risking ลด Risk Multiplier เหลือ 0.5x เมื่อ Equity < SMA\n3) เทียบกราฟ MaxDD และเงินที่ล็อกได้จริงกับแบบปล่อยทบต้นไร้เบรก",
      readout: "การรินกำไรออกช่วยลดความเสี่ยงล้มละลายรอบเดียวของสายทบต้นได้ชัดเจนแม้กำไรสูงสุดตอนตลาดกระทิงอาจต่ำลงเล็กน้อย",
      keyTerms: ["ec_breaker", "profit_skim", "rebal_netting", "cusum_decay", "max_dd"],
      keywords: "rebalance dd brake circuit breaker profit skimming high water mark hwm shy",
      target: { view: "factory", selector: "#rebalance-tracker-panel" }
    },
    {
      id: "kelly-compounder-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "Apex Kelly Compounder",
      location: "Quant Factory > #kelly-compounder-panel",
      what: "โมเดลเร่งการเติบโตของพอร์ตหุ้น/ETF แบบทบต้นด้วย Fractional Kelly Criterion คัดสินทรัพย์คุณภาพและโมเมนตัมแรงพร้อมคุม Leverage และ Drawdown (มีรุ่น 1.0x Cash/ETF-Only ไม่ใช้มาร์จิน)",
      howItWorks: "คำนวณอัตราส่วน Kelly จาก Edge และความผันผวนของสินทรัพย์แล้วปรับลดเป็น Fractional Kelly เพื่อให้เติบโตไวโดยไม่โดน Volatility Drag กินจนพัง",
      inputsOutputs: "Input: เลือกรุ่น 1.0x หรือรุ่นเร่งพอร์ต | Output: แผนน้ำหนักล่าสุด กราฟเปรียบเทียบ และสถิติ Sharpe/MaxDD",
      when: "ใช้ศึกษาความแตกต่างระหว่าง Full Kelly กับ Half/Quarter Kelly และดูแผนถือปัจจุบันของตระกูล Apex",
      example: "1) เทียบ Apex ETF-Only Compounder 1.0x (ไม่มี Leverage) กับรุ่นเร่งพอร์ตที่สูงกว่า\n2) ดูสัดส่วนหุ้นหรือ ETF ล่าสุดและระดับ Volatility ที่ใช้ปรับขนาดไม้\n3) เลือกถือระดับ 1/4 ถึง 1/2 Kelly แทน Full Kelly เพื่อความนิ่งทางใจ",
      readout: "Full Kelly ให้ผลตอบแทนทฤษฎีสูงสุดแต่ MaxDD ลึกมาก หากประมาณ Edge ผิดนิดเดียวพอร์ตจะแกว่งรุนแรง",
      keyTerms: ["kelly", "vol_drag", "sharpe", "cagr", "max_dd"],
      keywords: "apex kelly compounder 1.0x leverage etf-only fractional kelly",
      target: { view: "factory", selector: "#kelly-compounder-panel" }
    },
    {
      id: "velocity-surge-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "Velocity Surge (สแกนหุ้น/ETF พุ่งแรงรายวัน)",
      location: "Quant Factory > #velocity-surge-panel",
      what: "ระบบคัดกรองหุ้นสหรัฐและ ETF ที่กำลังเร่งความเร็วราคา (Momentum Burst / High Velocity) เพื่อเกาะจังหวะพุ่งแรงและสลับเข้าออกตามรอบถี่ขึ้นกว่าสายถือยาว",
      howItWorks: "จัดอันดับสินทรัพย์จากความเร่งโมเมนตัม ความชันราคาเหนือเส้นค่าเฉลี่ย และสภาพคล่อง แล้วจำลองการหมุนพอร์ตรายวัน/ระยะสั้น",
      inputsOutputs: "Input: เลือกกลุ่มหุ้น/ETF และดูอันดับโมเมนตัมสด | Output: รายชื่อตัวนำพร้อมคะแนนความเร่งและสถิติ Turnover",
      when: "เหมาะกับคนที่ต้องการสแกนตัวที่นำตลาดที่สุดในวันนี้และรับความเสี่ยงจากการหมุนพอร์ตบ่อยได้",
      example: "1) เปิดหน้า Velocity Surge ดูอันดับสูงสุดที่เพิ่งเร่งความเร็วทะลุกรอบ\n2) เช็ก Turnover และต้นทุน Spread/ค่าคอมก่อนหมุนพอร์ตจริง\n3) ตรวจข่าวพื้นฐานสั้นๆ เพื่อเลี่ยงการไล่ราคาที่ gap เปิดสูงผิดปกติ",
      readout: "กลยุทธ์สลับไวทำกำไรได้ดีในตลาดกระทิงมีเทรนด์ แต่จะโดนหลอกบ่อย (whipsaw) ในตลาดไซด์เวย์",
      keyTerms: ["residual_mom", "cost_drag", "mr_tsmom", "slippage"],
      keywords: "velocity surge รายวัน หุ้นพุ่งแรง momentum rotation daily screener",
      target: { view: "factory", selector: "#velocity-surge-panel" }
    },
    {
      id: "quant-vi-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "Quant VI งบการเงิน (SEC EDGAR Point-in-Time)",
      location: "Quant Factory > #quant-vi-panel",
      what: "คัดหุ้นสหรัฐ 73 บริษัทข้าม 11 กลุ่ม GICS ด้วยงบการเงินจริงจาก SEC EDGAR (10-K / 10-Q) โดยอิงวันที่ยื่นงบจริง (Point-in-Time) ป้องกัน Look-Ahead Bias 100% รองรับสูตร Magic Formula และ Quality Compounder",
      howItWorks: "อ่านข้อมูลบัญชี XBRL ตาม filing date จริง แล้วจัดอันดับด้วย ROIC, Free Cash Flow, หนี้สิน และ Earnings Yield เพื่อกรองบริษัทคุณภาพดีราคาสมเหตุผล",
      inputsOutputs: "Input: เลือกสูตร Quality Compounder หรือ Magic Formula และค้นหา Ticker | Output: ตารางอันดับพร้อมงบการเงินสำคัญ",
      when: "เหมาะสำหรับสายเน้นคุณค่าที่อยากกรองงบการเงินแบบเป็นระบบและหลีกเลี่ยงหุ้นปั่นพื้นฐานอ่อน",
      example: "1) เลือกโหมด Quality Compounder (เน้น ROIC/Margin สูง หนี้ต่ำ)\n2) เช็กการจัดอันดับแยกตามกลุ่มอุตสาหกรรมเพื่อกันพอร์ตกระจุกอยู่แต่ Tech\n3) ดูแนวโน้มงบ 3 ปีล่าสุดของอันดับ 1 ถึง 5 ก่อนทยอยสะสม",
      readout: "ROIC สูงต่อเนื่องคู่กับ Free Cash Flow เป็นบวกคือตัวกรองสำคัญที่ช่วยหลบกับดักหุ้นถูกแต่ธุรกิจเสื่อม (Value Trap)",
      keyTerms: ["sec_pit_roic", "look_ahead", "survivorship", "cagr"],
      keywords: "quant vi งบการเงิน sec edgar 10-k 10-q magic formula quality roic point in time",
      target: { view: "factory", selector: "#quant-vi-panel" }
    },
    {
      id: "global-rotation-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "Global + BTC Rotation",
      location: "Quant Factory > #global-rotation-panel",
      what: "ระบบหมุนพอร์ตข้ามสินทรัพย์ทั่วโลก (หุ้นสหรัฐ, หุ้นโลก, ทองคำ, พันธบัตร และ Bitcoin) โดยปรับน้ำหนักตามแนวโน้มและความผันผวน เพื่อให้เกาะรอบขาขึ้นของ BTC/ทองคำได้และหลบลงเงินสดยามตลาดพัง",
      howItWorks: "วัดโมเมนตัมสัมพัทธ์และ Absolute Trend ของแต่ละสินทรัพย์แล้วเกลี่ยน้ำหนักแบบ Volatility-Adjusted เพื่อกันไม่ให้ BTC ที่มี Vol สูงครอบงำความเสี่ยงทั้งพอร์ต",
      inputsOutputs: "Input: ดูการตั้งค่าและเทียบดัชนีอ้างอิง | Output: น้ำหนักสินทรัพย์ล่าสุด, กราฟเทียบถือ BTC เดี่ยว และ MaxDD",
      when: "ใช้เมื่อต้องการจัดพอร์ตกองเดียวที่กระจายทั้ง TradFi และ Crypto โดยไม่ต้องเฝ้าเดาจุดสูงสุดเอง",
      example: "1) ตรวจว่าสินทรัพย์ใดกำลังถือน้ำหนักอันดับ 1 ในรอบปัจจุบัน\n2) หาก BTC หลุดแนวโน้มขาลง ระบบจะถอยไปถือสินทรัพย์ปลอดภัยแทน\n3) เทียบ MaxDD กับการถือ BTC เพียวๆ เพื่อเห็นผลของการคุมความผันผวน",
      readout: "Bitcoin มีความผันผวนสูงกว่าหุ้นหลายเท่า ควรเช็กสัดส่วน Volatility Contribution ไม่ใช่ดูแค่เปอร์เซ็นต์เงิน",
      keyTerms: ["mr_tsmom", "inv_vol", "max_dd", "crisis_corr"],
      keywords: "global rotation btc bitcoin multi asset ทอง พันธบัตร",
      target: { view: "factory", selector: "#global-rotation-panel" }
    },
    {
      id: "clenow-adaptive-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "Clenow 11-Sector Adaptive",
      location: "Quant Factory > #clenow-adaptive-panel",
      what: "ประยุกต์สูตร Andreas Clenow (Momentum Regression ความชันคูณ R-squared ปรับด้วยความผันผวน) ข้ามหุ้นสหรัฐ 11 กลุ่ม GICS จำนวน 73 ตัว รวมหุ้นตกชั้นและ IPO ตามวันเข้าตลาดจริง",
      howItWorks: "คำนวณคะแนน Exponential Regression Slope x R^2 ให้คะแนนสูงกับหุ้นที่ไต่ขึ้นเรียบสม่ำเสมอ แล้วกระจายน้ำหนักด้วย Inverse-Volatility พร้อมตัวกรองตลาดรวม",
      inputsOutputs: "Input: เลือกกรอง Sector และจำลอง Stress Test | Output: รายชื่อหุ้นนำเทรนด์ น้ำหนักแนะนำ และสถิติย้อนหลัง",
      when: "ใช้คัดหุ้นรายตัวที่เป็นผู้นำเทรนด์เรียบสวยและคุมความเสี่ยงด้วย Inverse-Volatility",
      example: "1) กดเลือกกรองทีละ Sector เพื่อเช็กว่าอุตสาหกรรมใดกำลังนำตลาด\n2) คัดหุ้นที่มีค่า R^2 สูง (กราฟขึ้นนิ่งไม่กระโดดมั่ว)\n3) ลองกด Stress Test ดูผลกระทบเมื่อหุ้นตัวนำร่วงพร้อมกัน",
      readout: "ความชันสูงแต่ R^2 ต่ำมักมาจากข่าวกระชากวันเดียว ไม่ใช่เทรนด์คุณภาพตามหลัก Clenow",
      keyTerms: ["residual_mom", "inv_vol", "survivorship", "mr_tsmom"],
      keywords: "clenow 11-sec adaptive momentum gics regression r2 stocks",
      target: { view: "factory", selector: "#clenow-adaptive-panel" }
    },
    {
      id: "all-weather-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "All Weather (Classic vs Dynamic)",
      location: "Quant Factory > #all-weather-panel",
      what: "เปรียบเทียบพอร์ต All Weather ดั้งเดิมของ Ray Dalio (4 สภาวะเศรษฐกิจ) กับรุ่น Dynamic ที่ปรับน้ำหนักตามอัตราผลตอบแทนพันธบัตรและเทรนด์สินค้าโภคภัณฑ์เพื่อลดความเสียหายช่วงดอกเบี้ยพุ่ง",
      howItWorks: "จัดสมดุลความเสี่ยง (Risk Parity) ข้ามหุ้น บอนด์ ทอง และสินค้าโภคภัณฑ์ โดยรุ่น Dynamic เพิ่มตัวกรองแนวโน้มดอกเบี้ยเพื่อไม่ถือบอนด์ยาวค้างช่วงเงินเฟ้อพุ่ง",
      inputsOutputs: "Input: เลือกดู Classic เทียบ Dynamic | Output: สัดส่วนสินทรัพย์, กราฟเทียบช่วงปี 2022 และ Watchlist",
      when: "เหมาะกับคนเน้นรักษาเงินต้นและอยากให้พอร์ตแกว่งน้อยข้ามทุกวัฏจักรเศรษฐกิจ",
      example: "1) เปิดเทียบช่วงปี 2022 ที่ทั้งหุ้นและบอนด์ยาวร่วงพร้อมกัน\n2) ดูสัดส่วน GLD, DBC และพันธบัตรสั้นที่ช่วยพยุงพอร์ต\n3) นำน้ำหนักล่าสุดไปสร้างแผน DCA รายเดือนหรือ Rebalance รายไตรมาส",
      readout: "ข้อเสียของ Classic All Weather คือเปราะเมื่อเงินเฟ้อพุ่งเร็ว รุ่น Dynamic ออกแบบมาอุดจุดอ่อนนี้",
      keyTerms: ["erc_rp", "regime", "max_dd", "ulcer_index"],
      keywords: "all weather dalio dynamic classic bond inflation recession gld dbc",
      target: { view: "factory", selector: "#all-weather-panel" }
    },
    {
      id: "exness-nexus-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "Exness Nexus (รวมกลยุทธ์ CFD ไม่สัมพันธ์กัน)",
      location: "Quant Factory > #exness-nexus-panel",
      what: "รวบรวมกลยุทธ์ที่ออกแบบเฉพาะสินค้าที่มีบน Exness (XAUUSD, BTCUSD, FX, ดัชนีสหรัฐ, น้ำมัน) มาจับคู่กระจายความเสี่ยง เพื่อสร้าง Equity Curve ที่ราบเรียบกว่าถือสินทรัพย์เดียว",
      howItWorks: "ใช้การคำนวณความสัมพันธ์และน้ำหนักกระจายความเสี่ยงข้าม 5 กลุ่มสินค้าพร้อมตรวจ Margin รวมเผื่อกรณีตลาด Spike พร้อมกัน",
      inputsOutputs: "Input: เลือกโหมดน้ำหนักและงบทุน | Output: สัดส่วนแต่ละ Engine บน Exness และภาพความเสี่ยงรวม",
      when: "ใช้เมื่อคุณเทรดผ่าน Exness เป็นหลักและต้องการจัดพอร์ตหลายกลยุทธ์ในบัญชีเดียว",
      example: "1) ดูน้ำหนักแนะนำระหว่างทองคำ น้ำมัน คู่เงิน และบิตคอยน์\n2) ตรวจ Margin รวมกรณีทุกตัวโดน SL พร้อมกันหรือเกิด Spike 3 ถึง 5 ATR\n3) เชื่อมต่อไปคำนวณ Lot จริงที่เครื่องคำนวณ Lot Exness",
      readout: "ความสัมพันธ์ระหว่าง XAUUSD, BTC และ US Indices อาจพุ่งใกล้ +1.0 ตอนเกิดวิกฤตสภาพคล่อง ควรเผื่อ Free Margin เกิน 500%",
      keyTerms: ["crisis_corr", "lev_margin_so", "div_ratio_loo", "lot_contract"],
      keywords: "exness nexus cfd xauusd btcusd oil fx uncorrelated margin",
      target: { view: "factory", selector: "#exness-nexus-panel" }
    },
    {
      id: "omni-meta-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "Omni Meta (Flagship 5-in-1 All-Regime)",
      location: "Quant Factory > #omni-meta-panel",
      what: "กลยุทธ์เรือธงที่รวม 5 เครื่องยนต์ต่างแขนง (Growth/Vol + Macro/Credit + Inflation Canary + HMM/Trend + RSI-2/Kalman Satellite) ผ่าน Causal Expanding HRP, 4-Regime Compass และ Trade Netting",
      howItWorks: "คำนวณสภาวะตลาดสดเพื่อปรับน้ำหนัก 5 เครื่องยนต์ด้วย Expanding HRP (ไม่มองอนาคต) แล้วหักกลบฝั่งซื้อ/ขายที่ซ้ำกันด้วย Trade Netting เพื่อประหยัดค่าธรรมเนียม (~15%)",
      inputsOutputs: "Input: ดูสัญญาณเข็มทิศสดหรือกดเปิดเจาะลึก 5 แท็บเต็ม | Output: น้ำหนัก 5 เครื่องยนต์, CAGR, Sharpe, MaxDD, 4-Factor Alpha และ Governance",
      when: "ใช้เป็นแกนหลัก (Core Benchmark) ของพอร์ตเมื่อต้องการกลยุทธ์เดียวที่ดูแลครบทุกสภาวะตลาด",
      example: "1) อ่านการ์ดเข็มทิศ 4 สภาวะสดเพื่อดูว่ากำลังอยู่โหมดไหน (เช่น Inflation/Rate Shock)\n2) เช็กน้ำหนัก 5 เครื่องยนต์และเปอร์เซ็นต์ Trade Netting\n3) กดเจาะลึก 5 แท็บเต็มตรวจ OOS, WFER และ Governance",
      readout: "จุดแข็งของ Omni Meta ไม่ใช่การชนะ QQQ ทุกปีกระทิง แต่คือการคุม Drawdown และรักษาความสม่ำเสมอข้ามทุกวิกฤต",
      keyTerms: ["hrp", "regime", "hmm_markov", "rebal_netting", "alpha_beta", "calmar", "wfa_wfe"],
      keywords: "omni meta flagship 5-in-1 all regime compass netting hrp",
      target: { view: "factory", selector: "#omni-meta-panel" }
    },
    {
      id: "hrp-builder-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "HRP Factory (จัดน้ำหนัก Hierarchical Risk Parity)",
      location: "Quant Factory > #hrp-builder-panel",
      what: "สร้างพอร์ตด้วยวิธี Hierarchical Risk Parity (Lopez de Prado) โดยจัดกลุ่มกลยุทธ์ที่คล้ายกันผ่าน Tree Clustering แล้วกระจายความเสี่ยง พร้อมเทียบ Crisis Correlation Matrix ช่วงปกติเทียบช่วง Drawdown ลึกสุด 5%",
      howItWorks: "แปลง Correlation Matrix เป็นระยะทาง จัดกลุ่มลำดับชั้น (Dendrogram) แล้วแบ่งน้ำหนักแบบ Recursive Bisection โดยไม่ต้องกลับเมทริกซ์ covariance",
      inputsOutputs: "Input: ติ๊กเลือกกลยุทธ์ที่อยากนำมารวมกัน | Output: น้ำหนัก HRP, ตาราง Crisis Correlation และกราฟพอร์ตผสม",
      when: "ใช้เมื่ออยากผสมกลยุทธ์หลายตัวโดยไม่ให้ตัวที่ Correlation สูงกันแย่งน้ำหนักพอร์ตไปเกินจริง",
      example: "1) ติ๊กเลือกกลยุทธ์ 4 ถึง 6 ตัวที่สนใจจะถือรวมกัน\n2) กดเปรียบเทียบ Correlation ช่วงปกติ vs ช่วง Tail 5%\n3) หากคู่ใดปกติไม่เกี่ยวกันแต่ตอนตลาดล่มพุ่งเป็น +0.85 ให้ HRP ลดน้ำหนักกลุ่มนั้นลงอัตโนมัติ",
      readout: "HRP มักให้ผล Out-of-Sample เสถียรกว่า Mean-Variance Optimization เพราะอ่อนไหวต่อ error การประมาณค่าน้อยกว่า",
      keyTerms: ["hrp", "crisis_corr", "div_ratio_loo", "erc_rp", "pca"],
      keywords: "hrp factory hierarchical risk parity crisis correlation clustering lopez de prado",
      target: { view: "factory", selector: "#hrp-builder-panel" }
    },
    {
      id: "alpha-regen-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "กู้คืน & แทนที่ Alpha (Alpha Recovery & Cadence)",
      location: "Quant Factory > #alpha-regen-panel",
      what: "เมื่อระบบตรวจพบว่ากลยุทธ์เริ่ม Alpha Decay จะช่วยค้นหาค่าพารามิเตอร์หรือกลยุทธ์ใหม่มาแทนที่ พร้อม Cadence Lab เปรียบเทียบผลของการปรับค่าซ้ำทุก 1 เดือน, 3 เดือน, 1 ปี, 3 ปี และ 5 ปี",
      howItWorks: "รันทดสอบ Walk-Forward ข้ามหลายรอบความถี่ (1M ถึง 5Y) และวัด Robustness กับ Overfitting ของแต่ละรอบเพื่อกันการไล่เปลี่ยนค่าตาม noise",
      inputsOutputs: "Input: เลือกกลยุทธ์และดูเปรียบเทียบ Cadence | Output: สถานะ Decay, สูตรทดแทนที่ดีสุด และคะแนน Robustness รายรอบ",
      when: "ใช้เมื่อกลยุทธ์ที่เคยดีเริ่มทำผลงานตกต่ำกว่าอดีตและอยากตัดสินใจบนข้อมูลจริงว่าควรปรับค่าหรือคงของเดิม",
      example: "1) เลือกกลยุทธ์ที่เริ่มแผ่วแล้วดูสถานะ Alpha Decay\n2) เทียบตาราง Cadence ระหว่าง Static กับปรับทุกไตรมาสหรือทุกปี\n3) สังเกตว่าบ่อยครั้งการเปลี่ยนถี่ทุกเดือนให้ IS สวยแต่ OOS แพ้รอบยาวเพราะ Overfit",
      readout: "อย่าเพิ่งเปลี่ยนพารามิเตอร์เพราะขาดทุน 1 ถึง 2 เดือน ให้รอจนหลักฐาน Decay ผ่านเกณฑ์สถิติและค่า PBO ต่ำก่อน",
      keyTerms: ["cusum_decay", "wf_cadence", "wfa_wfe", "pbo_cscv", "dsr_psr"],
      keywords: "alpha recovery regen decay cadence 1m 3m 1y 3y 5y walk forward overfit",
      target: { view: "factory", selector: "#alpha-regen-panel" }
    },
    {
      id: "strategy-blender-panel",
      category: "factory",
      groupLabel: "Quant Factory (15 เครื่องมือ)",
      title: "ผสม 2-5 กลยุทธ์ & FIRE / Sequence-of-Returns",
      location: "Quant Factory > #strategy-blender-panel",
      what: "ให้คุณจัดชุดกลยุทธ์เอง 2 ถึง 5 ตัว พร้อมปรับสัดส่วนน้ำหนัก เทียบสถิติพอร์ตผสมกับทุกดัชนีอ้างอิง และจำลองแผนเกษียณ FIRE ร่วมกับความเสี่ยงลำดับผลตอบแทน (Sequence-of-Returns)",
      howItWorks: "รวมอนุกรมผลตอบแทนรายวันของกลยุทธ์ที่เลือกตามสัดส่วนที่กำหนด คำนวณ Sharpe/CAGR/MaxDD/Ulcer รวม แล้วจำลองการถอนเงินหลังเกษียณในลำดับปีปกติและร้ายสุด",
      inputsOutputs: "Input: กลยุทธ์ 2-5 ตัว, สัดส่วน %, เงินตั้งต้น และรายจ่ายหลังเกษียณ | Output: ค่าวัดผลรวมเทียบ SPY/QQQ/GLD และกราฟอายุเงินเกษียณ",
      when: "ใช้เมื่อต้องการออกแบบพอร์ตเฉพาะตัวที่ผสมตัวทำกำไรกับตัวกันชน แล้วทดสอบว่าจะถือได้ยาวจริงไหม",
      example: "1) ผสม Apex ETF-Only 40% + Kalman Pairs 30% + All Weather Dynamic 30%\n2) ตรวจว่า MaxDD ลดลงและ Sharpe สูงกว่าถือตัวเดียวหรือไม่\n3) ใส่ทุน 10 ล้านบาทและถอนเดือนละ 33,000 บาท ทดสอบกรณีเจอตลาดหมีตั้งแต่วันแรกที่เกษียณ",
      readout: "พอร์ตที่ถือสบายใจและรอดใน Sequence-of-Returns แย่สุดมักสร้างความมั่งคั่งจริงได้มากกว่าพอร์ตที่กำไรสูงสุดแต่ขายหนีก่อน",
      keyTerms: ["dca_fire", "sequence_risk", "cagr", "ulcer_index", "crisis_corr"],
      keywords: "strategy blender ผสมกลยุทธ์ fire sequence of returns เกษียณ custom portfolio",
      target: { view: "factory", selector: "#strategy-blender-panel" }
    },

    // ===================== 19 LIVE COCKPIT SYSTEMS =====================
    {
      id: "cockpit-trade-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Execution & Risk (1-6)",
      title: "1. Trade Diff & Morning Brief",
      location: "Live Cockpit > #cockpit-trade-panel",
      what: "เทียบสินทรัพย์จริงใน My Portfolio (หรือทุนจำลอง) กับน้ำหนักเป้าหมายล่าสุดของกลยุทธ์ สร้างใบสั่งซื้อ/ขายส่วนต่าง (Buy/Sell Diff Ticket) คำนวณค่าธรรมเนียม คัดลอกเป็น CSV และส่งแจ้งเตือนเข้า Telegram/Discord",
      howItWorks: "ลบสัดส่วนถือครองจริงออกจากน้ำหนักเป้าหมายล่าสุด แล้วปัดเป็นจำนวนหุ้นและมูลค่าดอลลาร์พร้อมคัดคำสั่งเล็กน้อยที่ต่ำกว่าเกณฑ์เพื่อลด Turnover",
      inputsOutputs: "Input: กลยุทธ์เป้าหมายและพอร์ตที่ผูกไว้ | Output: รายการซื้อ/ขายส่วนต่าง, ประมาณค่าคอม และข้อความ Morning Brief",
      when: "ใช้ทุกเช้าก่อนตลาดเปิดหรือรอบ Rebalance เพื่อไม่เสียเวลาคำนวณด้วยมือ",
      example: "1) เลือก Target Model เช่น Omni Meta เชื่อมกับ My Portfolio\n2) อ่านใบสั่ง เช่น ขาย QQQ 1.2 หุ้น ซื้อ GLD 2.0 หุ้น ค่าธรรมเนียมประเมิน 1.4 USD\n3) กดคัดลอก CSV หรือส่งเข้า Telegram/Discord",
      readout: "หากส่วนต่างน้ำหนักต่ำกว่า 1% ถึง 2% ไม่จำเป็นต้องเทรดทุกวันเพื่อลดค่า Spread และภาษี",
      keyTerms: ["rebal_netting", "cost_drag", "slippage"],
      keywords: "system 1 trade diff morning brief execution ticket csv telegram discord",
      target: { view: "cockpit", selector: "#cockpit-trade-panel" }
    },
    {
      id: "cockpit-events-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Execution & Risk (1-6)",
      title: "2. Macro Guard (ปฏิทินข่าวแรง & เกราะป้องกันเหตุการณ์)",
      location: "Live Cockpit > #cockpit-events-panel",
      what: "ติดตามเหตุการณ์มหภาคที่สร้างแรงเหวี่ยงสูง เช่น FOMC, CPI, NFP, ประกาศงบยักษ์ใหญ่ และเตือนให้ชะลอการเปิดออเดอร์ใหม่หรือปรับขนาด Lot ชั่วคราวก่อนช่วงเวลาข่าวออก",
      howItWorks: "จัดระดับผลกระทบของข่าวเศรษฐกิจ (HIGH/MED) เทียบกับเวลาปัจจุบันเพื่อแสดงกรอบเวลาระวัง Spread ถ่างและ Slippage กระโดด",
      inputsOutputs: "Input: ดูตารางข่าวรอบสัปดาห์และการตั้งค่า Webhook | Output: ป้ายเตือนเหตุการณ์และหน้าต่างเวลาที่ควรหลบเทรด",
      when: "เปิดเช็กทุกต้นสัปดาห์และทุกเช้าก่อนปล่อยบอท MT5 หรือเทรดข่าว",
      example: "1) เห็นเตือน CPI สหรัฐคืนนี้ 20:30 น. (HIGH)\n2) ตั้งหยุดเปิดไม้ใหม่ของบอททองคำช่วง 19:30 ถึง 21:30 น.\n3) เปิด Webhook เพื่อให้แจ้งเตือนเข้ากลุ่ม Telegram ก่อนเวลาข่าว",
      readout: "Spread และ Slippage ช่วงข่าวแรงอาจพุ่ง 3 ถึง 10 เท่า ทำให้ SL หลุดราคาที่ตั้งไว้ได้",
      keyTerms: ["slippage", "cost_drag", "fred_macro"],
      keywords: "system 2 macro guard event risk cpi fomc nfp news filter ปฏิทินข่าว",
      target: { view: "cockpit", selector: "#cockpit-events-panel" }
    },
    {
      id: "cockpit-forward-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Execution & Risk (1-6)",
      title: "3. Forward-Test (Paper Trading & Drift Tracker)",
      location: "Live Cockpit > #cockpit-forward-panel",
      what: "บันทึกและติดตามผลการเดินหน้าแบบ Paper Trade หลังวันปิดวิจัย (Out-of-Time) เพื่อเทียบว่ากลยุทธ์หรือบอทยังทำผลงานใกล้เคียงกับ Backtest ในช่วงเวลาสดจริงหรือไม่",
      howItWorks: "ตรึงวันที่เริ่มติดตามแล้วเก็บผลตอบแทนจริงทีละวันเทียบกับช่วงคาดการณ์ (Backtest Distribution) เพื่อจับ Drift ตั้งแต่เนิ่นๆ",
      inputsOutputs: "Input: กลยุทธ์ที่กำลังติดตาม | Output: เส้นเดินหน้าสด เทียบกรอบคาดการณ์และสถานะ Drift",
      when: "ใช้ช่วง 1 ถึง 3 เดือนแรกหลังคัดกลยุทธ์หรือบอทใหม่ก่อนเพิ่มเงินทุนจริงเต็มจำนวน",
      example: "1) เริ่มติดตามหลังผ่าน Lab โดยยังลงแค่ Demo หรือทุน 10%\n2) เมื่อครบ 60 วันทำการและ Sharpe/MaxDD อยู่ในกรอบจึงค่อยเพิ่มทุนจริง\n3) หากหลุดกรอบล่างชัดเจนให้หยุดและส่งไปตรวจต่อใน Alpha Recovery",
      readout: "Forward-Test ช่วยกรองความเผลอ Look-Ahead และต้นทุนจริงที่ Backtest มักมองข้าม",
      keyTerms: ["is_oos", "ea_tester", "cusum_decay", "e_values"],
      keywords: "system 3 forward test paper trading live drift tracking",
      target: { view: "cockpit", selector: "#cockpit-forward-panel" }
    },
    {
      id: "cockpit-crisis-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Execution & Risk (1-6)",
      title: "4. Crisis Lab (จำลองวิกฤตประวัติศาสตร์)",
      location: "Live Cockpit > #cockpit-crisis-panel",
      what: "นำกลยุทธ์หรือพอร์ตไปทดสอบย้อนหลังเฉพาะช่วงวิกฤตหนักระดับโลก (GFC 2008, COVID Crash 2020, ดอกเบี้ยพุ่ง 2022, Yen Carry Unwind) แสดง Max Drawdown และเวลาฟื้นตัวเทียบ S&P 500",
      howItWorks: "ตัดเฉพาะหน้าต่างเวลาวิกฤตแต่ละแบบมาจำลองผลสะสมจริง แสดงให้เห็นว่ากลยุทธ์แพ้วิกฤตประเภทไหน (สภาพคล่อง, เงินเฟ้อ, หรือช็อกความผันผวน)",
      inputsOutputs: "Input: เลือกเหตุการณ์วิกฤตและกลยุทธ์ | Output: MaxDD ช่วงวิกฤต, Recovery Days และกราฟเทียบ SPY",
      when: "ใช้เช็กก่อนนำเงินก้อนใหญ่ลงพอร์ต เพื่อประเมินใจตัวเองยามตลาดถล่ม",
      example: "1) เลือกสถานการณ์ 2022 Inflation Shock และ COVID 2020\n2) เทียบว่า SPY ยุบไปกี่ % และกลยุทธ์เราหลบได้แค่ไหน\n3) หากตัวใดร่วง -40% และฟื้น 3 ปี ให้ลดน้ำหนักแล้วเติมตัวกันชน",
      readout: "กลยุทธ์ที่เพิ่งกำไรดีช่วงหลัง COVID อาจไม่เคยเจอวิกฤตเงินเฟ้อปี 2022 ควรตรวจให้ครบหลายแบบ",
      keyTerms: ["max_dd", "crisis_corr", "ulcer_index", "tail_risk"],
      keywords: "system 4 crisis lab replay 2008 covid 2022 stress test drawdown",
      target: { view: "cockpit", selector: "#cockpit-crisis-panel" }
    },
    {
      id: "cockpit-dsl-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Execution & Risk (1-6)",
      title: "5. Rule DSL (ทดลองเขียนกฎกลยุทธ์แบบไว)",
      location: "Live Cockpit > #cockpit-dsl-panel",
      what: "เครื่องมือสร้างและจำลองกฎการเทรดด้วยไวยากรณ์สั้นๆ (DSL) แบบไม่ต้องแก้โค้ด Backend เลือก Preset และปรับเงื่อนไขเทรนด์ RSI หรือ Vol Target เพื่อดูผลลัพธ์เบื้องต้นได้ทันที",
      howItWorks: "แปลงเงื่อนไข DSL เป็นสัญญาณ T+1 บนชุดข้อมูลประวัติศาสตร์ในระบบ แล้วคืนสถิติหลักให้เทียบไวๆ",
      inputsOutputs: "Input: Preset หรือกฎ DSL ของคุณ | Output: กราฟ Equity และตัวเลข Sharpe/CAGR/MaxDD เบื้องต้น",
      when: "ใช้เมื่ออยากทดสอบไอเดียเงื่อนไขใหม่จากบทความหรือคลิปสั้นๆ ให้เห็นภาพจริงในไม่กี่วินาที",
      example: "1) เลือก Preset Trend + Vol Filter\n2) แก้เส้นเฉลี่ยจาก 200 วันเป็น 150 วันแล้วรันเทียบ\n3) ลองขยับเป็น 145 และ 155 เพื่อตรวจว่าผลลัพธ์ยังใกล้เคียงกันหรือไม่ (กัน Overfit)",
      readout: "หากปรับตัวเลขพารามิเตอร์นิดเดียวแล้วกำไรพังครึ่งหนึ่ง แสดงว่ากฎนั้นเปราะบางเกินไป",
      keyTerms: ["mr_tsmom", "look_ahead", "dsr_psr", "is_oos"],
      keywords: "system 5 rule dsl strategy builder preset sandbox",
      target: { view: "cockpit", selector: "#cockpit-dsl-panel" }
    },
    {
      id: "cockpit-thai-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Execution & Risk (1-6)",
      title: "6. Thai Tax / FX (ภาษีเงินได้ต่างประเทศ & ความเสี่ยงค่าเงิน)",
      location: "Live Cockpit > #cockpit-thai-panel",
      what: "คำนวณผลตอบแทนสุทธิหลังหักอัตราแลกเปลี่ยน USD/THB ค่าโอนเงิน ค่าธรรมเนียมโบรกเกอร์ และการประมาณการภาษีเงินได้บุคคลธรรมดาสำหรับนักลงทุนไทยเมื่อนำกำไรกลับประเทศ",
      howItWorks: "รวมผลกระทบสองต่อคือ FX Drag จากส่วนต่างค่าเงินตอนเข้า/ออก และภาษีตามฐานภาษีส่วนบุคคลที่คุณระบุ เพื่อให้เห็นเงินบาทสุทธิที่เหลือจริง",
      inputsOutputs: "Input: กำไรที่โอนกลับ, ค่าเงินเข้า/ออก และฐานภาษี (%) | Output: ภาษีประเมิน, ผลกระทบ FX และกำไรสุทธิเป็น THB",
      when: "ใช้วางแผนกระแสเงินสดและเทียบความคุ้มค่าระหว่างถือ ETF สหรัฐ กับกองทุนรวมในไทย",
      example: "1) ใส่กำไรที่จะโอนกลับ 300,000 บาท ฐานภาษี 15%\n2) เทียบค่าเงินเข้า 35.0 กับออก 33.5 THB/USD\n3) อ่านผลตอบแทนสุทธิเป็นเงินบาทก่อนตัดสินใจโอนกลับก้อนเดียวหรือทยอยโอน",
      readout: "ค่าเงินบาทแข็งขึ้น 5% สามารถหักล้างกำไรหุ้นสหรัฐได้ทั้งปี ควรคิดผลตอบแทนเป็นเงินบาทควบคู่เสมอ",
      keyTerms: ["fx_thai_tax", "cagr", "cost_drag"],
      keywords: "system 6 thai tax fx usd thb ภาษีต่างประเทศ ค่าเงิน โบรกเกอร์ไทย",
      target: { view: "cockpit", selector: "#cockpit-thai-panel" }
    },
    {
      id: "cockpit-qf-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Quant Labs (7-11)",
      title: "7. QuantFinanceToGo Lab",
      location: "Live Cockpit > #cockpit-qf-panel",
      what: "แปลงแนวคิดเชิงปริมาณจากช่อง @quantfinancetogo เป็นเครื่องมือทดสอบสด เช่น ความลากจากความผันผวนของ Ito (Volatility Drag), Optimal Leverage, และสภาวะความสัมพันธ์หุ้นกับพันธบัตร",
      howItWorks: "นำผลตอบแทนจริงมาคำนวณเส้นโค้งการเติบโตทบต้นตามระดับ Leverage เพื่อหาจุดสูงสุดก่อน Variance Drag ฉุดกำไรลง รวมถึงเช็ก Stock-Bond Correlation",
      inputsOutputs: "Input: เลือกกลยุทธ์ที่ต้องการวิเคราะห์ Ito Drag | Output: Optimal Leverage และสถานะ Stock-Bond Corr",
      when: "ใช้ศึกษาว่าเหตุใด Leverage ที่สูงเกินไปจึงทำให้กำไรทบต้นลดลง และเมื่อไหร่ที่พันธบัตรช่วยป้องกันหุ้นไม่ได้",
      example: "1) เลือกกลยุทธ์ใน Ito Volatility Drag ดูจุดสูงสุดของกราฟ\n2) สังเกตว่าเลยจุดนั้นไปแม้ผลเฉลี่ยจะสูงแต่ CAGR จริงกลับลดลง\n3) ดูค่า Stock-Bond Corr ปัจจุบัน หากเป็นบวกให้ระวังบอนด์ยาวกันตกหุ้นได้น้อยลง",
      readout: "ความผันผวนสูงกินผลตอบแทนทบต้นตามครึ่งหนึ่งของ variance เสมอ ดังนั้นลด DD จึงสำคัญพอๆ กับเพิ่มกำไร",
      keyTerms: ["vol_drag", "kelly", "crisis_corr", "cagr"],
      keywords: "system 7 quantfinancetogo ito volatility drag leverage stock bond correlation",
      target: { view: "cockpit", selector: "#cockpit-qf-panel" }
    },
    {
      id: "cockpit-tb-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Quant Labs (7-11)",
      title: "8. Textbook Lab (AFML, RMT, Fractional Diff, CPPI)",
      location: "Live Cockpit > #cockpit-tb-panel",
      what: "รวมเครื่องมือคณิตศาสตร์จากตำรา Quant คลาสสิก ได้แก่ Random Matrix Theory (RMT Denoising), Meta-Labeling จาก AFML, Fractional Differentiation, Residual Momentum และเกราะเงินต้น CPPI Cushion",
      howItWorks: "แยกสัญญาณจริงออกจาก noise ด้วยทฤษฎี eigenvalue (RMT), ใช้โมเดลขั้นสองกรองความมั่นใจ (Meta-Labeling) และคำนวณพื้นเงินต้นแบบพลวัต (CPPI)",
      inputsOutputs: "Input: เลือกแท็บย่อยและปรับพารามิเตอร์พื้น/Multiplier | Output: ผลกรอง noise และน้ำหนักสินทรัพย์เสี่ยงปลอดภัย",
      when: "ใช้สำหรับงานวิจัยเชิงลึกเพื่อกรองสัญญาณรบกวนออกจากเมทริกซ์ความสัมพันธ์และจัดชั้นป้องกันเงินต้น",
      example: "1) เปิด RMT ดูว่ามีกี่ Eigenvalue ที่อยู่เหนือขอบ Marchenko-Pastur (สัญญาณจริง)\n2) ลอง CPPI ตั้งพื้น 85% ของยอดทุนสูงสุดเพื่อดูว่าลงสินทรัพย์เสี่ยงได้กี่ %\n3) ดู Residual Momentum เพื่อแยกฝีมือหุ้นออกจากแรงตลาด",
      readout: "คณิตศาสตร์ซับซ้อนมีประโยชน์เมื่อช่วยลด noise และความเสี่ยง แต่ไม่ควรทำให้โมเดลมีพารามิเตอร์เยอะเกินจำเป็น",
      keyTerms: ["rmt_rie", "cppi", "residual_mom", "pca"],
      keywords: "system 8 textbook lab afml rmt fractional diff cppi residual momentum",
      target: { view: "cockpit", selector: "#cockpit-tb-panel" }
    },
    {
      id: "cockpit-factor-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Quant Labs (7-11)",
      title: "9. Factor Lab (แยกองค์ประกอบ Alpha & Factor)",
      location: "Live Cockpit > #cockpit-factor-panel",
      what: "ผ่าตัดผลตอบแทนของกลยุทธ์เพื่อแยกให้เห็นว่ากำไรเกิดจาก Market Beta, Size, Value, Momentum, Quality หรือมาจาก Alpha แท้จริง พร้อมดูความเสถียรข้ามเวลา",
      howItWorks: "รันสมการถดถอยหลายปัจจัย (Multi-Factor Regression) เทียบกับพอร์ต Factor อ้างอิงเพื่อวัดค่า Beta, Alpha และ R-squared",
      inputsOutputs: "Input: เลือกกลยุทธ์และ Factor ที่ต้องการรวม | Output: ตาราง Beta/Alpha/R^2 และกราฟผลตอบแทนแยกส่วน",
      when: "ใช้ตรวจสอบว่าคุณไม่ได้จ่ายเวลาหรือความเสี่ยงซื้อแค่ Beta แฝงของตลาดหุ้นสหรัฐที่ซื้อ QQQ ตัวเดียวก็ได้",
      example: "1) เลือกกลยุทธ์ที่สนใจดูค่า Beta และ R^2\n2) หาก Beta = 1.15 และ Alpha ใกล้ศูนย์ แปลว่าแค่ถือดัชนีผสมมาร์จินเล็กน้อยก็ใกล้เคียงกัน\n3) มองหากลยุทธ์ Beta < 0.4 ที่ Alpha เป็นบวกเพื่อเสริมพอร์ตหลัก",
      readout: "Alpha ที่แท้จริงและ R-squared ต่ำคือวัตถุดิบที่มีค่าที่สุดเมื่อนำไปผสมกับพอร์ตหลัก",
      keyTerms: ["alpha_beta", "residual_mom", "pca", "sharpe"],
      keywords: "system 9 factor lab alpha beta value momentum quality r2",
      target: { view: "cockpit", selector: "#cockpit-factor-panel" }
    },
    {
      id: "cockpit-intraday-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Quant Labs (7-11)",
      title: "10. Intraday & Funding (โครงสร้างระหว่างวัน & Perpetual Funding)",
      location: "Live Cockpit > #cockpit-intraday-panel",
      what: "วิเคราะห์พฤติกรรมราคาระหว่างวันและอัตรา Funding Rate ของตลาด Perpetual Futures คริปโต (BTC/ETH) เพื่อจับภาวะร้อนแรงเกินไปของฝั่ง Long/Short และชั่วโมงความผันผวนสูง",
      howItWorks: "ดึงประวัติ Funding Rate และข้อมูลรายชั่วโมงมาคำนวณต้นทุนถือครองรายปีและตรวจโซน Squeeze / ชั่วโมงสภาพคล่องต่ำ",
      inputsOutputs: "Input: ดูกราฟ Funding และตารางสถิติรายชั่วโมง | Output: สัญญาณ Crowded Long/Short และต้นทุน Carry",
      when: "ใช้ก่อนเปิดสถานะ Futures/Crypto หรือเมื่อต้องการประเมินต้นทุนค่าถือข้ามคืน",
      example: "1) เช็ก Funding Rate หากพุ่ง > +0.05% ต่อ 8 ชม. แปลว่า Long แน่นตลาดเสี่ยงถูกบีบลง\n2) ตรวจชั่วโมงที่ Spread และความผันผวนเหมาะสมที่สุด\n3) คิดต้นทุน Funding รายปีเทียบกำไรเป้าหมายก่อนถือ Long ยาว",
      readout: "Funding ติดลบแรงมักเป็นสัญญาณ Short Crowded ขณะที่บวกสูงนานๆ มักเกิดแรงเทขายปรับสมดุล",
      keyTerms: ["funding_rate", "cost_drag", "tilt_toxic"],
      keywords: "system 10 intraday funding rate perpetual futures binance carry crypto",
      target: { view: "cockpit", selector: "#cockpit-intraday-panel" }
    },
    {
      id: "cockpit-digest-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Quant Labs (7-11)",
      title: "11. Survivorship Digest (เตือนอคติผู้รอดชีวิต)",
      location: "Live Cockpit > #cockpit-digest-panel",
      what: "ตรวจสอบและสรุปความเสี่ยงของ Survivorship Bias ในจักรวาลหุ้นที่นำมาทดสอบ โดยติดตามทั้งหุ้นผู้นำที่รอดและหุ้นที่ร่วงหนักหรือถอนตัว (Fallen/Delisted context)",
      howItWorks: "ประเมินส่วนต่างและ Haircut ที่ควรลดทอนจากผล Backtest หุ้นรายตัวเพื่อให้คาดหวังกำไรจริงได้อย่างซื่อสัตย์ไม่โลกสวย",
      inputsOutputs: "Input: ตรวจสอบกลุ่มหุ้นและสัดส่วนหุ้นตกชั้น | Output: ตัวเลขประมาณการ Bias และคำแนะนำ Haircut",
      when: "ใช้ตรวจสอบความซื่อสัตย์ของข้อมูลก่อนเชื่อผลตอบแทนระยะยาวของกลยุทธ์เลือกหุ้นรายตัว",
      example: "1) เทียบผล Backtest หุ้นรายตัวกับ ETF ตัวแทนทั้งกลุ่ม (SPY/Sector ETF)\n2) เช็กว่าหุ้น IPO ในชุดข้อมูลเริ่มใส่หลังวันเข้าตลาดจริงหรือไม่\n3) เผื่อ Haircut ผลตอบแทนคาดหวังลงเล็กน้อยเพื่อความปลอดภัย",
      readout: "กลยุทธ์เลือกหุ้นรายตัวย้อนหลัง 15 ปีมักดูดีเกินจริงหากลืมรวมบริษัทที่ล้มละลายไปแล้ว",
      keyTerms: ["survivorship", "look_ahead", "is_oos"],
      keywords: "system 11 survivorship bias digest fallen stocks delisted haircut",
      target: { view: "cockpit", selector: "#cockpit-digest-panel" }
    },
    {
      id: "cockpit-aidesk-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "12. AI Trading Desk & Deribit Options (2D/3D)",
      location: "Live Cockpit > #cockpit-aidesk-panel",
      what: "ห้องช่วยตัดสินใจที่รวมมุมมองเชิงปริมาณกับสัญญาณตลาดออปชันสดจาก Deribit สำหรับ BTCUSD และ ETHUSD ทั้ง ATM IV, 25-Delta Skew, Term Structure และ Max Pain พร้อมโหมด 2D และ 3D Surface",
      howItWorks: "ดึง Option Chain สดจาก Deribit คำนวณเส้น IV ตาม Strike และวันหมดอายุ แปลงความกลัว/เก็งกำไรเป็นตัวกรองความเสี่ยงให้ฝั่ง Crypto",
      inputsOutputs: "Input: เลือก BTC หรือ ETH และสลับโหมด 2D/3D Surface | Output: ATM IV, 25d Skew, Term Structure และจุด Max Pain",
      when: "ใช้เป็นตัวกรองความเสี่ยงก่อนเปิดเทรดหรือปรับ Lot สำหรับบอท Crypto โดยเฉพาะก่อนวันหมดอายุออปชัน",
      example: "1) ดู 25d Skew ของ BTC หาก Put แพงกว่า Call มากแปลว่าตลาดกลัวขาลง\n2) เช็ก Max Pain ก่อนวันศุกร์ใหญ่เพื่อระวังแรงดึงราคาช่วงสั้น\n3) หาก Term Structure พลิกเป็น Backwardation (IV ใกล้สูงกว่าไกล) ให้ลด Leverage",
      readout: "Inverted Term Structure มักเกิดในช่วงตลาดตื่นตระหนกหนัก ไม่ควรอัด Long Leverage",
      keyTerms: ["atm_iv_surface", "skew_term", "max_pain_vrp", "funding_rate"],
      keywords: "system 12 ai trading desk deribit options iv skew max pain term structure 3d surface btc eth",
      target: { view: "cockpit", selector: "#cockpit-aidesk-panel" }
    },
    {
      id: "cockpit-medsoopa-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "13. MedSoopa Quant Lab (Bayes, ES & Sizing)",
      location: "Live Cockpit > #cockpit-medsoopa-panel",
      what: "ชุดเครื่องมือวิเคราะห์สถิติเชิงความน่าจะเป็นที่ได้แนวคิดจากช่อง @med.soopa รวม Bayes Factor, Expected Shortfall (CVaR), การประเมินต้นทุนค่าธรรมเนียมสะสม และกรอบปรับขนาดไม้เมื่อความไม่แน่นอนสูง",
      howItWorks: "นำชุดผลตอบแทนจริงมาคำนวณหลักฐานแบบ Bayesian เทียบสมมติฐานมี Edge vs ไม่มี Edge และวัดขนาดความเสียหายเฉลี่ยในหางซ้ายสุด (CVaR)",
      inputsOutputs: "Input: กลยุทธ์และค่าคอมมิชชัน/Slippage | Output: Bayes Factor, VaR vs ES, Fee Drag และคำแนะนำ Sizing",
      when: "ใช้ยืนยันว่าความได้เปรียบมีความหมายเชิงความน่าจะเป็นพอหรือไม่ และขาดทุนเฉลี่ยในหางแย่สุดเป็นเท่าไหร่",
      example: "1) เช็ก Bayes Factor ว่าหนุนว่ากลยุทธ์มี Edge จริงหรือยังคลุมเครือ\n2) เทียบ ES 95% กับ VaR 95% เพื่อดูว่าหางอ้วนแค่ไหน\n3) ปรับสไลเดอร์ค่าคอมและ Slippage ดูจุดคุ้มทุนของกลยุทธ์",
      readout: "หาก VaR บอกขาดทุน -2% แต่ Expected Shortfall ลึกถึง -5% แปลว่าสินทรัพย์นี้มีหางอ้วนต้องเผื่อทุนสำรองเพิ่ม",
      keyTerms: ["stat_tests", "cvar_es", "var", "tail_risk", "cost_drag"],
      keywords: "system 13 medsoopa bayes factor expected shortfall cvar fee drag fat tail",
      target: { view: "cockpit", selector: "#cockpit-medsoopa-panel" }
    },
    {
      id: "cockpit-globalintel-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "14. Global Free Intel (ข่าวกรองมหภาคฟรีทั่วโลก)",
      location: "Live Cockpit > #cockpit-globalintel-panel",
      what: "ดึงและสังเคราะห์สัญญาณเศรษฐกิจมหภาคระดับโลกจากแหล่งฟรีไม่มีคีย์ (ดอกเบี้ย, สินเชื่อ, เงินเฟ้อ, ดอลลาร์, โภคภัณฑ์ และสัญญาณนำรายภูมิภาค) พร้อมคำแนะนำวางน้ำหนักข้ามกลุ่มสินทรัพย์",
      howItWorks: "รวบรวมข้อมูลเศรษฐกิจฟรีแล้วจัดคะแนนลมหนุน/ลมต้านให้แต่ละกลุ่มสินทรัพย์ (Equities, Gold, Bonds, Crypto, Cash)",
      inputsOutputs: "Input: รีเฟรชข้อมูลหรือดูแต่ละแท็บย่อย | Output: คะแนนสภาวะมหภาคและคำแนะนำกลุ่มสินทรัพย์",
      when: "เปิดเช็กสัปดาห์ละครั้งหรือวันที่มีตัวเลขเศรษฐกิจใหญ่เพื่อเข้าใจทิศทางลมหลักของตลาด",
      example: "1) อ่านสรุปกลุ่มสินทรัพย์ที่แนะนำเพิ่มหรือลดน้ำหนัก\n2) เช็กดัชนีสินเชื่อและสภาพคล่องว่ากำลังผ่อนคลายหรือตึงตัว\n3) ใช้ยืนยันคู่กับ Market Pulse ก่อนโยกสัดส่วนพอร์ตหลัก",
      readout: "ข้อมูลมหภาคเหมาะใช้วางกลยุทธ์ระดับสัปดาห์ถึงไตรมาส ไม่ควรใช้เข้าออกสั้นระดับนาที",
      keyTerms: ["fred_macro", "regime", "whale_13f_tic"],
      keywords: "system 14 global free intel macro liquidity guidance credit yields",
      target: { view: "cockpit", selector: "#cockpit-globalintel-panel" }
    },
    {
      id: "cockpit-whaleflow-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "15. Whale & Gov Flows (ตามรอยสถาบันและรัฐบาล)",
      location: "Live Cockpit > #cockpit-whaleflow-panel",
      what: "ติดตามการเปลี่ยนแปลงการถือครองของรายใหญ่ระดับสถาบันและภาครัฐ (13F, TIC พันธบัตรสหรัฐของต่างชาติ, งบดุลเฟด SOMA และกระแสเงินขนาดใหญ่) แสดงทั้งทิศทางซื้อ/ขายเพิ่มและสัดส่วน % เทียบของเดิม",
      howItWorks: "เทียบยอดถือครองงวดล่าสุดกับงวดก่อนหน้าจากรายงานเปิดเผยทางการแล้วคำนวณส่วนต่างมูลค่าและเปอร์เซ็นต์การเปลี่ยนแปลงรายตัว/รายสถาบัน",
      inputsOutputs: "Input: ตัวกรองประเภทสินทรัพย์หรือชื่อสถาบัน | Output: รายการซื้อเพิ่ม/ลดลงพร้อม % เปลี่ยนแปลง",
      when: "ใช้จับกระแสเงินใหญ่ระดับโครงสร้างว่าธนาคารกลางหรือกองทุนยักษ์กำลังทยอยสะสมหรือระบายสินทรัพย์ใด",
      example: "1) ตรวจว่าประเทศใดหรือกองทุนใหญ่เพิ่ม/ลดการถือพันธบัตรสหรัฐหรือหุ้นเทคโนโลยีไปกี่ %\n2) เช็กแนวโน้มงบดุล SOMA ว่ากำลังดูด (QT) หรืออัดสภาพคล่อง\n3) นำไปประกอบกับกราฟราคาเพื่อระวังกรณีราคาสวนทางเงินใหญ่",
      readout: "รายงาน 13F และ TIC มีความล่าช้า (Lag) หลายสัปดาห์ ใช้ดูแนวโน้มใหญ่ไม่ใช้เดาแท่งเทียนพรุ่งนี้",
      keyTerms: ["whale_13f_tic", "fred_macro", "sec_pit_roic"],
      keywords: "system 15 whale gov flows 13f tic soma institution สถาบัน รัฐบาล ซื้อขาย",
      target: { view: "cockpit", selector: "#cockpit-whaleflow-panel" }
    },
    {
      id: "cockpit-frontier-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "16. Frontier Quant Lab (สัญญาณสมัยใหม่ & 5 Free Feeds)",
      location: "Live Cockpit > #cockpit-frontier-panel",
      what: "ห้องทดลองรวมโมเดลเชิงปริมาณสมัยใหม่และ 5 ฟีดข้อมูลสดฟรี เช่น ตัวชี้วัดความปั่นป่วน (Turbulence Index Cross-Check), อัตราผลตอบแทนจริง และเมตริกประเมินความเสี่ยงที่ไวกว่า Volatility ดั้งเดิม",
      howItWorks: "คำนวณระยะทางทางสถิติ Mahalanobis และ cross-check ข้ามกลุ่มสินทรัพย์เพื่อเตือนความผิดปกติเชิงโครงสร้างล่วงหน้า",
      inputsOutputs: "Input: กดรีเฟรชฟีดสด | Output: กราฟและคะแนน Turbulence Cross-Check พร้อม 5 ฟีดฟรี",
      when: "ใช้ตรวจจับสัญญาณเตือนล่วงหน้าเมื่อโครงสร้างความสัมพันธ์ระหว่างสินทรัพย์เริ่มผิดปกติ",
      example: "1) ดู Turbulence Cross-Check หากพุ่งสูงผิดปกติแม้ดัชนีหุ้นยังไม่ร่วงแรง\n2) ใช้เป็นสัญญาณทบทวน SL และลด Exposure ส่วนเกิน\n3) เทียบต่อกับ System 19 เพื่อดู Wasserstein และ RMT Effective Rank",
      readout: "Turbulence พุ่งมักเกิดก่อนหรือต้นคลื่นของตลาดขายตื่นตระหนก",
      keyTerms: ["turbulence", "crisis_corr", "wasserstein", "rmt_rie"],
      keywords: "system 16 frontier quant lab turbulence index 5 free feeds",
      target: { view: "cockpit", selector: "#cockpit-frontier-panel" }
    },
    {
      id: "cockpit-quantleak-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "17. QuantLeak Desk (DIX/GEX, VPIN, Rough Vol & PBO)",
      location: "Live Cockpit > #cockpit-quantleak-panel",
      what: "ถอดบทเรียนและฟีดฟรีจากแนวคิด quantleak.zip ทั้งดัชนี Dark Pool (DIX), Gamma Exposure (GEX), กลยุทธ์ BXM/PUT, ตัววัดพิษกระแสคำสั่ง (VPIN), Rough Volatility และ PBO",
      howItWorks: "เชื่อมข้อมูลตำแหน่งดีลเลอร์ออปชันและกระแสคำสั่งซื้อขายมาประเมินว่าตลาดอยู่ในโหมดดูดซับแรงกระแทก (GEX+) หรือเร่งแรงเหวี่ยง (GEX-)",
      inputsOutputs: "Input: กดรีเฟรชหรือสลับแท็บย่อย | Output: ค่า DIX, GEX, VPIN, Rough Vol และ PBO",
      when: "ใช้ประเมินโครงสร้างฝั่ง Market Maker ในตลาดหุ้นสหรัฐว่ากำลังพยุงราคาหรือจะเร่งแรงขาย",
      example: "1) เช็ก GEX หากเป็นบวกสูงตลาดมักแกว่งแคบ\n2) หาก GEX พลิกเป็นลบและ VPIN พุ่งสูง ให้ระวังเหวี่ยงสองทางและลด Leverage\n3) ดู DIX ประกอบว่าเงิน Dark Pool แอบรับของช่วงหุ้นลงหรือไม่",
      readout: "หมายเหตุ: บนเซิร์ฟเวอร์ Vercel สหรัฐ (iad1) ฟีดคริปโต 5 นาทีบางแห่งอาจถูกบล็อกภูมิภาค ระบบจะใช้แคชล่าสุดแสดงแทนอัตโนมัติ",
      keyTerms: ["dix_gex", "vpin", "garch_rough", "pbo_cscv"],
      keywords: "system 17 quantleak dix gex bxm put vpin rough vol pbo dark pool gamma",
      target: { view: "cockpit", selector: "#cockpit-quantleak-panel" }
    },
    {
      id: "cockpit-mt5audit-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "18. MT5 Excel Analyzer (ครบทั้ง 7 แท็บ ตั้งแต่ MC ถึง Alpha Recovery)",
      location: "Live Cockpit > #cockpit-mt5audit-panel",
      what: "อัปโหลดไฟล์รายงาน Excel (.xlsx) หรือ CSV จาก MT5 Strategy Tester (รองรับไฟล์เดี่ยว พอร์ต 2 ถึง 10 ไฟล์ หรือโหลดตัวอย่างเดโม) แก้สูตรคำนวณพอร์ตทบต้น (Compounding) ให้ถูกต้องไม่ให้ MaxDD เกิน 100% หรือจับผิด Martingale ปลอม",
      howItWorks: "แยกไม้เทรดทั้งหมดมาคำนวณผลตอบแทนเป็น % Equity (COMPOUND_PCT_RETURN), แยก Equity Compounding จาก Martingale ด้วย lot_bal_corr และ mean_loss_step, รวมหลายบอทแบบ Day-Aligned ERC Risk-Parity และรัน Walk-Forward Cadence Lab เพื่อกัน Overfit",
      inputsOutputs: "Input: ไฟล์ .xlsx / .csv (1 ถึง 10 ไฟล์) หรือปุ่มตัวอย่างเดโม | Output: เกรดรวม, 48 ค่าวัดผล, กราฟ MC, รายงานรวมพอร์ต, และคำตัดสิน Tab 7 + โค้ด MQL5",
      when: "ใช้ทุกครั้งที่ได้ผลเทสบอท MT5 ใหม่ เพื่อตัดสินใจอย่างมีหลักฐานว่าจะเอาไปรันเงินจริง ปรับพารามิเตอร์ หรือทิ้งบอทตัวนั้น",
      example: "1) โหลดตัวอย่าง MT5 หรือลากไฟล์ .xlsx ของคุณมาวาง\n2) เปิดแท็บ 3 ตรวจ MC P95 MaxDD และ Stop-Out บนสมการทบต้นจริง (0% ถึง 100%)\n3) หากมีหลายบอทเปิดแท็บ 6 ดู Crisis Corr และ Exness Min Margin Level ตอนโดน SL พร้อมกัน\n4) เปิดแท็บ 7 ดูคำตัดสิน KEEP_STATIC vs ADOPT_WF_RECOVERY (จะแนะนำเปลี่ยนค่าบ่อยก็ต่อเมื่อผ่านครบ 5 ด่านกัน Overfit)",
      readout: "ถ้า CSCV PBO > 50% และ Boot P ที่ชนะ Static < 55% ไม่ควรปรับค่ารายเดือน เพราะกำลังไล่จูนสัญญาณรบกวน",
      subtabs: [
        { name: "แท็บ 1: Equity, Drawdown & Monthly", desc: "กราฟเงินทุน เส้นใต้น้ำ Drawdown และตารางผลตอบแทนรายเดือน/รายปี" },
        { name: "แท็บ 2: Distribution, Session & L/S", desc: "Histogram แจกแจงไม้ ผลงานแยกชั่วโมงเทรดและเทียบฝั่ง BUY กับ SELL" },
        { name: "แท็บ 3: Monte Carlo & Ruin", desc: "จำลอง 2,000 เส้นทางแบบ Compounding % Return พร้อม Stop-Out/NBP [0%, 100%]" },
        { name: "แท็บ 4: Rolling Decay & Stress", desc: "จับความเสื่อมตามเวลา เทียบ IS/OOS และทดสอบต้นทุน Double-Cost 2x" },
        { name: "แท็บ 5: Full 48 Metrics & Ledger", desc: "ตารางคะแนนสถาบันครบ 48 ค่าวัดผล (PSR/DSR/Kelly/SQN/Cost Drag) และไม้เทรดล่าสุด" },
        { name: "แท็บ 6: Multi-Asset & Correlation", desc: "รวม 2-10 บอทด้วย ERC Risk-Parity, Normal/Crisis Corr, DR, LOO Sharpe และ Min Margin" },
        { name: "แท็บ 7: Alpha Recovery & WF Cadence", desc: "CUSUM Decay, E-Values, BOCPD, Forensics, 8 Single/7 Multi Overlays, 7 Cadences (Static-5Y), CSCV PBO, 5-Pillar Robustness 0-100 + โค้ด MQL5" }
      ],
      keyTerms: ["martingale_comp", "monte_carlo", "cost_drag", "pbo_cscv", "e_values", "bocpd", "wf_cadence", "erc_rp", "tilt_toxic", "ea_tester"],
      keywords: "system 18 mt5 excel analyzer xlsx backtest monte carlo ruin martingale compounding multi-asset tab 7 alpha recovery walk forward cadence cscv pbo e-value bocpd mql5",
      target: { view: "cockpit", selector: "#cockpit-mt5audit-panel" }
    },
    {
      id: "cockpit-sys19-panel",
      category: "cockpit",
      groupLabel: "Cockpit · Live Intelligence (12-19)",
      title: "19. Global Signal & Statistical Frontier Desk",
      location: "Live Cockpit > #cockpit-sys19-panel",
      what: "ผสาน 8 ฟีดข้อมูลสดฟรีไร้คีย์เข้ากับ 5 เอนจินคณิตศาสตร์ขั้นสูง (Pure Python stdlib) เพื่อมองความคาดหวังจากตลาดเดิมพันเงินจริง ตลาดสินเชื่อสหรัฐ และตรวจจับการเปลี่ยนระบอบตลาดด้วยสถิติทน Outlier",
      howItWorks: "ดึงสัญญาณจาก Polymarket/Kalshi, FRED Credit, US Treasury, FINRA Reg SHO, DefiLlama, Hyperliquid และ Mempool แล้วส่งเข้าคำนวณ E-Values, Log-Space BOCPD, Diebold-Yilmaz GFEVD Spillover, Wasserstein-1 Distance และ RMT + Optimal RIE",
      inputsOutputs: "Input: กดรีเฟรชหรือสลับแท็บย่อยฟีด/คณิตศาสตร์ | Output: อัตราต่อรองมหภาค, TCI Spillover %, ระยะ Wasserstein, Effective Rank และสถานะ Break",
      when: "ใช้มองภาพความคาดหวังของตลาดเงินจริง (Prediction Markets) และตรวจจับการเปลี่ยนระบอบตลาดด้วยสถิติชั้นสูง",
      example: "1) เช็ก Polymarket/Kalshi ดูโอกาสลดดอกเบี้ยเฟดหรือเศรษฐกิจถดถอย\n2) ดู FRED HY OAS และ Sahm Rule ว่ายืนยันสัญญาณเดียวกันไหม\n3) เปิดดู TCI Spillover (เช่น 51.8%) และระยะ Wasserstein เทียบสภาวะ Chop\n4) ดู RMT Effective Rank เพื่อรู้จำนวนแกนกระจายความเสี่ยงจริง",
      readout: "ใช้ Prediction Market เทียบกับตลาดหนี้ FRED เสมอ หากเดิมพันพุ่งแต่วอลุ่มสินเชื่อยังนิ่ง ให้รอดูความขัดแย้งก่อนปรับพอร์ตใหญ่",
      subtabs: [
        { name: "8 ฟีดสดฟรีไร้คีย์", desc: "Polymarket (กรองกีฬาออก), Kalshi v2, FRED 8 ซีรีส์ (HY OAS, STLFSI4, Sahm ฯลฯ), US Treasury, FINRA Reg SHO, DefiLlama, Hyperliquid 235 Perps, Mempool.space" },
        { name: "5 เอนจินคณิตศาสตร์", desc: "Anytime-Valid E-Values, Outlier-Robust Log-Space BOCPD, Diebold-Yilmaz GFEVD Spillover, 1D Wasserstein-1 Distance, Marchenko-Pastur RMT + BBP Optimal RIE" }
      ],
      keyTerms: ["pred_finra", "fred_macro", "funding_rate", "e_values", "bocpd", "spillover_tci", "wasserstein", "rmt_rie"],
      keywords: "system 19 global frontier polymarket kalshi fred finra reg sho defillama hyperliquid mempool e-value bocpd spillover wasserstein rmt",
      target: { view: "cockpit", selector: "#cockpit-sys19-panel" }
    }
  ];

  const CATEGORY_LABELS = {
    all: "ทั้งหมด (45)",
    playbooks: "สูตรใช้งาน 5 เส้นทาง",
    main: "10 หน้าหลัก",
    factory: "16 โรงงานพอร์ต",
    cockpit: "19 Live Cockpit",
    glossary: "คำศัพท์ทั้งหมด (128)"
  };

  const ACADEMY_PANEL_GUIDES = {
    "ac-metrics-panel": {
      summary: "หน้านี้ฉายภาพสุขภาพของกลยุทธ์ที่เลือกครบทั้ง 30 ค่าวัดผลระดับสถาบัน เทียบค่ากลางของกลยุทธ์ที่ผ่านเกณฑ์ (PASS Med) และชี้ 3 อันดับแรกในคลังของแต่ละค่า",
      howToRead: [
        "เลือกกลยุทธ์จากช่อง X-Ray มุมขวาบน เพื่อเปลี่ยนตัวเลขและแถบสีเกจ (เขียว = ดี, เหลือง = กลาง, แดง = ควรระวัง) ทั้ง 30 การ์ดพร้อมกัน",
        "ใช้ปุ่มกรอง 5 เสาหลัก (ผลตอบแทน / Drawdown / Tail Risk / Crisis & Alpha / Sizing & Stat) เพื่อดูเฉพาะมุมที่ต้องการ",
        "กดปุ่ม อ่านละเอียด → บนการ์ดใดก็ได้เพื่อเปิดคำอธิบายสูตร เกณฑ์ตัวเลข และตัวอย่างคำนวณในพจนานุกรม 128 คำศัพท์"
      ],
      example: "ลองเลือก Apex Cash Compounder 1.0x แล้วดูเทียบกับ SPY หรือกลยุทธ์สายอื่น สังเกตว่าตัวที่เก่งจริงไม่ได้เด่นแค่ Sharpe สูง แต่ต้องได้ PSR/DSR แน่น และ Downside Capture ต่ำกว่า Upside Capture ชัดเจน",
      terms: ["sharpe", "omega_ratio", "gain_to_pain", "martin_ratio", "smart_sharpe", "min_trl"]
    },
    "ac-quilt-panel": {
      summary: "ตารางผลตอบแทนรายปี (Periodic Table) เรียงจากผู้ชนะอันดับ 1 ลงไปล่างสุดในแต่ละปีตั้งแต่ 2012 ถึง 2026 เพื่อให้เห็นด้วยตาเปล่าว่าไม่มีสินทรัพย์ใดชนะทุกปีตลอดไป",
      howToRead: [
        "แต่ละคอลัมน์คือ 1 ปีปฏิทิน กล่องบนสุดคือสินทรัพย์ที่ให้ผลตอบแทนดีที่สุดของปีนั้น กล่องล่างสุดคือแย่ที่สุด",
        "ตารางสรุปด้านล่างเทียบ CAGR, Vol, Sharpe และอันดับเฉลี่ยของแต่ละสินทรัพย์ข้ามทุกปี"
      ],
      example: "ปีที่หุ้นสหรัฐหรือ BTC ร่วงหนัก มักมีทองคำหรือพันธบัตรสั้นขึ้นมาอยู่อันดับบนแทน หากถือสินทรัพย์เดียวที่เป็นแชมป์ปีที่แล้วแบบ 100% มีโอกาสสูงที่จะติดดอยในรอบสลับผู้นำถัดไป",
      terms: ["asset_quilt_phases", "cagr", "regime"]
    },
    "ac-dd-panel": {
      summary: "แสดงกฎความไม่สมมาตรทางคณิตศาสตร์ของ Drawdown ที่ทำให้การขาดทุนหนักฟื้นตัวยากกว่าที่คิด พร้อมเครื่องคิดเลขจำลองระยะเวลาคืนทุนเมื่อเติมเงิน DCA",
      howToRead: [
        "กราฟด้านซ้ายแสดงเส้นโค้งว่าติดลบ X% ต้องทำกำไรกลับกี่ % จึงจะเท่าทุน (เช่น -20% ต้อง +25%, -50% ต้อง +100%, -80% ต้อง +400%)",
        "กล่องด้านขวาให้ใส่ Drawdown %, CAGR ที่คาดหวัง และเงินเติมรายเดือน เพื่อเทียบเวลาฟื้นตัวแบบไม่เติมเงินกับแบบเติม DCA"
      ],
      example: "พอร์ตติดลบ -50% หากหวังผลตอบแทนเฉลี่ยปีละ 12% แบบไม่เติมเงินเพิ่มจะต้องใช้เวลานานถึง ~6.1 ปีกว่าจะกลับเท่าทุนเดิม แต่การคุม MaxDD ให้ไม่เกิน -15% ถึง -20% จะฟื้นได้เร็วกว่ามาก",
      terms: ["max_dd", "underwater_days", "ulcer_index", "vol_drag"]
    },
    "ac-rp-panel": {
      summary: "พิสูจน์ว่าสัดส่วนเงินทุน (%) ไม่เท่ากับสัดส่วนความเสี่ยงจริง (%) เพราะสินทรัพย์ที่ผันผวนสูงอย่างหุ้นจะครอบงำการแกว่งของพอร์ต 60/40 ไปเกิน 85%",
      howToRead: [
        "ตารางและกราฟแท่งเทียบคู่ระหว่าง Capital Weight (เงินที่ลง) กับ Risk Contribution (ส่วนแบ่งความผันผวนจริง) บน SPY, EFA, GLD, IEF",
        "ใช้สไลเดอร์ด้านขวาปรับน้ำหนักรวม 4 สินทรัพย์แล้วกดคำนวณสด เพื่อดูว่าพอร์ตของคุณกระจุกความเสี่ยงอยู่ตัวไหน"
      ],
      example: "หากตั้ง SPY 60% / EFA 20% / GLD 10% / IEF 10% จะเห็นว่าหุ้น (SPY+EFA) ดึงความเสี่ยงไปเกือบทั้งหมด แต่เมื่อขยับสัดส่วนแบบ Risk Parity (ลดหุ้น เพิ่มพันธบัตรและทอง) ทุกตัวจะแบ่งความเสี่ยงใกล้เคียงกันมากขึ้น",
      terms: ["erc_rp", "inv_vol", "hrp", "crisis_corr"]
    },
    "ac-graphical-panel": {
      summary: "แผนภาพคัดกรองแบบกราฟิก (ถอดแบบ Quantpedia /charts/risk) แสดงการกระจายตัวของ Sharpe Ratio และอัตราผ่านเกณฑ์แยกตาม 9 แขนงกลยุทธ์",
      howToRead: [
        "กราฟซ้าย: จุดสีเขียวคือกลยุทธ์ PASS สีแดงคือ FAIL สามารถคลิกที่จุดเพื่อเปิดหน้า Tear-Sheet ได้ทันที",
        "กราฟขวา: เทียบ Pass Rate % และ CAGR เฉลี่ยของแต่ละแขนงเพื่อดูว่าสายไหนมีโอกาสอยู่รอดสูงสุด"
      ],
      example: "ถ้าแขนงหนึ่งมี Pass Rate ต่ำกว่า 20% ให้ระวังเป็นพิเศษและตรวจ DSR ก่อนหยิบมาใช้ ส่วนแขนงที่มีกลุ่มจุดเขียวเกาะกันแน่นมักมีเหตุผลทางเศรษฐศาสตร์รองรับแข็งแรงกว่า",
      terms: ["sharpe", "dsr_psr", "survivorship"]
    },
    "ac-lifecycle-panel": {
      summary: "สรุปวงจรการวิจัย Quant 7 ขั้นตอนของ AlphaVault ตั้งแต่ข้อมูลดิบจนถึงระบบเตือน Decay สด พร้อมตารางผลงานสินทรัพย์แยกตาม 4 สภาวะตลาด (Bull / Correction / Recovery / Bear)",
      howToRead: [
        "อ่านแผนภาพ 7 กล่องจากซ้ายไปขวา: ข้อมูล Point-in-Time -> ส่งคำสั่ง T+1 -> หักต้นทุนจริง -> ผ่าน 5 เกณฑ์ -> DSR & Monte Carlo -> ประกอบพอร์ต HRP/Kelly -> เฝ้าระวังสด CUSUM/BOCPD",
        "ดูป้าย Current Phase มุมขวาบน แล้วเทียบกับตารางด้านล่างว่าสินทรัพย์ใดมักแข็งแกร่งสุดในสภาวะตลาดปัจจุบัน"
      ],
      example: "ถ้าปัจจุบันตลาดอยู่ช่วง Correction หรือ Bear สินทรัพย์ป้องกันอย่างพันธบัตรสั้น SHY และทองคำมักทำผลงานเด่นกว่าหุ้นเติบโตสูง จึงใช้ประกอบการตั้งน้ำหนักรับมือได้",
      terms: ["look_ahead", "asset_quilt_phases", "regime", "cusum_decay", "bocpd"]
    },
    "ac-ef-panel": {
      summary: "จำลองเมฆพอร์ตสุ่มแบบ Markowitz บน 6 สินทรัพย์จริง (SPY, QQQ, EFA, GLD, TLT, BTCUSD) เพื่อเห็นจุดความเสี่ยงต่ำสุด (Min-Variance), จุดคุ้มค่าสุด (Max-Sharpe Tangency) และเส้น CAL",
      howToRead: [
        "แกน X คือความผันผวนต่อปี (Vol %) แกน Y คือผลตอบแทนคาดหวัง (Return %) จุดที่อยู่ซ้ายบนคือพอร์ตที่คุ้มความเสี่ยงที่สุด",
        "เส้นตรง CAL (Capital Allocation Line) คือการผสมพอร์ต Max-Sharpe กับเงินสด/พันธบัตรสั้นเพื่อเลือกระดับความเสี่ยงที่ต้องการ"
      ],
      example: "ตารางน้ำหนักด้านขวาแสดงสัดส่วน Max-Sharpe ในอดีต แต่เนื่องจากวิธี Markowitz อ่อนไหวต่อ error ของค่าเฉลี่ย ควรใช้เทียบกับ HRP และ Inverse-Vol ก่อนนำไปถือจริง",
      terms: ["efficient_frontier_cal", "sharpe", "hrp", "erc_rp"]
    },
    "ac-markov-panel": {
      summary: "คำนวณเมทริกซ์ความน่าจะเป็นในการเปลี่ยนสภาวะตลาด (4x4 Transition Matrix) จากข้อมูล SPY จริง 2012-2026 พร้อมอายุเฉลี่ยของแต่ละสภาวะและสมดุลระยะยาว (Stationary π*)",
      howToRead: [
        "อ่านจากแถว (สภาวะเดือนนี้) ไปยังคอลัมน์ (โอกาสที่จะเปลี่ยนเป็นสภาวะไหนในเดือนหน้า) โดยผลรวมแต่ละแถวเท่ากับ 100%",
        "ตัวเลขในแนวทแยงสูงแสดงว่าสภาวะนั้นมักลากยาวต่อเนื่อง และค่า π* (Stationary) บอกสัดส่วนเวลาที่ตลาดใช้ในแต่ละสภาวะระยะยาว"
      ],
      example: "หากเดือนนี้ตลาดอยู่โหมด Bear/Stress และช่องแนวทแยงบอกว่าโอกาสอยู่ต่อสูง ~70% ไม่ควรรีบอัด Leverage ช้อนทันที ให้รอสัญญาณเปลี่ยนสภาวะเป็น Recovery ก่อน",
      terms: ["hmm_markov", "regime"]
    },
    "ac-garch-panel": {
      summary: "พิสูจน์ว่าความผันผวนจับตัวเป็นกลุ่มเป็นคลื่น (Volatility Clustering) ด้วยโมเดล GARCH(1,1) และตรวจว่าตลาดกำลังเป็นเทรนด์หรือชอบกลับกรอบด้วย Lo-MacKinlay Variance Ratio",
      howToRead: [
        "กราฟซ้ายเทียบเส้น GARCH Forecast Vol กับความผันผวนจริง 20 วัน (RV20) โดยค่า alpha + beta (Persistence) ใกล้ 1.0 แปลว่าแรงเหวี่ยงค้างอยู่นาน (Half-Life ยาว)",
        "ตารางขวาแสดง Variance Ratio (VR): ถ้า VR > 1 ตลาดมีแรงเทรนด์ต่อเนื่อง ถ้า VR ≈ 1 เดินสุ่ม ถ้า VR < 1 ชอบเด้งกลับกรอบ"
      ],
      example: "หลังวันที่ตลาดหุ้นดิ่ง -4% ค่า GARCH Vol จะดีดขึ้นทันทีแม้ผ่านไปหลายวันแล้ว ระบบจัดการความเสี่ยงจึงลดขนาดไม้ลงอัตโนมัติแทนที่จะรอให้โดนคลื่นลูกที่สองซ้ำ",
      terms: ["garch_rough", "variance_ratio", "mr_tsmom"]
    },
    "ac-pca-panel": {
      summary: "ใช้ Eigenvalue Decomposition (PCA) แกะดูว่า ETF ทั้ง 10 ตัวที่ถืออยู่ แท้จริงแล้วซ่อนขาความเสี่ยงอิสระ (Effective Number of Bets: ENB) เหลือเพียงกี่ตัว",
      howToRead: [
        "กราฟแท่งแสดง % ความแปรปรวนที่แต่ละแกน (PC1, PC2...) อธิบายได้ ยิ่งแท่ง PC1 สูงและ Absorption Ratio (PC1+PC2) สูง แปลว่าสินทรัพย์เกือบทั้งหมดขึ้นลงตามปัจจัยเดียวกัน",
        "ตาราง Loadings ด้านขวาบอกว่าสินทรัพย์ใดผูกติดกับแกน PC1 หรือ PC2 มากที่สุด"
      ],
      example: "แม้จะแบ่งถือหุ้น 6 ตัวและ ETF ดัชนี 4 ตัว แต่ถ้า PC1 อธิบายถึง 65% และ ENB เหลือแค่ 2.5 ขา เวลามีวิกฤตดอกเบี้ยหรือเศรษฐกิจถดถอยเกือบทั้งพอร์ตจะร่วงพร้อมกัน",
      terms: ["pca", "enb_absorption", "rmt_rie", "crisis_corr"]
    },
    "ac-vrp-panel": {
      summary: "ด้านซ้ายเทียบความกลัวที่ตลาดคาด (VIX) กับความผันผวนจริง 20 วันของ SPY เพื่อวัดเบี้ยความเสี่ยง (VRP) ด้านขวาเป็นสนามทดลอง Black-Scholes & 5 Greeks แบบคำนวณสด",
      howToRead: [
        "VRP = VIX - RV20 เมื่อเป็นบวกแปลว่าคนยอมจ่ายเบี้ยประกันออปชันแพงกว่าความเหวี่ยงจริง (เกิดบ่อยในตลาดปกติ) เมื่อติดลบแรงแปลว่าตลาดเกิดเหตุเหวี่ยงจริงรุนแรงกว่าที่คาดไว้",
        "ในกล่องขวา ปรับ Spot (S), Strike (K), DTE (วันหมดอายุ), IV (%) และเลือก CALL/PUT เพื่อดูราคาออปชันและ Greeks ทั้ง 5 ตัว (Delta, Gamma, Vega, Theta, Rho)"
      ],
      example: "ลองเปลี่ยน DTE จาก 45 วันเป็น 7 วัน จะเห็น Theta (ค่าเสื่อมเวลาต่อวัน) และ Gamma พุ่งสูงมาก ส่วนการเพิ่ม IV จาก 20% เป็น 40% จะดันราคา Option แพงขึ้นตามค่า Vega",
      terms: ["max_pain_vrp", "black_scholes_parity", "option_greeks", "atm_iv_surface"]
    },
    "ac-dca-panel": {
      summary: "พิสูจน์ด้วยข้อมูลจริงตั้งแต่ 2008 ถึง 2026 ว่าการลงเงินก้อนเดียวทันที (Lump Sum) เทียบกับทยอยลง 12 เดือน (DCA) แบบไหนชนะบ่อยกว่าและแบบไหนลดความเสียหายกรณีโชคร้ายสุดได้ดีกว่า",
      howToRead: [
        "ตารางซ้ายแสดง Win Rate (%) ที่ Lump Sum ชนะ DCA และค่า P5 Crash Reduction (DCA ช่วยลดการขาดทุนกรณีเริ่มลงทุนก่อนตลาดร่วงหนักได้กี่ %)",
        "กราฟขวาเทียบการกระจายตัวผลตอบแทน 12 เดือนระหว่างสองวิธี"
      ],
      example: "โดยเฉลี่ยทางสถิติ Lump Sum มักชนะราว 65% ถึง 70% ของรอบ เพราะตลาดหุ้นระยะยาวมีแนวโน้มขึ้น แต่ DCA ช่วยลดความเสี่ยงติดดอยและช่วยให้นักลงทุนที่รับใจสั่นไม่ไหวเริ่มลงมือได้จริง",
      terms: ["dca_fire", "sequence_risk", "cagr"]
    }
  };

  window.AV_SYSTEM_GUIDE = {
    playbooks: PLAYBOOKS,
    systems: SYSTEMS,
    categories: CATEGORY_LABELS,
    academyPanels: ACADEMY_PANEL_GUIDES
  };

  function getGlossary() {
    return window.AV_QUANT_GLOSSARY || { groups: [], terms: [] };
  }

  function getTermById(id) {
    return getGlossary().terms.find((t) => t.id === id) || null;
  }

  function getSystemById(id) {
    return SYSTEMS.find((s) => s.id === id) || null;
  }

  function esc(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatLines(text) {
    return esc(text).replace(/\n/g, "<br>");
  }

  function detectCurrentSystemId() {
    const activeTab = document.querySelector(".nav-tab.active");
    const view = activeTab ? activeTab.dataset.view : "stock";
    if (view === "cockpit") {
      if (typeof window._avGetActiveCockpitSel === "function") {
        const sel = window._avGetActiveCockpitSel();
        if (sel) {
          const clean = String(sel).replace(/^#/, "");
          if (getSystemById(clean)) return clean;
        }
      }
      const activePill = document.querySelector(".cockpit-jump-pill.active[data-cjump]");
      if (activePill) {
        const clean = (activePill.dataset.cjump || "").replace(/^#/, "");
        if (getSystemById(clean)) return clean;
      }
      return "cockpit-trade-panel";
    }
    if (view === "factory") {
      const panels = SYSTEMS.filter((s) => s.category === "factory");
      let bestId = "view-factory";
      let bestDist = Infinity;
      for (const s of panels) {
        const el = document.querySelector(s.target.selector);
        if (!el) continue;
        const rect = el.getBoundingClientRect();
        if (rect.height === 0) continue;
        const dist = Math.abs(rect.top - 110);
        if (rect.bottom > 80 && dist < bestDist) {
          bestDist = dist;
          bestId = s.id;
        }
      }
      return bestId;
    }
    return `view-${view}`;
  }

  function jumpToSystemTarget(target) {
    if (!target || !target.view) return;
    closeSystemGuide();
    const tab = document.querySelector(`.nav-tab[data-view="${target.view}"]`);
    if (tab && !tab.classList.contains("active")) {
      tab.click();
    }
    const sel = target.selector || "";
    if (!sel || sel === `#view-${target.view}`) {
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    if (target.view === "cockpit") {
      const doJump = () => {
        if (typeof window._avJumpToCockpitPanel === "function") {
          window._avJumpToCockpitPanel(sel);
        } else {
          document.querySelector(sel)?.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      };
      setTimeout(doJump, 120);
      // Gentle settle re-scroll after async Live Cockpit panels expand
      const startY = window.scrollY;
      setTimeout(() => {
        const el = document.querySelector(sel);
        if (!el) return;
        const r = el.getBoundingClientRect();
        const userMovedAway = Math.abs(window.scrollY - startY) < 20 && r.top > 260;
        if (r.top > 220 || r.top < -80 || userMovedAway) {
          doJump();
        }
      }, 650);
      return;
    }
    if (target.view === "factory") {
      setTimeout(() => {
        const pill = document.querySelector(`.factory-jump-pill[data-jump="${sel}"]`);
        if (pill) pill.click();
        else document.querySelector(sel)?.scrollIntoView({ behavior: "smooth", block: "start" });
      }, 120);
      return;
    }
    setTimeout(() => {
      document.querySelector(sel)?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, 120);
  }

  function shortTermLabel(termObj) {
    if (!termObj) return "";
    const idx = termObj.term.indexOf(" (");
    return idx > 0 ? termObj.term.slice(0, idx) : termObj.term;
  }

  function renderTermButtons(termIds, contextId) {
    if (!Array.isArray(termIds) || !termIds.length) return "";
    const chips = termIds
      .map((tid) => {
        const t = getTermById(tid);
        if (!t) return "";
        return `<button type="button" class="sg-term-chip" data-sg-term="${esc(tid)}" data-sg-from="${esc(contextId || "")}">${esc(shortTermLabel(t))}</button>`;
      })
      .filter(Boolean)
      .join("");
    if (!chips) return "";
    return (
      `<div class="sg-block">` +
      `<div class="sg-section-label">คำศัพท์สำคัญ (กดอ่านความหมายทันที)</div>` +
      `<div class="sg-term-row">${chips}</div>` +
      `</div>`
    );
  }

  function renderSubtabsBlock(subtabs) {
    if (!Array.isArray(subtabs) || !subtabs.length) return "";
    const items = subtabs
      .map(
        (st) =>
          `<div class="sg-subtab-item">` +
          `<div class="sg-subtab-name">${esc(st.name)}</div>` +
          `<div class="sg-subtab-desc">${esc(st.desc)}</div>` +
          `</div>`
      )
      .join("");
    return (
      `<div class="sg-block">` +
      `<div class="sg-section-label">โครงสร้างแท็บย่อย / โมดูลภายใน</div>` +
      `<div class="sg-subtabs-list">${items}</div>` +
      `</div>`
    );
  }

  function renderPlaybooksHtml(mode) {
    return (
      '<div class="sg-playbook-grid">' +
      PLAYBOOKS.map((pb) => {
        const stepsHtml = pb.steps
          .map(
            (st, idx) =>
              `<li class="sg-pb-step">` +
              `<div class="sg-pb-step-head">` +
              `<span class="sg-pb-num">${idx + 1}</span>` +
              `<button type="button" class="sg-pb-link" data-sg-jump='${esc(JSON.stringify(st.target))}'>${esc(st.label)} →</button>` +
              `</div>` +
              `<p class="sg-pb-detail">${esc(st.detail)}</p>` +
              `</li>`
          )
          .join("");
        return (
          `<article class="sg-playbook-card" data-sg-mode="${esc(mode)}">` +
          `<h4 class="sg-pb-title">${esc(pb.title)}</h4>` +
          `<p class="sg-pb-meta">${esc(pb.audience)}</p>` +
          `<p class="sg-pb-goal"><strong>เป้าหมาย:</strong> ${esc(pb.goal)}</p>` +
          `<ol class="sg-playbook-steps">${stepsHtml}</ol>` +
          `</article>`
        );
      }).join("") +
      "</div>"
    );
  }

  function renderSystemCardHtml(sys, opts) {
    const compact = opts && opts.compact;
    const highlighted = opts && opts.highlighted;
    const cls = "sg-card" + (highlighted ? " is-current" : "");
    const targetJson = esc(JSON.stringify(sys.target));
    if (compact) {
      return (
        `<article class="${cls}">` +
        `<div class="sg-meta-row">` +
        `<span class="sg-group-tag">${esc(sys.groupLabel)}</span>` +
        `<span class="sg-loc-text">${esc(sys.location)}</span>` +
        `</div>` +
        `<h4 class="sg-card-title">${esc(sys.title)}</h4>` +
        `<p class="sg-body-text">${esc(sys.what.split("\n")[0])}</p>` +
        renderTermButtons((sys.keyTerms || []).slice(0, 4), sys.id) +
        `<div class="sg-card-actions">` +
        `<button type="button" class="btn btn-outline btn-xs" data-sg-open="${esc(sys.id)}">อ่านละเอียดเต็ม</button>` +
        `<button type="button" class="btn btn-primary btn-xs" data-sg-jump='${targetJson}'>เปิดระบบนี้ →</button>` +
        `</div>` +
        `</article>`
      );
    }
    return (
      `<article class="${cls}" id="sg-item-${esc(sys.id)}">` +
      `<div class="sg-meta-row">` +
      `<span class="sg-group-tag">${esc(highlighted ? "ระบบที่คุณกำลังดูอยู่" : sys.groupLabel)}</span>` +
      `<span class="sg-loc-text">${esc(sys.location)}</span>` +
      `</div>` +
      `<h4 class="sg-card-title">${esc(sys.title)}</h4>` +
      `<div class="sg-block">` +
      `<div class="sg-section-label">ไว้ทำอะไร</div>` +
      `<p class="sg-body-text">${formatLines(sys.what)}</p>` +
      `</div>` +
      (sys.howItWorks
        ? `<div class="sg-block"><div class="sg-section-label">เบื้องหลังการทำงาน / คำนวณอย่างไร</div><p class="sg-body-text">${esc(sys.howItWorks)}</p></div>`
        : "") +
      (sys.inputsOutputs
        ? `<div class="sg-block sg-io-row"><div class="sg-section-label">ข้อมูลเข้า / ผลลัพธ์ (Input / Output)</div><p class="sg-body-text">${esc(sys.inputsOutputs)}</p></div>`
        : "") +
      renderSubtabsBlock(sys.subtabs) +
      `<div class="sg-block">` +
      `<div class="sg-section-label">เหมาะกับใคร / เปิดเมื่อไหร่</div>` +
      `<p class="sg-body-text">${esc(sys.when)}</p>` +
      `</div>` +
      `<div class="sg-example-box">` +
      `<div class="sg-section-label">ตัวอย่างการใช้งานจริงทีละขั้น</div>` +
      `<p class="sg-example-text">${formatLines(sys.example)}</p>` +
      `</div>` +
      `<div class="sg-block sg-readout-row">` +
      `<div class="sg-section-label">วิธีอ่านผล &amp; ข้อควรระวัง</div>` +
      `<p class="sg-body-text">${esc(sys.readout)}</p>` +
      `</div>` +
      renderTermButtons(sys.keyTerms, sys.id) +
      `<div class="sg-card-actions">` +
      `<button type="button" class="btn btn-primary btn-xs" data-sg-jump='${targetJson}'>เปิดระบบนี้ →</button>` +
      `</div>` +
      `</article>`
    );
  }

  function groupLabelForId(gid) {
    const g = getGlossary().groups.find((x) => x.id === gid);
    return g ? g.label : gid;
  }

  function renderGlossaryCardHtml(term, opts) {
    const highlighted = opts && opts.highlighted;
    const prefix = (opts && opts.idPrefix) || "sg-term-";
    const cls = "sg-card sg-gloss-card" + (highlighted ? " is-current" : "");
    const links = (term.usedIn || [])
      .map((sid) => {
        const s = getSystemById(sid);
        if (!s) return "";
        const shortName = s.title.split(" (")[0];
        return `<button type="button" class="sg-term-chip" data-sg-open="${esc(sid)}">${esc(shortName)} →</button>`;
      })
      .filter(Boolean)
      .join("");
    return (
      `<article class="${cls}" id="${esc(prefix + term.id)}">` +
      `<div class="sg-meta-row">` +
      `<span class="sg-group-tag">${esc(highlighted ? "คำศัพท์ที่เลือก" : groupLabelForId(term.group))}</span>` +
      `</div>` +
      `<h4 class="sg-card-title">${esc(term.term)}</h4>` +
      `<div class="sg-block">` +
      `<div class="sg-section-label">แปลแบบภาษาคน</div>` +
      `<p class="sg-body-text">${esc(term.plain)}</p>` +
      `</div>` +
      `<div class="sg-block">` +
      `<div class="sg-section-label">กลไก / วิธีคิดละเอียด</div>` +
      `<p class="sg-body-text">${esc(term.detail)}</p>` +
      `</div>` +
      `<div class="sg-gloss-bench">` +
      `<div class="sg-section-label">เกณฑ์ตัวเลข (ดี vs ระวัง)</div>` +
      `<p class="sg-body-text">${esc(term.benchmark)}</p>` +
      `</div>` +
      `<div class="sg-example-box">` +
      `<div class="sg-section-label">ตัวอย่างตัวเลขจริง</div>` +
      `<p class="sg-example-text">${esc(term.example)}</p>` +
      `</div>` +
      (links
        ? `<div class="sg-block"><div class="sg-section-label">ใช้จริงในระบบ</div><div class="sg-term-row">${links}</div></div>`
        : "") +
      `</article>`
    );
  }

  function renderGlossGroupStrip(container, activeGroup, scope) {
    if (!container) return;
    const gl = getGlossary();
    const attr = scope === "academy" ? "data-ac-gloss-group" : "data-sg-gloss-group";
    const total = gl.terms.length;
    const btns = [{ id: "all", label: `ทั้งหมด (${total})` }].concat(gl.groups);
    container.innerHTML = btns
      .map(
        (g) =>
          `<button type="button" class="sg-gloss-pill${activeGroup === g.id ? " active" : ""}" ${attr}="${esc(g.id)}">${esc(g.label)}</button>`
      )
      .join("");
  }

  function filterSystems(cat, query) {
    const q = (query || "").trim().toLowerCase();
    return SYSTEMS.filter((s) => {
      if (cat && cat !== "all" && cat !== "playbooks" && cat !== "glossary" && s.category !== cat) return false;
      if (!q) return true;
      const subText = Array.isArray(s.subtabs) ? s.subtabs.map((x) => `${x.name} ${x.desc}`).join(" ") : "";
      const hay = `${s.title} ${s.groupLabel} ${s.location} ${s.what} ${s.howItWorks || ""} ${s.inputsOutputs || ""} ${subText} ${s.when} ${s.example} ${s.readout} ${s.keywords}`.toLowerCase();
      return hay.includes(q);
    });
  }

  function filterTerms(group, query) {
    const q = (query || "").trim().toLowerCase();
    return getGlossary().terms.filter((t) => {
      if (group && group !== "all" && t.group !== group) return false;
      if (!q) return true;
      const hay = `${t.id} ${t.term} ${t.plain} ${t.detail} ${t.benchmark} ${t.example} ${t.keywords}`.toLowerCase();
      return hay.includes(q);
    });
  }

  let modalCat = "all";
  let modalQuery = "";
  let modalFocusId = "";
  let modalGlossGroup = "all";
  let modalFocusTermId = "";
  let modalReturnSysId = "";

  let acCat = "playbooks";
  let acQuery = "";
  let acGlossGroup = "all";
  let lastTriggerEl = null;

  function renderModal() {
    const currentBox = document.getElementById("sysguide-current-box");
    const backBar = document.getElementById("sysguide-back-bar");
    const glossStrip = document.getElementById("sysguide-gloss-groups");
    const listBox = document.getElementById("sysguide-list");
    const countEl = document.getElementById("sysguide-count");
    if (!listBox) return;

    const totalTerms = getGlossary().terms.length;

    document.querySelectorAll("#sysguide-cat-tabs .sg-cat-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.sgCat === modalCat);
    });

    if (glossStrip) {
      if (modalCat === "glossary") {
        glossStrip.classList.remove("hidden");
        renderGlossGroupStrip(glossStrip, modalGlossGroup, "modal");
      } else {
        glossStrip.classList.add("hidden");
        glossStrip.innerHTML = "";
      }
    }

    if (backBar) {
      if (modalCat === "glossary" && modalReturnSysId) {
        const rs = getSystemById(modalReturnSysId);
        if (rs) {
          backBar.classList.remove("hidden");
          backBar.innerHTML = `<button type="button" class="btn btn-outline btn-xs" data-sg-open="${esc(rs.id)}">← กลับไปดูระบบ: ${esc(rs.title.split(" (")[0])}</button>`;
        } else {
          backBar.classList.add("hidden");
          backBar.innerHTML = "";
        }
      } else {
        backBar.classList.add("hidden");
        backBar.innerHTML = "";
      }
    }

    const q = modalQuery.trim();

    if (modalCat === "glossary") {
      if (currentBox) {
        const ft = modalFocusTermId && !q ? getTermById(modalFocusTermId) : null;
        if (ft) {
          currentBox.classList.remove("hidden");
          currentBox.innerHTML = renderGlossaryCardHtml(ft, { highlighted: true, idPrefix: "sg-cur-term-" });
        } else {
          currentBox.classList.add("hidden");
          currentBox.innerHTML = "";
        }
      }
      const matchedTerms = filterTerms(modalGlossGroup, q);
      if (countEl) countEl.textContent = `${matchedTerms.length} / ${totalTerms} คำศัพท์`;
      if (!matchedTerms.length) {
        listBox.innerHTML = `<div class="sg-empty">ไม่พบคำศัพท์ที่ตรงกับ "${esc(q)}" ลองค้นเช่น Sharpe, DSR, PBO, Lot, BOCPD, Martingale</div>`;
        return;
      }
      const renderList = modalFocusTermId && !q
        ? matchedTerms.filter((t) => t.id !== modalFocusTermId)
        : matchedTerms;
      listBox.innerHTML = `<div class="sg-grid">${renderList.map((t) => renderGlossaryCardHtml(t, { idPrefix: "sg-term-" })).join("")}</div>`;
      return;
    }

    const curSys = modalFocusId ? getSystemById(modalFocusId) : null;
    if (currentBox) {
      if (curSys && !q && modalCat !== "playbooks") {
        currentBox.classList.remove("hidden");
        currentBox.innerHTML = renderSystemCardHtml(curSys, { highlighted: true });
      } else {
        currentBox.classList.add("hidden");
        currentBox.innerHTML = "";
      }
    }

    if (modalCat === "playbooks" && !q) {
      listBox.innerHTML = renderPlaybooksHtml("modal");
      if (countEl) countEl.textContent = `${PLAYBOOKS.length} เส้นทางใช้งานจริง`;
      return;
    }

    const effectiveCat = modalCat === "playbooks" && q ? "all" : modalCat;
    const filteredSys = filterSystems(effectiveCat, q);
    const filteredTerms = q ? filterTerms("all", q) : [];

    if (countEl) {
      countEl.textContent = q
        ? `${filteredSys.length} ระบบ · ${filteredTerms.length} คำศัพท์`
        : `${filteredSys.length} / ${SYSTEMS.length} ระบบ`;
    }

    if (!filteredSys.length && !filteredTerms.length) {
      listBox.innerHTML = `<div class="sg-empty">ไม่พบระบบหรือคำศัพท์ที่ตรงกับ "${esc(q)}" ลองค้นเช่น MT5, ETF, Polymarket, Overfit, Lot หรือ ภาษี</div>`;
      return;
    }

    let html = "";
    const sysItems = curSys && !q && effectiveCat !== "playbooks"
      ? filteredSys.filter((s) => s.id !== curSys.id)
      : filteredSys;
    if (sysItems.length) {
      if (q) {
        html += `<div class="sg-divider-head">ระบบที่ตรงกับคำค้น (${sysItems.length})</div>`;
      }
      html += `<div class="sg-grid">${sysItems.map((s) => renderSystemCardHtml(s, { compact: false })).join("")}</div>`;
    }
    if (q && filteredTerms.length) {
      html += `<div class="sg-divider-head">คำศัพท์ที่ตรงกับคำค้น (${filteredTerms.length})</div>`;
      html += `<div class="sg-grid">${filteredTerms.map((t) => renderGlossaryCardHtml(t, { idPrefix: "sg-s-term-" })).join("")}</div>`;
    }
    listBox.innerHTML = html;
  }

  function renderAcademyPanel() {
    const body = document.getElementById("ac-sysguide-body");
    const countEl = document.getElementById("ac-sysguide-count");
    const glossStrip = document.getElementById("ac-sysguide-gloss-groups");
    if (!body) return;

    const totalTerms = getGlossary().terms.length;

    document.querySelectorAll("#ac-sysguide-tabs .sg-cat-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.acSgCat === acCat);
    });

    if (glossStrip) {
      if (acCat === "glossary") {
        glossStrip.classList.remove("hidden");
        renderGlossGroupStrip(glossStrip, acGlossGroup, "academy");
      } else {
        glossStrip.classList.add("hidden");
        glossStrip.innerHTML = "";
      }
    }

    const q = acQuery.trim();
    if (acCat === "glossary") {
      const matchedTerms = filterTerms(acGlossGroup, q);
      if (countEl) countEl.textContent = `${matchedTerms.length} / ${totalTerms} คำศัพท์`;
      if (!matchedTerms.length) {
        body.innerHTML = `<div class="sg-empty">ไม่พบคำศัพท์ที่ตรงกับคำค้น ลองค้นด้วยคำว่า Sharpe, PBO, Lot หรือ FRED</div>`;
        return;
      }
      body.innerHTML = `<div class="sg-grid is-academy">${matchedTerms.map((t) => renderGlossaryCardHtml(t, { idPrefix: "ac-term-" })).join("")}</div>`;
      return;
    }

    if (acCat === "playbooks" && !q) {
      body.innerHTML = renderPlaybooksHtml("academy");
      if (countEl) countEl.textContent = `${PLAYBOOKS.length} เส้นทางใช้งานจริง`;
      return;
    }
    const effectiveCat = acCat === "playbooks" && q ? "all" : acCat;
    const filteredSys = filterSystems(effectiveCat, q);
    const filteredTerms = q ? filterTerms("all", q) : [];

    if (countEl) {
      countEl.textContent = q
        ? `${filteredSys.length} ระบบ · ${filteredTerms.length} คำศัพท์`
        : `${filteredSys.length} / ${SYSTEMS.length} ระบบ`;
    }
    if (!filteredSys.length && !filteredTerms.length) {
      body.innerHTML = `<div class="sg-empty">ไม่พบระบบหรือคำศัพท์ที่ตรงกับคำค้น ลองค้นด้วยคำว่า DCA, MT5, Kelly หรือ FRED</div>`;
      return;
    }
    let html = "";
    if (filteredSys.length) {
      if (q) html += `<div class="sg-divider-head">ระบบที่ตรงกับคำค้น (${filteredSys.length})</div>`;
      html += `<div class="sg-grid is-academy">${filteredSys.map((s) => renderSystemCardHtml(s, { compact: true })).join("")}</div>`;
    }
    if (q && filteredTerms.length) {
      html += `<div class="sg-divider-head">คำศัพท์ที่ตรงกับคำค้น (${filteredTerms.length})</div>`;
      html += `<div class="sg-grid is-academy">${filteredTerms.map((t) => renderGlossaryCardHtml(t, { idPrefix: "ac-s-term-" })).join("")}</div>`;
    }
    body.innerHTML = html;
  }

  function ensureModalOpen() {
    const backdrop = document.getElementById("sysguide-backdrop");
    const modal = document.getElementById("sysguide-modal");
    if (!backdrop || !modal) return false;
    if (modal.classList.contains("hidden")) {
      lastTriggerEl = document.activeElement;
      backdrop.classList.remove("hidden");
      modal.classList.remove("hidden");
      backdrop.setAttribute("aria-hidden", "false");
      document.body.classList.add("sg-modal-open");
    }
    return true;
  }

  function openSystemGuide(focusIdOrCategory) {
    const searchInput = document.getElementById("sysguide-search");
    if (!ensureModalOpen()) return;

    modalQuery = "";
    modalFocusTermId = "";
    modalReturnSysId = "";
    if (searchInput) searchInput.value = "";

    if (focusIdOrCategory && CATEGORY_LABELS[focusIdOrCategory]) {
      modalCat = focusIdOrCategory;
      modalFocusId = "";
      if (focusIdOrCategory === "glossary") modalGlossGroup = "all";
    } else if (focusIdOrCategory && getSystemById(focusIdOrCategory)) {
      const sys = getSystemById(focusIdOrCategory);
      modalFocusId = sys.id;
      modalCat = "all";
    } else {
      modalFocusId = detectCurrentSystemId();
      modalCat = "all";
    }

    renderModal();
    const scrollArea = document.querySelector("#sysguide-modal .sg-modal-body");
    if (scrollArea) scrollArea.scrollTop = 0;
  }

  function openQuantGlossary(termIdOrGroup, fromSysId) {
    const searchInput = document.getElementById("sysguide-search");
    if (!ensureModalOpen()) return;

    modalQuery = "";
    if (searchInput) searchInput.value = "";
    modalCat = "glossary";
    modalFocusId = "";
    modalReturnSysId = fromSysId && getSystemById(fromSysId) ? fromSysId : "";

    const gl = getGlossary();
    if (termIdOrGroup && getTermById(termIdOrGroup)) {
      modalFocusTermId = termIdOrGroup;
      modalGlossGroup = "all";
    } else if (termIdOrGroup && gl.groups.some((g) => g.id === termIdOrGroup)) {
      modalFocusTermId = "";
      modalGlossGroup = termIdOrGroup;
    } else {
      modalFocusTermId = "";
      modalGlossGroup = "all";
    }

    renderModal();
    const scrollArea = document.querySelector("#sysguide-modal .sg-modal-body");
    if (scrollArea) scrollArea.scrollTop = 0;
  }

  function closeSystemGuide() {
    const backdrop = document.getElementById("sysguide-backdrop");
    const modal = document.getElementById("sysguide-modal");
    if (!backdrop || !modal || modal.classList.contains("hidden")) return;
    backdrop.classList.add("hidden");
    modal.classList.add("hidden");
    backdrop.setAttribute("aria-hidden", "true");
    document.body.classList.remove("sg-modal-open");
    if (lastTriggerEl && typeof lastTriggerEl.focus === "function") {
      try { lastTriggerEl.focus(); } catch (_) {}
    }
    lastTriggerEl = null;
  }

  window.openSystemGuide = openSystemGuide;
  window.openQuantGlossary = openQuantGlossary;
  window.closeSystemGuide = closeSystemGuide;

  function handleDelegatedAction(e) {
    const jumpBtn = e.target.closest("[data-sg-jump]");
    if (jumpBtn) {
      e.preventDefault();
      try {
        const tgt = JSON.parse(jumpBtn.dataset.sgJump);
        jumpToSystemTarget(tgt);
      } catch (_) {}
      return;
    }
    const termBtn = e.target.closest("[data-sg-term]");
    if (termBtn) {
      e.preventDefault();
      openQuantGlossary(termBtn.dataset.sgTerm, termBtn.dataset.sgFrom || "");
      return;
    }
    const glossGroupBtn = e.target.closest("[data-sg-gloss-group]");
    if (glossGroupBtn) {
      e.preventDefault();
      modalGlossGroup = glossGroupBtn.dataset.sgGlossGroup || "all";
      modalFocusTermId = "";
      renderModal();
      const scrollArea = document.querySelector("#sysguide-modal .sg-modal-body");
      if (scrollArea) scrollArea.scrollTop = 0;
      return;
    }
    const acGlossGroupBtn = e.target.closest("[data-ac-gloss-group]");
    if (acGlossGroupBtn) {
      e.preventDefault();
      acGlossGroup = acGlossGroupBtn.dataset.acGlossGroup || "all";
      renderAcademyPanel();
      return;
    }
    const openBtn = e.target.closest("[data-sg-open]");
    if (openBtn) {
      e.preventDefault();
      openSystemGuide(openBtn.dataset.sgOpen);
      return;
    }
    const mobGuideBtn = e.target.closest('[data-mob-action="guide"]');
    if (mobGuideBtn) {
      e.preventDefault();
      const closeMore = document.getElementById("btn-close-mob-more");
      if (closeMore) closeMore.click();
      setTimeout(() => openSystemGuide(), 80);
    }
  }

  function injectAcademyPanelGuides() {
    Object.entries(ACADEMY_PANEL_GUIDES).forEach(([panelId, info]) => {
      const panel = document.getElementById(panelId);
      if (!panel || panel.querySelector(".ac-guide-box")) return;
      const header = panel.querySelector(".panel-header");
      if (!header) return;

      const box = document.createElement("div");
      box.className = "ac-guide-box";
      const bullets = (info.howToRead || [])
        .map((line) => `<li>${esc(line)}</li>`)
        .join("");
      const termChips = (info.terms || [])
        .map((tid) => {
          const t = getTermById(tid);
          if (!t) return "";
          return `<button type="button" class="sg-term-chip" data-sg-term="${esc(tid)}" data-sg-from="view-academy">${esc(shortTermLabel(t))}</button>`;
        })
        .filter(Boolean)
        .join("");

      box.innerHTML =
        `<div class="ac-guide-head">อธิบาย &amp; วิธีอ่าน</div>` +
        `<p class="ac-guide-summary">${esc(info.summary)}</p>` +
        (bullets ? `<ul class="ac-guide-list">${bullets}</ul>` : "") +
        `<details class="ac-guide-more">` +
        `<summary>ดูตัวอย่างตัวเลขจริง &amp; วิธีนำไปใช้</summary>` +
        `<p class="ac-guide-example">${esc(info.example)}</p>` +
        `</details>` +
        (termChips ? `<div class="sg-term-row ac-guide-terms">${termChips}</div>` : "");

      header.insertAdjacentElement("afterend", box);
    });
  }

  const ALL_REGIME_GLOSSARY_GROUP = {
    id: "all_regime",
    label: "8. All-Regime Suite (9)"
  };

  const ALL_REGIME_GLOSSARY_TERMS = [
    {
      id: "ar_regime_router",
      group: "all_regime",
      term: "5-State Regime Router (ER / CHOP / ADX / RVP)",
      plain: "สมองกลคัดแยกสภาวะตลาด 5 ระดับจากแท่งราคาที่ปิดแล้ว เพื่อสั่งเปิดเฉพาะเอนจินที่เหมาะกับตลาดตอนนั้นและปิดเอนจินที่แพ้ทาง",
      detail: "เรียงลำดับความสำคัญแบบไม่ Repaint: S4 Panic (ความผันผวน RVP พุ่งหรือทุบแรงผิดปกติ) > S3 Squeeze (กรอบแคบอัดพลังเตรียมระเบิด) > S1 Trend Up (ADX/ER สูงขาขึ้น) > S2 Trend Down (ADX/ER สูงขาลง) > S0 Range/Chop (CHOP สูง เทรนด์อ่อน) โดยใช้ 4 ตัวชี้วัดราคาแท้: Efficiency Ratio (ER), Choppiness Index (CHOP), ADX และ Realized Vol Percentile (RVP)",
      benchmark: "S4 Panic ให้ความสำคัญสูงสุดเพื่อเปิดโล่ป้องกันหรือดัก Short/Reclaim ทันที | S0 Range เมื่อ CHOP สูงและ ER ต่ำ จะหยุด Trend Engine แล้วให้ Mean-Reversion ทำงานแทน",
      example: "หาก BTCUSD เกิดแท่งทุบยาวจน RVP ทะลุระดับ Panic Router จะตัดสิทธิ์คำสั่งไล่ซื้อเทรนด์แล้วสลับไปโหมด S4 Crash/Rebound ทันทีเมื่อปิดแท่ง H4 ถัดไป",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "5-state regime router er efficiency ratio chop choppiness adx rvp realized vol percentile s0 s1 s2 s3 s4 panic squeeze"
    },
    {
      id: "ar_trap_fade",
      group: "all_regime",
      term: "ENG-A3: Failed Breakout Trap Fade (ดักเบรกเอาต์หลอก)",
      plain: "เข้าเทรดสวนจังหวะที่ราคาทะลุกรอบแนวรับแนวต้านออกไปกิน Stop แล้วหุบกลับเข้ามาปิดในกรอบอย่างรวดเร็ว",
      detail: "ออกแบบมาแก้จุดบอดของบอทสาย Breakout ที่มักโดนกวาดสภาพคล่องในตลาดไซด์เวย์ (ar_trap_fade_btc_h4 บน BTCUSD H4) โดยบังคับเกณฑ์ความปลอดภัยจากผลตรวจ Quant: ความยาวแท่งหลอก Range <= 2.2*ATR14, พื้นที่ว่างกลับเข้าเส้นกลาง >= 0.8*ATR14, สภาวะไซด์เวย์ ER(20) <= 0.40 และ CHOP(14) >= 46 พร้อมกรองแนวโน้มหลัก EMA200",
      benchmark: "เหมาะในสภาวะ S0 Range หรือช่วงหลุดกรอบที่ไม่ใช่ข่าวใหญ่ | Range <= 2.2*ATR14 และ midline room >= 0.8*ATR14 เป็นเงื่อนไขบังคับกัน SL ไกลเกินคุ้ม",
      example: "BTCUSD H4 ทะลุ High กรอบขึ้นไปในแท่ง Range 1.5*ATR14 แต่ปิดกลับลงใต้กรอบ ขณะ ER(20) <= 0.40, CHOP(14) >= 46 และมีระยะกลับเส้นกลาง >= 0.8*ATR14 จึงเปิดสวนตามแนว EMA200",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "eng-a3 ar_trap_fade_btc_h4 failed breakout trap fade stop hunt false breakout btcusd h4 atr14 0.8 ema200 er20 chop14"
    },
    {
      id: "ar_crash_waterfall",
      group: "all_regime",
      term: "ENG-C1+C3: Crash Waterfall Short & V-Bottom Reclaim",
      plain: "เอนจินคู่ฝั่งวิกฤตที่รวมการ Short เกาะคลื่นน้ำตกขาลง (ENG-C1) เข้ากับตัวช้อนกลับตัวก้นเหว V-Bottom (ENG-C3) ในบอทเดียว",
      detail: "กลยุทธ์ที่ผ่านเกณฑ์จริง ar_crash_crisis_btc_h4 (BTCUSD H4) ผสาน ENG-C1 Fast Crash Waterfall Short (ATR5/20 >= 1.30, 3-bar drop >= 2.6 ATR, ปิดต่ำกว่า Lo18) เข้ากับ ENG-C3 V-Bottom Capitulation Reclaim (Z50 <= -2.2 และ RSI4 <= 22) ทำให้พอร์ตทำกำไรได้ทั้งช่วงทุบแรงและช่วงเด้งกลับตัว V-Shape (ทั้งฝั่ง Short และ Long เป็นบวกสุทธิหลังหักต้นทุน)",
      benchmark: "ทำงานเป็นเกราะป้องกันช่วง Bear Market ปี 2018 หรือ 2022 และช่วยลด MaxDD ของพอร์ตรวม | จำกัดความเสี่ยงฝั่ง Short ด้วย Hard SL เสมอเพราะคริปโตมี Short-Squeeze แรง",
      example: "เมื่อ BTCUSD H4 หลุด Lo18 พร้อม ATR5/20 >= 1.30 และ 3 แท่งดิ่ง >= 2.6 ATR จะเปิด Short (ENG-C1) แต่หากดิ่งลึกเกินจน Z50 <= -2.2 และ RSI4 <= 22 เกิดสัญญาณคืนตัวจะเปิด Long (ENG-C3)",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "eng-c1 eng-c3 ar_crash_crisis_btc_h4 fast crash waterfall short v-bottom capitulation reclaim atr5/20 lo18 z50 rsi4 bear market btcusd h4 crisis"
    },
    {
      id: "ar_session_raid",
      group: "all_regime",
      term: "ENG-B1: XAU London Judas Raid & Session Impulse (H1 Swap-Free)",
      plain: "จับจังหวะเปิดตลาดลอนดอนของทองคำ XAUUSD H1 ที่มีแรงกวาดสภาพคล่องแล้ววิ่งตามโมเมนตัมเซสชัน พร้อมระบบ Trailing Stop แบบ Swap-Free",
      detail: "เวอร์ชันที่ผ่านเกณฑ์จริง ar_session_raid_xau_h1 (COMEX XAUUSD H1) ใช้หน้าต่าง London Open ถึง NY Open+2h (กรอบ box <= 2.5*ATR24, กรองทิศทาง EMA240) คู่กับฟังก์ชัน UK/US DST แบบตรงกันทั้ง Python และ MQL5 และถือตามเทรนด์ด้วย Swap-Free Chandelier Trail (4.0x / 3.2x ATR24) ทั้งนี้เวอร์ชัน M30 ที่บังคับปิดสิ้นวัน 19:45 UTC (ar_session_eod_m30_raw) แพ้ค่า Spread รายวัน (CAGR -6.6%) และถูกคัดตกลงตาราง REJECTED_MYTHS แล้ว",
      benchmark: "ใช้กับ XAUUSD H1 บนบัญชี Swap-Free โดยเฉพาะ | เปลี่ยนจาก M30 EOD flatten (คัดตก) มาเป็น H1 Chandelier Trail (4.0x / 3.2x ATR24) ทำให้ผ่านทั้ง OOS และ 2x Cost Stress",
      example: "ช่วงฤดูร้อนอังกฤษเปิด London 07:00 UTC (ฤดูหนาว 08:00 UTC) หากกรอบก่อนหน้า <= 2.5*ATR24 และเบรกตามแนว EMA240 ภายในหน้าต่างถึง NY Open+2h ระบบเข้าตาม impulse แล้วล็อกกำไรด้วย Chandelier Trail 4.0x/3.2x ATR24",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "eng-b1 ar_session_raid_xau_h1 xauusd h1 comex london judas raid session impulse ny open ema240 atr24 uk us dst swap free chandelier trail 4.0 3.2"
    },
    {
      id: "ar_keltner_chop",
      group: "all_regime",
      term: "ENG-A2: Pure-Price Keltner Chop MR (EMA360 Aligned, ไร้ Tick-VWAP)",
      plain: "กลยุทธ์เก็บจังหวะย่อดีดกรอบ Keltner บนทองคำ XAUUSD H2 ด้วยราคา OHLC แท้เท่านั้น และต้องเรียงตามเทรนด์ใหญ่ EMA(360)",
      detail: "เวอร์ชันที่ผ่านเกณฑ์จริง ar_keltner_chop_xau_h2 ตัด Tick-VWAP ออกทั้งหมดเพื่อความตรงกัน 100% ระหว่าง Python กับ MT5 ใช้ช่อง Keltner EMA48 ± 1.6*ATR20 ร่วมกับประตูไซด์เวย์ CHOP(20) >= 46, ADX <= 30, กฎกลับเข้ากรอบ 2 แท่ง, Chandelier Trail 4.5x/3.2x ATR20 และบังคับเรียงตามแนวโน้มใหญ่ EMA(360) ทั้งนี้เวอร์ชันไม่กรองเทรนด์ที่สวนทองคำขาขึ้นแบบสมมาตร (ar_keltner_pure_band_xau_h2_raw) ขาดทุนและถูกคัดตกลง REJECTED_MYTHS แล้ว",
      benchmark: "ZERO Tick-VWAP | ต้องมี EMA(360) macro-trend alignment เสมอเพื่อไม่ให้ Short สวนขาขึ้นระยะยาวของทองคำ",
      example: "เมื่อ XAUUSD H2 อยู่เหนือ EMA(360) และราคาหลุดขอบล่าง EMA48 - 1.6*ATR20 แล้วกลับเข้าช่องใน 2 แท่งพร้อม CHOP(20) >= 46 และ ADX <= 30 ระบบเข้าซื้อและคุมออกด้วย Chandelier 4.5x/3.2x ATR20",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "eng-a2 ar_keltner_chop_xau_h2 pure price keltner chop mr ema360 ema48 atr20 chop20 adx30 chandelier mean reversion xauusd h2 zero tick vwap"
    },
    {
      id: "ar_grind_rsi2",
      group: "all_regime",
      term: "ENG-E1: Low-Vol Grind RSI(2) Sniper (สไนเปอร์ย่อในเทรนด์ซึมช้า)",
      plain: "รอเก็บจังหวะย่อสั้นๆ ระหว่างทางที่ทองคำขึ้นหรือลงแบบซึมช้า ผันผวนต่ำ และเส้นค่าเฉลี่ยเรียงตัวสวย",
      detail: "คัดกรองสภาวะเทรนด์คุณภาพดีด้วยเส้นค่าเฉลี่ยเรียงชั้น (Stacked EMA Ribbon) และ ADX ช่วงกลางประมาณ 18 ถึง 36 เพื่อตัดทั้งตลาดตายสนิทและตลาดคลั่งเกินไป จากนั้นใช้ CumRSI(2) หรือ IBS จับจังหวะย่อสั้นแล้วรีบเข้าทำกำไรเมื่อราคากลับตัวตามเทรนด์หลัก",
      benchmark: "เหมาะกับ XAUUSD H1 ช่วงตลาดค่อยๆ ไหลทางเดียว | คุมต้นทุน Spread ด้วย Timeframe H1 และ Hard SL ชัดเจน",
      example: "ทองคำ H1 เรียงเส้น Ribbon ขาขึ้นชัด ADX อยู่ที่ 25 แล้วมีย่อแรง 1 ถึง 2 แท่งจน RSI(2) สะสมลงต่ำและ IBS ใกล้ 0 ระบบเข้าซื้อเก็บจังหวะดีดกลับตามเทรนด์หลัก",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "eng-e1 mtf low-vol grind rsi2 rsi(2) cumrsi2 ibs stacked ribbon adx 18-36 sniper xauusd h1 pullback"
    },
    {
      id: "ar_vol_panic_short",
      group: "all_regime",
      term: "ENG-C2: Asymmetric Vol-Breakout L/S (Parkinson RV + Squeeze Shield)",
      plain: "เอนจินแบบ Asymmetric Long/Short บนทองคำ XAUUSD H4 ที่ใช้ความผันผวนจริงแบบ Parkinson จับจังหวะระเบิดทั้งขาลง Panic และขาขึ้น Breakout",
      detail: "กลยุทธ์ที่ผ่านเกณฑ์จริง ar_vol_panic_xau_h4 คำนวณ Parkinson Realized Volatility (RV10/RV40) จาก High/Low แท้ ฝั่ง Panic Short ทำงานเมื่อ RV10/RV40 >= 1.25 และราคาหลุดต่ำกว่า EMA48 - 2.0*ATR20 พร้อมอยู่ใต้ EMA300 โดยมี Rocket Short-Squeeze Shield ตัดออกทันทีหากดีดสวนแรง ส่วนฝั่ง Upside Vol-Expansion Long ทำงานเมื่อ RV10/RV40 >= 1.05 และราคาทะลุเหนือ EMA48 + 1.5*ATR20 พร้อมอยู่เหนือ EMA300",
      benchmark: "Asymmetric L/S บน XAUUSD H4 (ราคาแท้ไร้ตัวแปรหลอก) | เกณฑ์ RV10/RV40 ฝั่ง Short เข้มกว่าฝั่ง Long เพื่อเลี่ยงโดนบีบ Short ในตลาดทองคำขาขึ้น",
      example: "เมื่อ RV10/RV40 >= 1.25 และทองคำปิดต่ำกว่า EMA48 - 2.0*ATR20 กับ EMA300 ระบบเปิด Panic Short พร้อมโล่ Squeeze Shield แต่ถ้า RV10/RV40 >= 1.05 และทะลุ EMA48 + 1.5*ATR20 เหนือ EMA300 ระบบเปิดฝั่ง Long",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "eng-c2 ar_vol_panic_xau_h4 asymmetric parkinson rv10 rv40 vol breakout panic short ema48 ema300 atr20 short squeeze shield xauusd h4"
    },
    {
      id: "ar_unified_meta_ea",
      group: "all_regime",
      term: "Unified Single-Bot Meta-EA (บอทไฟล์เดียวรวมหลายเอนจิน)",
      plain: "รวมเอนจินหลายสภาวะตลาดไว้ในไฟล์ EA (.mq5) ตัวเดียวให้ 5-State Regime Router สั่งสลับทำงานอัตโนมัติ",
      detail: "ลดความยุ่งยากในการเปิดหลายชาร์ตหลาย Magic Number โดยใช้ตัวกำกับพอร์ตเดียวบน BTCUSD H4 และ XAUUSD H4 คอยจัดคิวระหว่าง Trend Core, Trap Fade, Crash Waterfall, Keltner Chop และ Grind Pullback พร้อมตัวกรองเฉพาะสินทรัพย์ เช่น Sat/Sun weekend filter สำหรับ BTC และ Rollover/Swap-Free guard สำหรับ XAU",
      benchmark: "ทำให้ equity curve ราบเรียบกว่าบอทเดี่ยวเพราะเอนจินที่ไม่ตรงสภาวะถูกปิดพักไว้ | ตรวจ Exness 1:50 BTC / 1:100 XAU HMR guard เสมอ",
      example: "แทนที่จะรัน EA 4 ตัวแยกกันบนกราฟ XAUUSD H4 ผู้ใช้โหลด Unified Meta-EA ตัวเดียว ระบบจะเช็ก S0 ถึง S4 เมื่อจบแท่ง H4 แล้วเลือกเปิดไม้เฉพาะเอนจินที่ได้รับสิทธิ์ในสภาวะนั้น",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "unified single-bot meta-ea orchestrator multi-engine btcusd h4 xauusd h4 weekend filter rollover guard"
    },
    {
      id: "ar_exness_hmr_split",
      group: "all_regime",
      term: "Exness Shadow HMR (1:50 BTC / 1:100 XAU) & Auto Order-Splitter",
      plain: "เกราะจำลองเพดาน Margin ที่ Exness ลด Leverage ลงช่วงข่าวแรงหรือวันหยุด พร้อมตัวซอยไม้เมื่อขนาดออเดอร์เกินลิมิตต่อตั๋ว",
      detail: "ในช่วง Higher Margin Requirement (HMR) ของ Exness โบรกเกอร์จะหด Leverage ชั่วคราว โค้ดจึงใช้ Shadow Margin Guard เผื่อเพดานที่เข้มงวดระดับ 1:50 สำหรับ BTCUSD และ 1:100 สำหรับ XAUUSD เพื่อกันออเดอร์โดนปฏิเสธหรือ Stop-Out นอกจากนี้เมื่อพอร์ตทบต้นจน Lot รวมเกิน Max Lot ต่อไม้ Auto Order-Splitter จะแบ่งยิงเป็นหลายตั๋วอัตโนมัติ",
      benchmark: "BTCUSD ใช้เพดาน HMR เชิงอนุรักษนิยม 1:50 | XAUUSD ใช้เพดาน 1:100 | ลดความเสี่ยงคำสั่งถูก Reject ช่วงข่าว CPI/NFP/FOMC",
      example: "หากบัญชีแสดง 1:2000 แต่ช่วงข่าว Exness ปรับ HMR เหลือ 1:100 ระบบจะตรวจ Margin ด้วยฐาน 1:100 ล่วงหน้าก่อนยิงไม้ และหากคำนวณได้ 240 Lot แต่เพดานตั๋วอยู่ที่ 100 Lot ระบบจะซอยเป็น 100 + 100 + 40 Lot ให้อัตโนมัติ",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "exness shadow hmr higher margin requirement 1:50 btc 1:100 xau auto order splitter max lot margin guard"
    }
  ];

  const PYRAMID_GLOSSARY_GROUP = {
    id: "pyramid",
    label: "9. Pyramid Accelerators (6)"
  };

  const PYRAMID_GLOSSARY_TERMS = [
    {
      id: "pyr_freeroll_rocket",
      group: "pyramid",
      term: "Free-Roll 4-Layer House-Money Rocket Pyramid",
      plain: "เริ่มเปิดไม้แรกขนาดเล็กเพื่อกันโดนสับหลอกในช่วงไซด์เวย์ แล้วค่อยทบไม้เพิ่มเป็น 4 ชั้นเฉพาะเมื่อกำไรลอยตัวล็อกจุดตัดขาดทุนเหนือทุนเดิมแล้ว",
      detail: "ต่างจากการถัวเฉลี่ยขาดทุน (Martingale) ตรงที่เพิ่มขนาดตำแหน่งเฉพาะฝั่งที่ตลาดยืนยันทิศทางและใช้เงินกำไรลอยตัวเป็นกันชนความเสี่ยง (Free-Roll) โครงสร้างทั่วไปบน BTCUSD H4 (pyr_freeroll_rocket_btc_h4) ขยายชั้นไม้จาก L1 ขนาดเริ่มต้นเล็กขึ้นสู่ L2, L3 และ L4 เมื่อผ่านหมุดกำไรพร้อมบีบ Trailing Stop ตามและใช้ Sat/Sun filter คู่กับชั้น Short ขาลงที่มี Rocket Short-Squeeze Shield",
      benchmark: "ช่วงโดนสับหลอกเสียเพียงขนาด L1 ขนาดเล็ก | ช่วงคลื่นใหญ่กินผลตอบแทนแบบทวีคูณ (Convexity) โดยไม่ดัน Dynamic Blow-Up เกิน 0%",
      example: "เปิด L1 เมื่อสัญญาณเบรกยืนยัน หากราคาวิ่งหนีจน Trailing Stop ขยับเหนือราคาเฉลี่ยและปลอดภัย จึงเพิ่ม L2, L3 และ L4 ตามลำดับพร้อมดึง Trailing Stop แน่นขึ้น",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "pyr_freeroll_rocket_btc_h4 free-roll 4-layer house-money rocket pyramid pyramiding convex btc h4 short squeeze shield"
    },
    {
      id: "pyr_fractal_dip",
      group: "pyramid",
      term: "Fractal Pullback-Add-On Pyramid (ทบไม้ตอนย่อในเทรนด์)",
      plain: "แทนที่จะซื้อไล่ราคาตอนแท่งยาวพุ่งแรงบนยอดดอย ระบบจะเปิดไม้แรกตามเทรนด์แล้วรอเพิ่มชั้นไม้เฉพาะจังหวะที่ราคาย่อพักตัวสั้นและดีดกลับขึ้นต่อ",
      detail: "แก้จุดอ่อนของการทบไม้แบบไล่ราคา (blind chase) บนทองคำ XAUUSD H4 (pyr_fractal_dip_xau_h4) โดยเข้า L1 เมื่อเบรกเหนือเส้นแนวโน้มใหญ่แล้วรอจังหวะพักตัวระยะสั้นแบบ RSI(2)/IBS ย่อลงและงัดกลับในขณะที่ Trailing Stop ของไม้เดิมยังอยู่ในโซนกำไร พร้อมรองรับโครงสร้างทบไม้ฝั่ง Bear Panic แบบไม่สมมาตร",
      benchmark: "ช่วยลดต้นทุนเฉลี่ยต่อชั้นไม้เทียบกับการเติมตามระยะ ATR แบบตาบอด | ลดโอกาสโดนแท่งดีดสวนกวาด Stop ทันทีหลังเติมไม้",
      example: "XAUUSD H4 เบรกยืนเหนือ EMA หลักและทำกำไรลอยตัวได้แล้ว เมื่อเกิดย่อสั้น 1 ถึง 2 แท่งจน RSI(2)/IBS ลงต่ำแล้วดีดกลับขึ้น จึงทบไม้ชั้นถัดไปบนต้นทุนพักตัว",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "pyr_fractal_dip_xau_h4 fractal pullback add-on pyramid rsi2 ibs xauusd h4 trend ema asymmetric"
    },
    {
      id: "pyr_coil_supercycle",
      group: "pyramid",
      term: "D1 Vol-Compression Coil-to-Rocket Super-Cycle Pyramid",
      plain: "รอจังหวะความผันผวนหดตัวอัดพลังบนกราฟรายวัน D1 ก่อนระเบิดตัวเป็นคลื่นใหญ่หลายเดือน แล้วค่อยทยอยทบ 4 ชั้นพร้อมบีบ Trailing Stop เพื่อล็อกกำไรปลายคลื่น",
      detail: "เน้น Turnover ต่ำมากบน BTCUSD D1 (pyr_squeeze_igniter_btc_d1) เพื่อลดค่าคอมมิชชันและ Spread สะสม เมื่อคลื่นขยายตัวจากสภาวะบีบอัดจะไล่เติมชั้น L1 ถึง L4 พร้อมกระชับระยะ Trailing Stop แน่นขึ้นในชั้นสูงเพื่อไม่คืนกำไรก้อนใหญ่ตอนจบรอบกระทิง และมีชั้น Bear Winter Short จำกัดความเสี่ยงช่วงขาลงยาว",
      benchmark: "เหมาะกับรอบ Super-Cycle หลายเดือนและพอร์ตที่ต้องการค่าใช้จ่ายเทรดต่ำ | Progressive Trail Tightening สำคัญมากเพื่อป้องกันกำไรหายหมดตอนจบคลื่น",
      example: "หลัง BTCUSD D1 แกว่งแคบจนความผันผวนบีบตัวต่ำแล้วระเบิดทะลุกรอบ ระบบเก็บ L1 ก่อน และเติม L2, L3, L4 เมื่อเทรนด์รายวันลากต่อหลายสัปดาห์พร้อมหดระยะ Trail ให้กระชับขึ้นเรื่อยๆ",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "pyr_squeeze_igniter_btc_d1 vol compression coil rocket d1 super cycle pyramid btcusd trailing tighten turnover"
    },
    {
      id: "pyr_session_compound",
      group: "pyramid",
      term: "London-NY Session Impulse-to-Swing 3-Layer Pyramid",
      plain: "ต่อยอดกลยุทธ์รอบเปิดตลาดลอนดอนบนทองคำ XAUUSD H1 ให้สามารถเติมชั้นไม้ที่ 2 และ 3 เมื่อแรงซื้อขายช่วงเปิดตลาดนิวยอร์กยืนยันทิศทางต่อเนื่อง",
      detail: "อัปเกรดจาก ar_session_raid_xau_h1 มาเป็น pyr_session_compound_xau_h1 โดยคงฟังก์ชันเวลาออมแสง UK/US DST แบบตรงกันทั้ง Python และ MQL5 และระบบ Swap-Free Chandelier Trail เมื่อจังหวะเบรกเปิดตลาด London ยืนระยะได้และแรง NY continuation ยืนยันต่อ จึงค่อยทบชั้น L2 และ L3 เพื่อเปลี่ยน impulse รายวันให้เป็นคลื่น swing",
      benchmark: "ต้องตรวจ 2x Cost Stress บน H1 และรันบนเงื่อนไข Swap-Free | ช่วงตลาดเปลี่ยนทางเร็วหลังเปิด London จะหยุดอยู่ที่ L1 เพื่อจำกัดความเสี่ยง",
      example: "ทองคำ H1 เกิดแรงเบรกจากกรอบ London ตามเทรนด์หลัก หากช่วง NY Open มีโมเมนตัมต่อและกำไรเปิดทางให้ล็อก SL ได้ จึงเติมชั้น L2/L3 และคุมออกด้วย Chandelier Trail",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "pyr_session_compound_xau_h1 london ny session impulse swing 3-layer pyramid xauusd h1 uk us dst swap free chandelier"
    },
    {
      id: "pyr_housemoney_turbo",
      group: "pyramid",
      term: "All-Regime House-Money Profit-Cushion Turbo Meta-Bot",
      plain: "บอท Flagship ที่ผสานสมองกล 5-State Regime Router เข้ากับการทบไม้ Free-Roll 4 ชั้น และตัวเร่งขนาดไม้ด้วยกำไรสะสม (House-Money Cushion) ที่ตัดกลับอัตโนมัติทันทีเมื่อเริ่มย่อตัว",
      detail: "ยกระดับจาก ar_allregime_btc_meta_h4 มาเป็น pyr_housemoney_allregime_btc_h4 โดยใช้ตัวสลับสภาวะตลาดจัดคิว Trap Fade ในช่วงไซด์เวย์ Crash Waterfall Pyramid ในช่วงวิกฤตทุบแรง และ Free-Roll Rocket Pyramid ในช่วงเทรนด์/สควีซ พร้อมตัวคูณ House-Money Turbo ที่เปิดใช้เฉพาะเมื่อพอร์ตหรือคลื่นปัจจุบันมีเบาะกำไรรองรับและรีเซ็ตกลับฐาน 1.0x ทันทีเมื่อเกิด Drawdown",
      benchmark: "ห้ามเพิ่มตัวคูณตอนพอร์ตกำลังขาดทุน (ตรงข้ามกับ Martingale) | เบาะกำไรช่วยเร่งการทบต้นช่วงขาขึ้นและลดความเสี่ยงชน Stop-Out ช่วงเปลี่ยนสภาวะ",
      example: "เมื่อพอร์ตอยู่ในช่วงกำไรต่อเนื่องและ BTCUSD H4 เข้าสู่โหมดเทรนด์ขาขึ้น ระบบเปิดใช้โหมด Rocket Pyramid พร้อม House-Money Multiplier แต่ทันทีที่เกิดการย่อตัวตามเกณฑ์ตัวคูณจะลดกลับเป็น 1.0x",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "pyr_housemoney_allregime_btc_h4 house money profit cushion turbo meta bot all-regime 5-state router btc h4 convex"
    },
    {
      id: "pyr_dip_to_breakout",
      group: "pyramid",
      term: "Dip-Entry to Breakout 4-Layer Convex Pyramid (USTEC D1)",
      plain: "เก็บไม้แรกในราคาถูกตอนดัชนีหุ้นเทค USTEC ย่อตัวสั้นในเทรนด์ขาขึ้น แล้วค่อยทบไม้ชั้นถัดไปเมื่อแรงดีดทะลุจุดสูงสุดใหม่ยืนยันรอบขาขึ้นเต็มตัว",
      detail: "ใช้โครงสร้างไฮบริดบน USTEC D1 (pyr_dual_hyper_ustec_d1) โดยผสานข้อดีของ Mean Reversion (ซื้อ L1 ด้วย RSI(2)/IBS dip เหนือเส้นแนวโน้มระยะยาว SMA200) เข้ากับ Momentum Breakout (เติม L2 ถึง L4 เมื่อราคาดีดทะลุ High ใหม่ภายใต้ความผันผวนแบบสงบ) พร้อมโหมด Bear Crash Short Pyramid เมื่อหลุดใต้ SMA200",
      benchmark: "ลดปัญหาไล่ซื้อปลายคลื่นในดัชนีหุ้นเทคที่ชอบย่อสลับขึ้น | อาศัยความผันผวนสงบช่วยกรองช่วงวิกฤตเหวี่ยงสองทางก่อนเติมชั้นไม้สูง",
      example: "USTEC D1 ยังอยู่เหนือ SMA200 แต่มีย่อแรงจน RSI(2)/IBS ลงต่ำจึงเก็บ L1 จากนั้นเมื่อราคาฟื้นทะลุ High รอบ 20 วันและ 55 วันภายใต้ความผันผวนปกติจึงทบไม้ L2 ถึง L4",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "pyr_dual_hyper_ustec_d1 dip entry breakout 4-layer convex pyramid ustec d1 nasdaq rsi2 ibs sma200 yang zhang"
    }
  ];

  const AUDIT_DNA_GLOSSARY_GROUP = {
    id: "audit_dna",
    label: "10. Multi-Asset Audit DNA & Shared-Equity (8)"
  };

  const AUDIT_DNA_GLOSSARY_TERMS = [
    {
      id: "dna_shared_equity",
      group: "audit_dna",
      term: "Shared-Equity Multi-Asset Compounding (พอร์ตร่วมทุนหลายสินทรัพย์)",
      plain: "นำกลยุทธ์ต่างสินทรัพย์มาใช้บัญชีเงินทุนเดียวกัน (Shared Equity) เพื่อให้กำไรของขาหนึ่งทบเป็นกำลังซื้อให้อีกขาหนึ่งพร้อมเบรก DD ก้อนเดียว",
      detail: "แทนที่จะแยกพอร์ตใครพอร์ตมัน การรวมทุนในบัญชีเดียวช่วยให้กำไรจากสินทรัพย์ที่กำลังวิ่ง (เช่น XAUUSD หรือ USTEC) เสริม Margin ให้สินทรัพย์อื่นที่กำลังเริ่มคลื่นใหม่ (เช่น BTCUSD หรือ ETHUSD) โดยอาศัย Global 3-Stage DD Brake คุม Drawdown สูงสุดจาก HWM ร่วมกัน",
      benchmark: "ลด DD ลึกกว่าขาที่แย่ที่สุดได้ 10-20 จุดเปอร์เซ็นต์ | เพิ่มอัตราปีบวก (Winning Years) เป็น 7/7 ถึง 9/9 ปี",
      example: "ไฟล์ Audit ตัวอย่างรวม BTCUSD + XAUUSD ในบัญชีเดียวทำให้ DD รวมเหลือ -33.77% ทั้งที่ขาเดี่ยวเคยลงลึก -44.2%",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "shared equity multi asset compounding audit dna portfolio hwm global dd brake winning years"
    },
    {
      id: "dna_div_ratio",
      group: "audit_dna",
      term: "Diversification Ratio (DR)",
      plain: "ตัวชี้วัดว่าพอร์ตกระจายความเสี่ยงได้จริงแค่ไหน เทียบผลรวมความผันผวนของแต่ละขาเดี่ยวกับความผันผวนของพอร์ตรวม",
      detail: "สูตร DR = sum(sigma_i) / sigma_portfolio หากทุกสินทรัพย์วิ่งเหมือนกันเป๊ะ (corr = +1) ค่า DR จะเท่ากับ 1.00x แต่ถ้าสินทรัพย์ไม่สัมพันธ์กันหรือวิ่งสวนกัน DR จะสูงเกิน 1.30x ถึง 2.00x ขึ้นไป ยิ่งสูงแปลว่ายิ่งได้ผลตอบแทนต่อความเสี่ยง (Sharpe) สูงกว่าถือขาเดียว",
      benchmark: "1.00x = ไม่ได้ประโยชน์จากการกระจาย | 1.30x-1.55x = ดี (2-3 สินทรัพย์) | 1.60x-2.00x = แข็งแกร่งระดับสถาบัน (3-5 สินทรัพย์)",
      example: "พอร์ต 5 สินทรัพย์ dna_ma_omni_5asset มี DR ~1.93x หมายความว่าความผันผวนรวมของพอร์ตถูกลดทอนลงเกือบครึ่งเมื่อเทียบกับผลรวมของแต่ละขา",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "diversification ratio dr volatility reduction multi asset synergy portfolio"
    },
    {
      id: "dna_pairwise_corr",
      group: "audit_dna",
      term: "Avg Pairwise Correlation (สหสัมพันธ์เฉลี่ยรายคู่)",
      plain: "ค่าเฉลี่ยความสัมพันธ์ของผลตอบแทนรายวันระหว่างสินทรัพย์ทุกคู่ในพอร์ต (เต็ม -1 ถึง +1)",
      detail: "ยิ่งเข้าใกล้ 0 หรือติดลบ แสดงว่าแต่ละขาทำกำไรและขาดทุนคนละจังหวะกัน ช่วยหลีกเลี่ยงเหตุการณ์ที่ทุกบอทโดนลากพร้อมกัน (Simultaneous SL Shock) ในช่วงตลาดพัง",
      benchmark: "ยอดเยี่ยม: -0.15 ถึง +0.15 | ยอมรับได้: <= +0.30 | ต้องระวัง: > +0.50 (เช่น ถือเหรียญคริปโตหลายตัวเกินไป)",
      example: "พอร์ต dna_ma_mtf_trinity_h4 (BTC H4 + XAU H4 + USTEC D1) มี Avg Pairwise Corr เพียง ~+0.03 จึงบวกครบ 7/7 ปี",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "avg pairwise correlation corr orthogonality crisis correlation multi asset"
    },
    {
      id: "dna_equity_r2",
      group: "audit_dna",
      term: "Log-Equity R² (ความเรียบเนียนของกราฟทบต้น)",
      plain: "วัดว่ากราฟเงินทุนแบบ Log-Scale เติบโตเป็นเส้นตรงสม่ำเสมอใกล้เคียง 1.000 แค่ไหน",
      detail: "คำนวณ R² จากสมการถดถอยเชิงเส้นของ ln(Equity) เทียบกับเวลา เนื่องจากพอร์ตทบต้น (Compound Growth) ที่สม่ำเสมอควรเป็นเส้นตรงบนสเกล Log ค่า R² สูงบอกถึงความมั่นคงในการทบต้นโดยไม่กระจุกกำไรอยู่ในปีเดียว",
      benchmark: "< 0.70 = กำไรกระจุกเป็นก้อน | 0.80-0.91 = ดี | >= 0.92 ถึง 0.98 = สม่ำเสมอระดับพอร์ต Audit",
      example: "ไฟล์ Audit ตัวอย่างได้ Equity R² = 0.975 และพอร์ต Macro Trinity D1 / Omni 5-Asset ในคลังทำได้ราว 0.967-0.973",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "log equity r2 linearity compound growth curve smoothness consistency"
    },
    {
      id: "dna_vol_exponent",
      group: "audit_dna",
      term: "K^-0.50 Vol Allocation & K^-0.35 Leverage Cap",
      plain: "สูตรปรับขนาดความเสี่ยงต่อขาตามจำนวนสินทรัพย์ K ในพอร์ต เพื่อกันโอเวอร์เลเวอเรจแต่ยังเก็บพลังทบต้น",
      detail: "เมื่อมี K สินทรัพย์ที่ไม่สัมพันธ์กัน ความผันผวนพอร์ตรวมจะโตตาม sqrt(K) ดังนั้นการตั้ง sleeve_vol_target = TargetVol / K^0.50 จะรักษาความผันผวนพอร์ตรวมให้ใกล้เคียงเป้าหมาย Tier เสมอ ส่วนเพดาน sleeve_lev_cap = MaxLev / K^0.35 กันไม่ให้ขาเดียวกิน Margin ทั้งบัญชี",
      benchmark: "K=2: Vol 0.71x ต่อขา | K=3: Vol 0.58x ต่อขา | K=4: Vol 0.50x ต่อขา | K=5: Vol 0.45x ต่อขา",
      example: "ใน Tier Balanced (TargetVol 20%) พอร์ต 4 สินทรัพย์จะตั้งเป้าความผันผวนที่ 10.0% ต่อขาเพื่อให้ผลรวมพอร์ตเกาะแถว ~20%",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "k-0.50 vol allocation k-0.35 leverage cap sleeve sizing sqrt k portfolio risk budget"
    },
    {
      id: "dna_resolve_symbol",
      group: "audit_dna",
      term: "Single-Chart Multi-Symbol Master EA (ResolveBrokerSymbol)",
      plain: "บอท MT5 ตัวเดียวที่แปะบนกราฟใดก็ได้แต่คุมหลายสัญลักษณ์พร้อมกัน และเติม Suffix โบรกเกอร์ให้อัตโนมัติ",
      detail: "Exness และโบรกเกอร์อื่นมักเติมท้ายชื่อสัญลักษณ์ตามประเภทบัญชี เช่น m (Standard), c (Cent), .m หรือ _m ฟังก์ชัน ResolveBrokerSymbol() จะไล่ลอง Suffix เหล่านี้และสั่ง SymbolSelect() อัตโนมัติ พร้อมแยก Magic Number ด้วย InpMagicNumber + idx * 10 เพื่อกันออเดอร์ชนกันข้ามขา",
      benchmark: "เปิดดู Market Watch ให้ครบทุกสัญลักษณ์ก่อนรัน EA | แนะนำเปิดกราฟ D1 ของสินทรัพย์ที่เทรด 24/7 เช่น BTCUSD เพื่อรับ Tick ตลอดเวลา",
      example: "บนบัญชี Exness Standard ฟังก์ชันจะแปลง \"XAUUSD\" เป็น \"XAUUSDm\" และ \"BTCUSD\" เป็น \"BTCUSDm\" ให้อัตโนมัติใน OnInit()",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "resolvebrokersymbol master ea single chart multi symbol suffix exness magic number offset"
    },
    {
      id: "dna_hmr_tiered",
      group: "audit_dna",
      term: "Tiered Exness HMR Margin Caps (50 / 100 / 20)",
      plain: "เพดาน Leverage แฝงที่แยกตามประเภทสินทรัพย์อย่างเข้มงวด เพื่อจำลองช่วงข่าวแรงและตลาดหุ้นปิด",
      detail: "บน Exness ค่า Margin ขั้นต่ำช่วง HMR แตกต่างกันตามกลุ่มสินทรัพย์ โค้ด Master EA จึงกำหนด Shadow HMR แยกต่อขา: Crypto (BTCUSD/ETHUSD/XRPUSD) ใช้ 1:50, ทองคำและดัชนี (XAUUSD/USTEC/US500) ใช้ 1:100 และหุ้นสหรัฐฯ CFD (NVDA/LLY) ใช้ 1:20 เพื่อกันคำสั่งโดน Reject หรือ Stop-Out",
      benchmark: "Crypto = 1:50 | Gold & Index = 1:100 | US Stock CFD = 1:20 | Floor-round ล็อตลงเสมอและมี Auto Order-Splitter",
      example: "หากบัญชีจริงให้ 1:2000 แต่ระบบคำนวณ Lot ฝั่ง NVDA โค้ดจะบังคับคำนวณ Margin ด้วยฐาน 1:20 เพื่อสำรองเงินสดให้พอเสมอ",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "tiered exness hmr margin cap 50 100 20 stock cfd crypto metal leverage floor"
    },
    {
      id: "dna_single_stock_bias",
      group: "audit_dna",
      term: "Single-Stock Selection Bias & Earnings-Gap Risk",
      plain: "คำเตือนความโปร่งใสสำหรับพอร์ตที่มีหุ้นรายตัว (เช่น NVDA, LLY) ว่าผลอดีตอาจสูงกว่าจริงจากอคติการคัดผู้ชนะและแกปงบการเงิน",
      detail: "การคัดหุ้นที่เป็นผู้ชนะในรอบ 2018-2026 (เช่น NVDA สาย AI หรือ LLY สาย GLP-1) มีความเสี่ยง Selection/Survivorship Bias สูงกว่าดัชนีรวมหรือทองคำ นอกจากนี้หุ้นรายตัวสามารถเปิดกระโดด 10-20% ข้ามจุด Stop Loss ในวันประกาศงบได้ จึงควรเปรียบเทียบควบคู่กับพอร์ต Pure Macro ที่ไร้หุ้นรายตัวเสมอ",
      benchmark: "ควรมีพอร์ต Pure Macro เป็นแกนหลัก (BTC/ETH/XAU/USTEC) | จำกัดน้ำหนักหุ้นรายตัวไม่ให้ลากพอร์ตรวมหากเกิด Earnings Gap",
      example: "dna_ma_omni_5asset มีกำไรย้อนหลังสูงสุดในคลัง แต่ dna_ma_macro_trinity_d1 และ dna_ma_mtf_trinity_h4 ปลอด Single-Stock Bias 100%",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "single stock selection bias earnings gap risk nvda lly pure macro disclosure transparency"
    }
  ];

  const NONSTOCK_MACRO_GLOSSARY_GROUP = {
    id: "nonstock_macro",
    label: "11. Non-Stock 4-Pillar FX+Energy+Index+Crypto (4)"
  };

  const NONSTOCK_MACRO_GLOSSARY_TERMS = [
    {
      id: "fxen_four_pillar",
      group: "nonstock_macro",
      term: "4-Pillar Non-Stock Macro Portfolio (FX + Index + Energy + Crypto)",
      plain: "พอร์ตกระจาย 4 ตลาดมหภาคหลักของโลกโดยไม่ใช้หุ้นรายตัวเลย (Forex + ดัชนี + น้ำมัน Brent + คริปโต)",
      detail: "ออกแบบมาเพื่อลด Single-Stock Selection Bias และตัดความเสี่ยงงบการเงินกระโดดข้ามคืน (Earnings Gap) ให้เหลือศูนย์ โดยดึงแรงขับเคลื่อนที่ต่างกันคนละรอบเศรษฐกิจ ได้แก่ ส่วนต่างดอกเบี้ย FX (USDJPY), การเติบโตเทคโนโลยี (USTEC), อุปทานพลังงานโลก (UKOIL Brent) และรอบสภาพคล่องดิจิทัล (BTCUSD/ETHUSD)",
      benchmark: "สหสัมพันธ์เฉลี่ยใกล้ศูนย์ (+0.003 ถึง +0.014) | Diversification Ratio 1.79x ถึง 1.99x | ปีบวก 7/7 ถึง 8/9 ปี",
      example: "fxen_4pillar_core_d1 รวม USDJPY + USTEC + UKOIL + BTCUSD บน Shared Equity และได้ Dynamic Blow-Up 0.00% ทุก Tier",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "4-pillar non-stock macro forex index energy crypto usdjpy ustec ukoil brent btcusd ethusd zero stock"
    },
    {
      id: "fxen_cme_clean_fx",
      group: "nonstock_macro",
      term: "CME 6J Clean FX OHLC Proxy (ตัดบั๊ก Yahoo Spot O==C)",
      plain: "ใช้ข้อมูลสัญญาฟิวเจอร์สค่าเงินเยน CME 6J=F กลับค่า (1/P) แทนข้อมูล Yahoo Spot FX เพื่อความแม่นยำในการทดสอบย้อนหลัง",
      detail: "ข้อมูล Spot FX ฟรีบน Yahoo Finance (JPY=X) มีปัญหาโครงสร้าง Open==Close สูงถึง 21.8% ซึ่งทำให้ตัวชี้วัดและ Hard SL คลาดเคลื่อนในการจำลอง MT5 Parity เราจึงใช้ CME 6J Futures (O==C เพียง 1.4%) แปลงกลับเป็น USDJPY_CME ในขั้นตอน Backtest ส่วนไฟล์โค้ด MQL5/Preset ที่ดาวน์โหลดไปรันจริงจะแมปเป็นชื่อโบรกเกอร์ USDJPY อัตโนมัติ",
      benchmark: "O==C ลดจาก 21.8% เหลือ 1.4% | ราคาปลายปีตรงกับ Spot (162.21 เทียบ 162.38)",
      example: "เมื่อดาวน์โหลดไฟล์ .mq5 หรือ .set ของพอร์ตกลุ่ม Non-Stock Macro ช่อง InpSleeveSymbol_0 จะระบุเป็น USDJPY ทันที",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "cme 6j clean fx ohlc proxy usdjpy yahoo spot defect open close invert"
    },
    {
      id: "fxen_ukoil_don15",
      group: "nonstock_macro",
      term: "UKOIL Brent 15/8 Donchian Breakout + Vol-Spike Clamp",
      plain: "ระบบพลังงานบนน้ำมันดิบ Brent (UKOIL) ใช้เบรกกรอบ 15 วันออก 8 วัน พร้อมตัวลดน้ำหนักเมื่อความผันผวนพุ่งฉับพลัน",
      detail: "น้ำมันดิบ Brent สะท้อนตลาดพลังงานโลกได้เรียบเนียนกว่า WTI (USOIL) ซึ่งเคยติดลบเดือนเมษายน 2020 และนิ่งกว่าก๊าซธรรมชาติ (XNGUSD) ที่เคยเหวี่ยงวันเดียว 47.5% กติกา 15/8 Donchian เติมชั้นกำไร 2 ระดับเมื่อวิ่งเกิน +2.0 ATR14 (1.20 เป็น 1.65 Long / -1.10 เป็น -1.50 Short) และหดน้ำหนักเหลือ 0.75x ทันทีเมื่อ YZ10 เกิน 1.55 เท่าของ YZ60",
      benchmark: "Balanced UKOIL 15/8 โดดเด่นกว่า WTI (USOIL) และก๊าซธรรมชาติ (XNGUSD) | ใช้ Shadow HMR 1:50 สำหรับ CFD พลังงาน",
      example: "หากโบรกเกอร์อื่นไม่ได้ใช้ชื่อ UKOIL ให้แก้ค่า Input InpSleeveSymbol ของขาพลังงานเป็น XBRUSD หรือ BRENT",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "ukoil brent 15/8 donchian breakout vol spike clamp energy oil xbrusd usoil"
    },
    {
      id: "fxen_crisis_alpha_2022",
      group: "nonstock_macro",
      term: "2022 Crisis Alpha (ผลตอบแทนสวนวิกฤตดอกเบี้ยขาขึ้น)",
      plain: "ความสามารถของพอร์ตมหภาคในการทำกำไรเป็นบวกในปี 2022 ที่ทั้งตลาดหุ้นสหรัฐฯ และคริปโตร่วงหนักพร้อมกัน",
      detail: "ในปี 2022 ดัชนี Nasdaq-100 และ Bitcoin ปรับฐานแรงจากดอกเบี้ยขาขึ้น แต่พอร์ต 4 เสาหลักที่ถือ USDJPY (ได้อานิสงส์เยนอ่อน), UKOIL (พลังงานพุ่ง) และขา Short/All-Regime จาก USTEC/BTC สามารถสร้างผลตอบแทนเป็นบวกได้ตั้งแต่ +13% ถึง +38% บน Balanced และสูงสุด +97.7% บน Apex70",
      benchmark: "ปี 2022 ต้องไม่ขาดทุนหนักพร้อมตลาดหุ้น | เป้าหมาย Macro Crisis Alpha คือเป็นบวกหรือติดลบต่ำกว่าตลาดมาก",
      example: "fxen_4pillar_mtf_h4 ทำผลตอบแทนปี 2022 ได้ +38.4% (Balanced) และ +97.7% (Apex70) ด้วยสหสัมพันธ์เฉลี่ย +0.003",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "2022 crisis alpha macro bear market hedge usdjpy oil short convexity"
    }
  ];

  const OMNI_HYB_GLOSSARY_GROUP = {
    id: "omni_hyb",
    label: "12. Omni Multi-Engine Swap-Free Hybrids (4)"
  };

  const OMNI_HYB_GLOSSARY_TERMS = [
    {
      id: "omni_multi_engine",
      group: "omni_hyb",
      term: "Omni Multi-Engine Hybrid (Trend + MR + Squeeze + Crash Short)",
      plain: "รวมเครื่องยนต์เทรดคนละนิสัยไว้ในบอทไฟล์เดียว ทั้งตามเทรนด์ ย่อซื้อ/เด้งชอร์ต (Mean Reversion) ระเบิดกรอบ และชอร์ตวิกฤต",
      detail: "แทนที่จะพึ่งพา Trend Following เพียงอย่างเดียวซึ่งมักนิ่งหรือโดนสับหลอกช่วงไซด์เวย์ ระบบ Omni จะหลอมรวมสัญญาณจาก 3 แหล่งขึ้นไปในสินทรัพย์เดียวกัน เช่น บน BTCUSD D1 ผสาน 4-Layer Squeeze Trend + Dual-Hull Volatility Squeeze + Dip-Reclaim/Dead-Cat Fade MR และเมื่อรวมเข้าด้วยกันหลายสินทรัพย์จะได้ PF สูงขึ้นและ Equity R2 เรียบเนียนขึ้น",
      benchmark: "omni_5pillar_v2_d1 Balanced: CAGR 63.4%, MaxDD -20.1%, SR 1.46, DSR 99.4% | omni_7eng_h2h4d1_mtf: 5/5 ปีบวก, MC95 -39.2%",
      example: "ช่วง BTCUSD อยู่เหนือ SMA200 และย่อแรงจน RSI(2) < 12 หรือ IBS < 0.18 เครื่องยนต์ MR จะเติมน้ำหนัก +0.85 เสริมให้เครื่องยนต์ Trend โดยไม่ต้องเปิดหลายกราฟ",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "omni multi engine hybrid trend mean reversion squeeze crash short single chart btc xau ustec"
    },
    {
      id: "omni_alpha_risk_wt",
      group: "omni_hyb",
      term: "Alpha-Weighted Variance Budgeting (g_slvWt)",
      plain: "การจัดงบความผันผวนแบบถ่วงน้ำหนักรายขา (wt / L2 norm) แทนการหารเท่า เพื่อไม่ให้ขาใดขาหนึ่งกินความเสี่ยงพอร์ตเกินครึ่ง",
      detail: "จากผลทดสอบ MT5 จริงของ fxen_5pillar_allweather_d1 (mt5_audit_btcusd.json) พบว่า USTEC กินส่วนแบ่งความเสี่ยงสูงถึง 52.4% เพราะขนาดสัญญาณดิบใหญ่กว่าขาอื่น การใช้ตัวแปร risk_wt คู่กับสูตร sl_vol = TargetVol * (wt / sqrt(sum(wt^2))) และปรับขนาดสัญญาณ USTEC ให้สมดุลขึ้น ช่วยลด Risk Concentration และกด MaxDD ลงได้อย่างมีนัยสำคัญ",
      benchmark: "แก้ไขการกระจุกตัวความเสี่ยง 52.4% บน USTEC ให้สมดุลระหว่าง BTCUSD, XAUUSD, USTEC, USDJPY และ UKOIL",
      example: "ใน omni_5pillar_v2_d1 ตั้ง risk_wt = 1.15 (BTC), 1.00 (XAU), 0.95 (USTEC), 0.50 (USDJPY), 0.50 (UKOIL) เพื่อให้ขา Satellite เสริมการป้องกันวิกฤตโดยไม่เจือจางผลตอบแทนหลัก",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "alpha weighted variance budgeting g_slvwt risk_wt l2 norm risk contribution concentration ustec"
    },
    {
      id: "omni_regime_gated_mr",
      group: "omni_hyb",
      term: "Regime-Gated Mean Reversion (MR ที่กรองแนวโน้มใหญ่)",
      plain: "กฎเหล็กของ Mean Reversion: ย่อซื้อเฉพาะเหนือแนวโน้มใหญ่ และเด้งชอร์ตเฉพาะใต้แนวโน้มใหญ่ ห้ามสวนเทรนด์ตาบอด",
      detail: "การสวนราคาแบบไม่กรองเทรนด์หรือเล่น MR ดิบบน H4 อย่าง omni_btc_mr_h4_raw แม้ Win Rate สูงถึง 61.9% แต่โดนลากสวนรอบใหญ่จน Sharpe ติดลบ (-0.92) ในทางกลับกัน การเปิดโหมด MR เฉพาะทิศเดียวกับ SMA200/EMA360 หรือกรอบ CHOP>=46 & ADX<=30 บนทองคำ H2 จะเพิ่ม Expectancy และลด Drawdown ได้จริง",
      benchmark: "Blind BTC H4 MR: WR 61.9% แต่ SR -0.92 (คัดตก) | Regime-Gated USTEC/BTC MR: ช่วยดัน Sharpe และ Win Rate พร้อมกัน",
      example: "ใน omni_ustec_hybrid_d1 ระบบใช้ Connors IBS/RSI2 ย่อซื้อเหนือ SMA200 และเปิด Bear Crash Short Booster เมื่อหลุดใต้ SMA200 & EMA10 < EMA30",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "regime gated mean reversion blind mr btc h4 wr trap sma200 chop adx"
    },
    {
      id: "omni_exness_swapfree",
      group: "omni_hyb",
      term: "Exness Extended Swap-Free Asset Universe",
      plain: "จักรวาลสินทรัพย์ที่ Exness ยกเว้นค่า Swap ข้ามคืนครบทั้งหมด เพื่อให้ถือคลื่น D1/H4 ได้โดยไม่โดนดอกเบี้ยกัดกินกำไร",
      detail: "อ้างอิงหน้า Exness Help Center (สถานะปลอดสวอป): กลุ่มที่ฟรี Swap ได้แก่ FX Majors/Minors (เช่น USDJPY), โลหะมีค่าหลัก (XAUUSD, XAGUSD, XPTUSD), น้ำมัน (USOIL, UKOIL), คริปโตทั้งหมด (BTCUSD, ETHUSD) และดัชนีทั้งหมด (USTEC, US500) ส่วนหุ้นรายตัวจะถูกคิด Swap จึงคัดออกจากชุด Omni 100%",
      benchmark: "ฟรี Swap ข้ามคืนเมื่อบัญชีรักษาสถานะ Qualified | ไม่ต้องปิดหนี Swap ทุกวันเหมือน M30 ที่แพ้ Spread",
      example: "ทุกขาของ omni_5pillar_v2_d1, omni_7eng_h2h4d1_mtf และ omni_7eng_mtf_2018 อยู่ในรายการ Exness Swap-Free ทั้งหมด (และคัดตก XPTUSD แพลทินัมที่ผลทดสอบติดลบ)",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "exness extended swap free qualified xauusd btcusd ethusd ustec usdjpy ukoil xptusd zero stock"
    }
  ];

  const APEX_DNA_GLOSSARY_GROUP = {
    id: "apex_dna",
    label: "13. Apex-DNA Swap-Free Multi-Engine (4)"
  };

  const APEX_DNA_GLOSSARY_TERMS = [
    {
      id: "apex_dna_penta_quad",
      group: "apex_dna",
      term: "สถาปัตยกรรม ApexPenta / ApexQuad (Trend + Squeeze + Donchian + Sniper + Anti-Stack)",
      plain: "การรวมเครื่องยนต์หลายบทบาทไว้ในสินทรัพย์เดียว เพื่อให้ทำกำไรได้ทั้งรอบเทรนด์ แตกกรอบแคบ และจังหวะเทรนด์ทุบแรง พร้อมลดการซ้อนความเสี่ยงอัตโนมัติ",
      detail: "ถอดโครงสร้างจาก ApexPenta (XAUUSD) และ ApexQuad (BTCUSD) โดยจัดองค์ประกอบเป็นแกนเทรนด์หลัก (EMA + CHOP Gate + VolStop), TTM Squeeze บนแท่งก่อนหน้า (s=2..7 เพื่อกันข้อมูลรั่ว), Donchian + ADX หรือ Impulse Sniper และตัวคุม Anti-Stack ที่เพิ่มน้ำหนักไม้เสริมเมื่อพอร์ตว่าง (1.30x) และหรี่ลงเมื่อทบไม้ L2+ (0.55x) พร้อมตัดคำสั่งเมื่อเปิดวันหยุดและกรอง Spread",
      benchmark: "apex_btc_h2_quad Balanced: CAGR 30.71%, SR 1.16, OOS 0.70, 2xC 0.78, Pay 4.93, Skew +1.16, MDD -26.89% | apex_xau_h2_penta: SR 1.03, OOS 2.12, MC95 -35.2% | apex_eth_h4_quad: SR 0.96, Pay 5.29",
      example: "apex_btc_h2_quad (BTCUSD H2, 40,870 แท่ง) ทำ 12.19x บน Balanced (Ruin 0.00% ใน T1-T4) และ 78.27x (CAGR 59.52%, Blow 0.00%) บน Apex70 ขณะที่ apex_xau_h2_penta (XAUUSD H2, 21,902 แท่ง) ทำ Balanced 17.47% (2.24x) และ Apex70 46.90% (6.83x)",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "apex dna apexpenta apexquad trend squeeze donchian sniper anti stack btcusd h2 xauusd h2 ethusd h4"
    },
    {
      id: "apex_cme_ratio_fx",
      group: "apex_dna",
      term: "การสร้างกราฟ FX/Gold Cross จาก CME Futures Ratio (XAUAUD_CME, CHFJPY_CME) แทน Yahoo Spot",
      plain: "ใช้สัดส่วนราคาสัญญาฟิวเจอร์ส CME สองขาที่สะอาดกว่าแท่ง Spot บน Yahoo เพื่อกำจัดบั๊กแท่งแบน O==C และ Spike ช่วง Rollover",
      detail: "กราฟ Spot FX บน Yahoo (เช่น GBPJPY=X, EURJPY=X, AUDJPY=X) มีปัญหาแท่ง O==C มากกว่า 40% หลังปี 2018 จึงเปลี่ยนมาคำนวณ OHLC สัดส่วนจากคู่ CME Futures ผ่าน _ratio_ohlc_bars ได้แก่ XAUAUD_CME จาก GC=F / 6A=F (4,780 แท่ง, O==C 0.1%) และ CHFJPY_CME จาก 6S=F / 6J=F (4,781 แท่ง, O==C 0.0%) โดยตอนสร้างไฟล์ .mq5 ระบบจะ map กลับเป็นชื่อสัญลักษณ์ Exness จริง (XAUAUD, CHFJPY, USDJPY) เพื่อไม่ให้มีชื่อ _CME หลุดเข้าบอท",
      benchmark: "XAUAUD_CME D1: 4,780 แท่ง (O==C 0.1%) | CHFJPY_CME D1: 4,781 แท่ง (O==C 0.0%) | 122 ไฟล์ .mq5/.set ผ่านการตรวจ 0 _CME leaks",
      example: "ใน apex_ma_global6_d1 และ apex_ma_quad6_mtf18 ใช้ XAUAUD_CME เป็นขาเสริมทองคำต้านดอลลาร์อ่อน และใน apex_ma_penta7_mtf20 เพิ่ม CHFJPY_CME เป็นขา FX Safe-Haven Carry เพื่อช่วยประคองช่วงวิกฤตปี 2022",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "cme futures ratio xauaud_cme chfjpy_cme usdjpy_cme gc=f 6a=f 6s=f 6j=f yahoo spot o==c mql5 symbol"
    },
    {
      id: "apex_multi_horizon_donchian",
      group: "apex_dna",
      term: "Multi-Horizon Donchian Ensemble ({10,20,40,80} + CHOP Gate) บน BNBUSD/SOLUSD",
      plain: "การรวมกรอบทะลุราคา 4 ระยะเวลา (10, 20, 40 และ 80 วัน) คู่กับตัวกรองสภาวะไซด์เวย์ CHOP เพื่อลดการโดนสับหลอกและจับรอบใหญ่คริปโต",
      detail: "ปรับแนวคิด Donchian หลายช่วงเวลาเข้ากับกฎกรองแนวโน้ม EMA50 และ CHOP<=58 พร้อม Trailing Stop 3.6/2.8x ATR14 และผสาน Dual-Hull 34/89 YZ10/YZ60 Vol-Squeeze เพื่อให้ได้ Payoff Ratio สูงและ Skew บวกแรง ต่างจากการเล่น Bollinger Band Mean Reversion ดิบที่แพ้รอบกระชากแรงของเหรียญ Beta สูง",
      benchmark: "apex_bnb_d1_ens Balanced: CAGR 17.64% (4.43x), SR 0.65, OOS 0.57, 2xC 0.62, Pay 6.05, Skew +1.32, MDD -28.13%, 2021 +112.9%, 2022 +8.2%, 97 ไม้ | Apex70: 46.03% (32.04x, SR 0.79, OOS 0.76, Blow 0.00%)",
      example: "ชุดตัวสร้างเดียวกันขับเคลื่อนขาเสริม apex_sol_d1_ens (SOLUSD D1, 2,336 แท่ง) ใน apex_ma_penta7_mtf20 ขณะที่สูตรสวนกรอบดิบ myth_sol_bb20_mr_h4_raw ถูกคัดตกที่ CAGR -7.65%, SR -1.12, OOS -0.55, MDD -44.15% (748 ไม้)",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "multi horizon donchian ensemble 10 20 40 80 chop gate bnbusd solusd dual hull vol squeeze"
    },
    {
      id: "apex_mc95_guard",
      group: "apex_dna",
      term: "การกด MC P95 DD ให้ต่ำกว่า -45% ด้วย 6-7 สินทรัพย์ไร้หุ้น + True Free-Roll + Vol-Target",
      plain: "การคุมความเสี่ยงหางร้าย (Tail Risk) ของพอร์ตบอทให้ลึกไม่เกิน -45% บน Balanced ด้วยการกระจายข้ามกลุ่มสินทรัพย์และการทบไม้เฉพาะเมื่อล็อกจุดคุ้มทุนครบทุกชั้น",
      detail: "พอร์ตอ้างอิงที่มีแค่ทองและบิตคอยน์มี MC P95 DD ลึกเกิน -50% เพราะเสี่ยงซ้อนกันช่วงดึงสภาพคล่อง ชุด Apex-DNA Swap-Free จึงรวม 6-7 ขาที่ไร้หุ้นรายตัว (Crypto, Gold/XAUAUD, Index, Energy, JPY/CHF FX) ใช้การจัดงบความเสี่ยงแบบ Vol-Target พร้อม DD Brake, เปิดทบไม้แบบ True Free-Roll และบังคับใช้ตัวกรอง Spread และ Margin (50x/100x/200x) เพื่อคง Dynamic Blow-Up ที่ 0.00% ครบทุก 408 เคส (68 กลยุทธ์ x 6 ระดับ)",
      benchmark: "apex_ma_global6_d1 Bal: CAGR 71.89% (122.84x), SR 1.50, OOS 1.45, MDD -23.32%, MC95 -43.0%, R2 0.963 | apex_ma_quad6_mtf18 Bal: 61.86% (72.01x), SR 1.46, MDD -25.85%, MC95 -40.5%, Skew +1.25 | apex_ma_penta7_mtf20 Bal: 72.18% (31.26x), SR 1.64, OOS 1.59, MDD -19.73%, MC95 -36.4%, Div 2.15x, R2 0.969",
      example: "บน Apex70 ทั้ง 3 พอร์ตยังรักษา Blow-Up 0.00%: global6_d1 259.48% (86,145.29x, MDD -60.38%, Ruin 0.40%), quad6_mtf18 202.52% (18,612.67x, MDD -63.16%, Ruin 0.30%), และ penta7_mtf20 267.61% (3,818.71x, SR 1.57, OOS 1.62, MDD -53.82%, Ruin 0.10%)",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "mc p95 dd guard tail risk 6 7 assets swap free true free roll vol target blowup 0 ruin diversification"
    }
  ];

  const V2_DISCRETE_GLOSSARY_GROUP = {
    id: "v2_discrete",
    label: "14. v2.00 Discrete Multi-Ticket Apex (3)"
  };

  const V2_DISCRETE_GLOSSARY_TERMS = [
    {
      id: "v2_discrete_vs_churn",
      group: "v2_discrete",
      term: "Discrete Multi-Ticket vs Continuous Vol-Target Churn",
      plain: "การเปิดไม้แยกอิสระต่อเครื่องยนต์พร้อม Stop Loss คงที่และเลื่อนตามเทรนด์ แทนการซอยเปิด/ปิดบางส่วน (PartialClose) ทุกแท่งตามความผันผวน",
      detail: "การปรับพอร์ตแบบ Continuous Vol-Target ทำให้เกิดการตัดไม้ชนะทิ้งช่วงราคาเร่งตัวและเพิ่มจำนวนไม้ซ้ำซ้อน (เช่น QUAD6 บน MT5 จริงปั่นถึง 8,466 ไม้, PF 1.18, Payoff 1.86) สถาปัตยกรรม v2.00 เปลี่ยนมาใช้ตั๋วแยกอิสระ magic = InpMagicNumber + slvIdx*100 + engIdx*10 + (layer-1) ไร้ PartialClose และ OpenSplit rebalancing churn โดย DD Throttle ปรับขนาดเฉพาะไม้เปิดใหม่เท่านั้น",
      benchmark: "v2_ma_quad_9y Bal: CAGR +79.5% (179.6x), SR 1.40 (IS22 2.26, OO22 1.13, 2xCost 1.28), PF 1.61, Payoff 2.27, Skew +2.98, MDD -29.3%, MC95 -47.2%, 3,015 ไม้ (MedH 52h, 0% churn), CrC(XAU/USTEC) -0.515, Ruin 0.00%, Blow-Up 0.00% | Apex70: +251.1% (69,307.6x, MDD -59.3%, Blow-Up 0.00%)",
      example: "Standalone v2.00 ยังรักษา PF 1.45-1.73 และ Blow-Up 0.00%: v2_btc_h4_convex (40.7%, SR 1.12, 2xCost 1.07, PF 1.65, Pay 2.38, 1,298 ไม้), v2_xau_d1_convex (PF 1.73, Pay 2.30), v2_ustec_d1_convex (PF 1.68, MDD -15.7%), v2_xau_h4_convex (OO22 1.22, 2025 +112.0%) และพอร์ต MTF อย่าง v2_ma_trinity_mtf (MC95 -41.3%, 2025 +212.6%, Apex70 +2,323.6%) กับ v2_ma_quad_mtf (Div 1.70x, 2025 +233.7%)",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "v2.00 discrete multi ticket continuous vol target partial close churn payoff pf 3015 8466 quad trinity"
    },
    {
      id: "v2_be_choke_myth",
      group: "v2_discrete",
      term: "Premature Break-Even Choke Myth & Monotonic Chandelier + ALL-Layer Free-Roll",
      plain: "การรีบล็อก Stop Loss กันทุนเร็วเกินไป (เช่น BE+0.15xATR ที่กำไร +0.8xATR) ทำให้ Win Rate ดูสวยแต่บั่นทอนกำไรรอบใหญ่จน Payoff พัง",
      detail: "ผลทดสอบควบคุมจริงใน myth_v2_premature_be_choke พิสูจน์ว่าการรีบล็อก BE บนเครื่องยนต์เทรนด์ทำให้ถูกเขย่าหลุดก่อนรอบใหญ่ทำงาน ชุด v2.00 จึงตัดการล็อก BE ก่อนเวลาออก ใช้ Monotonic Bar-Close Chandelier Trail (PositionModify บีบแคบลงอย่างเดียว ห้ามถ่างออก) คู่กับกฎ ALL-Layer Free-Roll ที่เปิดทบไม้ L2/L3 ได้ก็ต่อเมื่อตั๋วทุกชั้นที่ถืออยู่ของ (sym, eng, side) มี SL คุ้มทุนแล้วเท่านั้น",
      benchmark: "myth_v2_premature_be_choke: CAGR +60.42%, SR 1.20, OOS(22+) 0.60, MDD -27.11%, Payoff 0.68, WR 68.6%, 4,900 ไม้ (รอบแรกที่ BE+0.15 บน base engine ร่วงเหลือ +42.0%, Payoff 0.87) | เทียบ v2_ma_quad_9y สะอาด: +79.5%, SR 1.40, OO22 1.13, PF 1.61, Payoff 2.27, 3,015 ไม้",
      example: "ตั๋วที่ล็อก Free-Roll แล้วถูกนับเป็นความเสี่ยงเปิด 0% ต่อเพดาน maxPortRisk/maxSymRisk ทำให้พอร์ตเร่งผลตอบแทนช่วงเทรนด์แรงได้โดยไม่ต้องถอดกำไรไม้นำออกก่อนเวลา",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "premature break even choke myth_v2_premature_be_choke monotonic chandelier trail all layer free roll"
    },
    {
      id: "v2_bps_swapfree_servers",
      group: "v2_discrete",
      term: "Digit-Independent Basis-Point Spread Guard & ALL-Server Exness Swap-Free",
      plain: "การกรองค่า Spread เป็นหน่วย Basis Point (bps) แทนหน่วยจุดดิบ เพื่อให้ใช้ได้ตรงกันทุกสัญลักษณ์ไม่ว่าจะมีกี่ตำแหน่งทศนิยม และคัดเฉพาะสินทรัพย์ที่มีจริงบนทุกเซิร์ฟเวอร์ Exness",
      detail: "สูตร ((ask - bid) / mid) * 10000.0 <= max_bps ช่วยแก้บั๊กเพดานจุดดิบที่เคยฆ่าออเดอร์ XAUAUD (3 digits: 900 pt เท่ากับ 1.38 bps บล็อกออเดอร์ราว 99% เหลือแค่ 11-12 ไม้) พร้อมกฎยกเลิกสัญญาณหลัง 1 แท่งไม่ให้ค้าง pending เก่า, รัน D1 ก่อน H4 ใน OnTick, และตัดน้ำหนักสัญลักษณ์ที่ไม่พร้อมใน OnInit ผ่าน g_activeWtSum",
      benchmark: "max_bps ใน v2.00: XAUUSD 6.0, BTCUSD 15.0, ETHUSD 25.0, USTEC 6.0 | HMR Caps: XAUUSD/USTEC 100x, BTCUSD/ETHUSD 50x",
      example: "พอร์ต v2.00 คัดเฉพาะ 4 สินทรัพย์ Swap-Free ไร้หุ้นที่มีอยู่จริงทุกเซิร์ฟเวอร์ Exness Standard/Pro/Raw (XAUUSD, BTCUSD, USTEC, ETHUSD) แทน XAUAUD (Spread/Swap ฆ่า), BNBUSD (ไม่มีบน Pro/Raw: 0 ไม้) และ UKOIL (SR 0.03-0.20)",
      usedIn: ["mt5-internet-lab-panel"],
      keywords: "basis point bps spread guard all server exness swap free xauusd btcusd ustec ethusd xauaud bnbusd ukoil hmr"
    }
  ];

  function registerAllRegimeGlossary() {
    if (!window.AV_QUANT_GLOSSARY) return;
    const gl = window.AV_QUANT_GLOSSARY;
    if (!Array.isArray(gl.groups)) gl.groups = [];
    if (!Array.isArray(gl.terms)) gl.terms = [];
    [ALL_REGIME_GLOSSARY_GROUP, PYRAMID_GLOSSARY_GROUP, AUDIT_DNA_GLOSSARY_GROUP, NONSTOCK_MACRO_GLOSSARY_GROUP, OMNI_HYB_GLOSSARY_GROUP, APEX_DNA_GLOSSARY_GROUP, V2_DISCRETE_GLOSSARY_GROUP].forEach((grp) => {
      if (!gl.groups.some((g) => g.id === grp.id)) {
        gl.groups.push(grp);
      }
    });
    ALL_REGIME_GLOSSARY_TERMS.concat(PYRAMID_GLOSSARY_TERMS, AUDIT_DNA_GLOSSARY_TERMS, NONSTOCK_MACRO_GLOSSARY_TERMS, OMNI_HYB_GLOSSARY_TERMS, APEX_DNA_GLOSSARY_TERMS, V2_DISCRETE_GLOSSARY_TERMS).forEach((entry) => {
      if (!gl.terms.some((t) => t.id === entry.id)) {
        gl.terms.push(entry);
      }
    });
    const total = gl.terms.length;
    CATEGORY_LABELS.glossary = `คำศัพท์ทั้งหมด (${total})`;
    document
      .querySelectorAll('[data-sg-cat="glossary"], [data-ac-sg-cat="glossary"]')
      .forEach((btn) => {
        btn.textContent = `คำศัพท์ทั้งหมด (${total})`;
      });
    const modalTitle = document.getElementById("sysguide-title");
    if (modalTitle) {
      modalTitle.textContent = `คู่มือ AlphaVault 45 ระบบ, 5 เส้นทาง & พจนานุกรม ${total} คำศัพท์`;
    }
    const acTitle = document.querySelector("#ac-sysguide-panel .panel-header h3");
    if (acTitle) {
      acTitle.textContent = `0. คู่มือครบ 45 ระบบ, 5 เส้นทาง & พจนานุกรม ${total} คำศัพท์`;
    }
    const acJump = document.querySelector('.academy-jump-pill[data-ac-jump="#ac-sysguide-panel"]');
    if (acJump) {
      acJump.textContent = `0. คู่มือ 45 ระบบ & ${total} คำศัพท์`;
    }
    document.querySelectorAll("#mt5-internet-lab-panel h4").forEach((h4) => {
      if (/พจนานุกรม\s+\d+\s+คำ/.test(h4.textContent)) {
        h4.textContent = h4.textContent.replace(/พจนานุกรม\s+\d+\s+คำ/, `พจนานุกรม ${total} คำ`);
      }
    });
  }

  function init() {
    registerAllRegimeGlossary();
    injectAcademyPanelGuides();
    renderAcademyPanel();

    document.getElementById("btn-sys-guide")?.addEventListener("click", () => openSystemGuide());
    document.getElementById("btn-cockpit-guide")?.addEventListener("click", () => openSystemGuide(detectCurrentSystemId()));
    document.getElementById("btn-factory-guide")?.addEventListener("click", () => openSystemGuide("factory"));
    document.getElementById("btn-close-sysguide")?.addEventListener("click", closeSystemGuide);
    document.getElementById("sysguide-backdrop")?.addEventListener("click", closeSystemGuide);

    document.querySelectorAll("#sysguide-cat-tabs .sg-cat-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        modalCat = btn.dataset.sgCat || "all";
        if (modalCat !== "glossary") {
          modalFocusTermId = "";
          modalReturnSysId = "";
        }
        renderModal();
        const scrollArea = document.querySelector("#sysguide-modal .sg-modal-body");
        if (scrollArea) scrollArea.scrollTop = 0;
      });
    });

    document.getElementById("sysguide-search")?.addEventListener("input", (e) => {
      modalQuery = e.target.value || "";
      renderModal();
    });

    document.querySelectorAll("#ac-sysguide-tabs .sg-cat-tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        acCat = btn.dataset.acSgCat || "playbooks";
        renderAcademyPanel();
      });
    });

    document.getElementById("ac-sysguide-search")?.addEventListener("input", (e) => {
      acQuery = e.target.value || "";
      renderAcademyPanel();
    });

    document.addEventListener("click", handleDelegatedAction);

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        const modal = document.getElementById("sysguide-modal");
        if (modal && !modal.classList.contains("hidden")) {
          e.preventDefault();
          closeSystemGuide();
        }
        return;
      }
      if (e.key === "?" && !e.ctrlKey && !e.metaKey && !e.altKey) {
        const tag = (document.activeElement && document.activeElement.tagName || "").toLowerCase();
        if (tag === "input" || tag === "textarea" || tag === "select") return;
        const otherOpen = document.querySelector(".modal-backdrop:not(.hidden), #cmd-palette-backdrop:not(.hidden), #sysguide-modal:not(.hidden)");
        if (otherOpen) return;
        e.preventDefault();
        openSystemGuide();
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
