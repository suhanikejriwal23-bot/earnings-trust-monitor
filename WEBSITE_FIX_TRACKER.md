# Website fix tracker

Updated 7 December 2026. P1 = visitors were blocked or misled, P2 = important, P3 = polish.

| # | Priority | Problem | Cause | Status |
|---|---|---|---|---|
| 1 | P1 | Live site showed Kaynes 22 instead of 25 | Cloud: old modules stayed in memory after an update | **Fixed.** The app reloads changed modules |
| 2 | P1 | Only 9 companies had accounts | Data provider restrictions | **Improved to 133**, and others are looked up when opened (no. 22) |
| 3 | P1 | "missing" shown for P/E and other ratios | No price | **Fixed.** Every gap shows its reason; empty tiles show the closest ratio that can be computed |
| 4 | P1 | No automatic prices | Exchange licence needed | **Not possible for ₹0.** Dated price, price file and year-end market value instead |
| 5 | P1 | Banks showed almost nothing | Missing data, unsupported method | **Fixed.** GNPA, NIM, CRAR and others from annual reports; regulator tests |
| 6 | P2 | Peers empty for most companies | Peer search needed Yahoo | **Fixed** where the sector has another company with accounts. Only such companies are offered |
| 7 | P2 | ROE, ROCE, margins, free cash flow, leverage not shown together | Not built | **Fixed.** Key ratios tab, 38 ratios |
| 8 | P2 | Every non-EMS company just said Not rated | Method validated on EMS only | **Improved.** Experimental score, clearly labelled, no Add / Hold / Exit |
| 9 | P2 | Adding a company meant typing 50 rows | Not built | **Fixed.** Upload the annual report PDF and the app reads it |
| 10 | P2 | A company used one source only | Not built | **Fixed.** Gaps are filled line by line when two sources agree on revenue, profit and assets |
| 11 | P2 | AI answers could outlive the data they used | Chat stored per company only | **Fixed.** Stored per company, peers and data version |
| 12 | P2 | One visitor could use up the free AI quota | No limit | **Fixed.** 15 requests a session, 120 a day for the app |
| 13 | P2 | AI did not cite documents | Sources not in its data | **Fixed.** It gets document and page for the main figures |
| 14 | P3 | Empty charts and rows | No data behind them | **Fixed** for market data, peers and statements |
| 15 | P3 | Coverage unclear | Not shown | **Fixed.** Coverage panel on Data sources, counted live |
| 16 | P3 | Blue message box | Wrong component | **Fixed** |
| 17 | P2 | Quarterly statements | Not built online | **Open** |
| 18 | P2 | Accounts for HUL, Nestlé, NTPC, L&T, M&M, LIC | Sites block downloads or files unreadable | **NTPC, L&T and M&M fixed.** HUL, Nestlé and LIC still need an upload |
| 19 | P2 | Pledge and shareholding online | NSE prohibits automated collection | **Open** |
| 20 | P3 | Phone layout | Not tested on a phone | **Open** |
| 21 | P1 | Searching "State Bank" or "Tata Consultancy" found nothing | The list holds short names (SBI, TCS) | **Fixed.** Full names are searchable too |
| 22 | P1 | Opening a company such as Reliance Power asked for an upload | No automatic source | **Fixed in part.** The app finds and reads the annual report by itself; 102 companies stored. Many others still fail |
| 23 | P1 | Automatic readings that balanced but were wrong (Eicher, Coal India, L&T and others) | Reader took a joint venture's accounts, the wrong year or the wrong unit | **Fixed.** New checks; found by comparing with Yahoo |
