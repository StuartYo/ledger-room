"use strict";
// Every string the page shows, in Traditional Chinese (default) and English. t("key", {n: 3}) fills {n}.
// One thing has one name. Chinese: 單據 照片 紙本 客戶 這一期 申報檔 統一編號 稅額 AI 紀錄. English: voucher, photo, paper,
// client, this period, tax file, tax ID, tax, AI, log. The four decisions are named in d_* only; other texts quote those.
const I18N = {
  zh: {
    // top bar, rail, menus
    navQueue: "待決定", navDocs: "全部單據", navExport: "匯出申報檔", navLog: "紀錄", navSettings: "設定",
    sample: "示範資料",
    synth: "示範資料：這一頁上的公司、統一編號、發票和收據都是程式產生的，不是真的公司或真人。",
    statusLocal: "只在這台電腦上跑",
    localTip: "照片都在這台電腦上讀，程式不會連到外面。",
    modelLoading: "讀單據的模型：載入中…", modelOn: "讀單據的模型：{m}（{d}）", modelLater: "第一次檢查時才載入讀單據的模型",
    userLocal: "本機使用者", strict: "嚴格模式", masked: "個資已遮住", shown: "個資顯示中（已記錄）",
    maskTip: "欄位、說明、匯出的檔案和紀錄裡的人名、電話、身分證號都會遮住（個資安全維護辦法第 17 條）。照片不遮。",
    unmask: "顯示個資", remask: "重新遮住", unmaskTip: "這次檢查的個資會顯示 10 分鐘。要填理由，理由會寫進紀錄。",
    logout: "登出", lang: "English", langName: "語言", privacy: "個資", account: "帳號", roleOf: "{u}・{r}",
    search: "搜尋客戶、發票號碼、檔名",
    offline: "連不到這台電腦，恢復後會自動接上。你按的決定先存在這個瀏覽器，連回來就補送。",
    inbox: "事務所和期別", clients: "客戶", allClients: "全部客戶", clientLeft: "{n} 張一定要你決定，共 {of} 張單據",

    // overview: what this is, one title, one line, the counts, the main button
    lede: "<b>Ledger Room</b> 報稅前幫你檢查發票：哪張重複、哪張不能扣稅、哪張金額不對。照片不會離開這台電腦。",
    ovMust: "{n} 張一定要你決定", ovMustSub: "決定完，才能匯出申報檔。",
    ovLook: "{n} 張建議看一下", ovLookSub: "不看也能匯出申報檔。",
    riskHeld: "這些單據上的稅共 <b>{t}</b>。",
    riskWrong: "如果直接報稅，會多扣 <b>{t}</b> 的稅。",
    riskNote: "在國稅局查到之前自己更正：補稅加利息，不罰款（稅捐稽徵法第 48-1 條）。",
    emptyTitle: "這裡還沒有單據",
    emptyInbox: "把這一期的照片或 PDF 放進 <span class='mono'>data/{set}/clients/客戶代號/年-月/</span> 資料夾，再重新整理這一頁。JPG、PNG、HEIC、PDF、TIF、WebP、BMP 都能讀。",
    noneReadTitle: "還沒有讀得到的單據", noneReadSub: "先處理下面的檔案，再重新整理這一頁。",
    openFolder: "打開發票資料夾", openFolderDone: "資料夾打開了。檔案放好以後，重新整理這一頁。",
    noRunTitle: "這一期還沒檢查", noRunSub: "按「檢查這一期」，程式會讀完每一張單據，再照稅法規則檢查一遍。",
    newDocsTitle: "有 {n} 張新單據還沒檢查", newDocsSub: "重新檢查這一期，新單據才會算進去。讀過的不會再讀一次。",
    allDoneTitle: "都決定好了", allDoneSub: "可以匯出這一期的申報檔了。",
    exportedTitle: "這一期的申報檔已經匯出", exportedSub: "{who}・{when}。之後有改決定，再匯出一次就好。",
    doneMust: "讀完了，{n} 張一定要你決定", doneLook: "讀完了，{n} 張建議看一下", doneZero: "讀完了，沒有要你決定的",

    errTitle: "這次檢查沒有跑完",

    intTitle: "上次檢查在第 {i} / {n} 張停了", intSub: "可能是電腦重開或程式關掉了。已讀完的 {d} 張不會不見。",

    runBtn: "檢查這一期", recheck: "重新檢查",
    startReview: "開始決定", exportBtn: "匯出申報檔",
    onlyAdmin: "只有管理員可以開始檢查",
    carried: "上次決定過、問題也一樣的 {n} 張，沿用上次的決定。",
    lgAll: "張讀完", lgMust: "張一定要你決定", lgLook: "張建議看一下", lgReady: "張沒問題", lgAgent: "其中 {n} 張是 AI 再查一次後沒問題", lgDone: "張已決定",
    metaLast: "上次檢查：{when}", history: "以前的檢查", periodErr: "電子發票沒有一起核對：{e}",
    unreadTitle: "有 {n} 個檔案讀不到，請先處理", unreadMore: "還有 {n} 個，全部列出", unreadShow: "看是哪些", unreadHide: "收起",
    pageOf: "第 {p} 頁，共 {n} 頁",
    unreadHeld: "檢查後會列在「待決定」，不會漏掉。", unreadLost: "這個檔案不會出現在檢查結果裡。",
    unreadWhy_type: "不是圖片或 PDF", unreadFix_type: "如果是單據，請另存成 PDF 或 JPG 再放進來；壓縮檔要先解開。",
    unreadWhy_place: "放錯資料夾", unreadFix_place: "請移到「clients／客戶代號／年-月」資料夾裡，不要放在外面，也不要再多包一層。",
    unreadWhy_damaged: "檔案壞了，或還沒複製完", unreadFix_damaged: "先用電腦打開看看；打不開就重新複製、重新掃描或重拍一張。",
    unreadWhy_password: "PDF 有密碼", unreadFix_password: "用密碼打開後，另存一份沒有密碼的 PDF，換掉這個檔案。",
    unreadWhy_no_pages: "PDF 裡面沒有任何一頁", unreadFix_no_pages: "請重新掃描，或重新下載一次。",
    unreadWhy_too_big: "圖片太大，打不開", unreadFix_too_big: "拍照請改用 1200 萬像素，掃描請改用 300 dpi，再放一次。",
    unreadWhy_cannot_open: "檔案現在打不開", unreadFix_cannot_open: "可能有別的程式正在用它，或還沒從雲端下載完。關掉那個程式或等下載完，再重新整理這一頁。",
    unreadWhy_no_heic: "這台電腦還沒裝讀 HEIC 的元件", unreadFix_no_heic: "請負責安裝的人補裝 pillow-heif；或在 iPhone 的「設定、相機、格式」選「最相容」，之後拍的就是 JPG。",
    unreadWhy_no_pdf: "這台電腦還沒裝讀 PDF 的元件", unreadFix_no_pdf: "請負責安裝的人補裝 pypdfium2；或把 PDF 每一頁另存成 JPG。",

    // progress of a running check
    loadingModel: "正在準備，第一次會比較久", keepWindow: "請不要關掉黑色視窗。", queued: "前一次檢查還沒跑完，排隊中…",
    progTitle: "正在檢查這一期", progMain: "第 {i} / {n} 張",
    progAgent: "AI 正在再查一次有問題的單據：第 {i} / {n} 張", progAgentRead: "{n} 張都讀完了", progEta: "大約還要 {m} 分鐘", progEtaS: "不到 1 分鐘",
    progPer: "每張約 {s} 秒", progFail: "{n} 張讀不到，會請你看", progCached: "沿用上次讀到的內容",
    progLeave: "可以關掉這一頁，回來會自動接上。",

    // the model on this computer (/api/status model_state), stopping and reading again
    mdlLoading: "模型載入中，已經過 {s} 秒。第一次通常要 1 分鐘左右，示範資料和讀過的單據現在就能看。",

    mdlNone: "這台電腦還沒有模型，新的單據讀不了。示範資料和讀過的單據照常能看。", mdlFailed: "模型沒有載入成功",
    stopBtn: "停止", stopping: "正在停，手上這張讀完就停…",
    stopTitle: "停在第 {i} / {n} 張", stopSub: "讀完的 {d} 張都留著，接著讀不用重來。",
    errResumeSub: "讀完的 {d} 張都留著。原因：{e}", resumeBtn: "接著讀",
    progToRead: "要讀 {r} 張，其他 {c} 張用上次讀到的內容", progNoneToRead: "{n} 張都讀過了，直接照規則檢查",
    rereadAll: "全部重新讀", rereadAllTip: "每一張都再讀一次，不用上次讀到的內容。",
    rereadOne: "重新讀這張", rereadOneTip: "只有這張再讀一次，其他的用上次讀到的內容。",
    boxBadTitle: "這個收件匣的設定要先修正", boxBadSub: "修好存檔後，重新整理這一頁。其他收件匣不受影響。",

    // the queue
    tabTodo: "待決定", tabDone: "已決定",
    byPriority: "重要的先看", byReason: "同樣問題放一起",
    thClient: "客戶", thNo: "發票號碼", thWhy: "哪裡有問題", thTotal: "總計", thTax: "稅額", thSug: "建議", thDecision: "決定",
    grpMust: "一定要你決定", grpLook: "建議看一下・不看也能匯出",
    decideAll: "整組決定…", collapse: "收合", expand: "展開",
    listEmpty: "放進照片、檢查完，有問題的單據會列在這裡。", listWait: "檢查完，有問題的單據會列在這裡。",
    listNotRun: "還沒檢查。按上面的「檢查這一期」，有問題的單據會列在這裡。",
    noTodo: "沒有要決定的單據。", noDone: "還沒有決定過的單據。",
    noMatch: "沒有符合「{q}」的單據。",
    must: "一定要你決定", should: "建議看一下", sugPaper: "先看紙本",
    decidedBy: "{who}・{when}", saving: "儲存中…",

    // right column of the overview
    chkHead: "匯出前",
    chkReadOk: "單據都讀過了", chkReadSkip: "另外有 {n} 個檔案讀不到，列在上面",
    chkNone: "這一期還沒檢查", chkNew: "有新單據還沒檢查", chkRun: "檢查中：{i} / {n}", chkAgent: "AI 再查一次：{i} / {n}", chkReadSub: "檢查完才能匯出",
    chkDecOk: "一定要你決定的都好了", chkDecNo: "還有一定要你決定的單據", chkDecSub: "決定完才能匯出",
    chkLogOk: "紀錄完整", chkLogOkSub: "沒有人改過紀錄", chkLogBad: "紀錄被動過", chkLogBadSub: "到「紀錄」頁看是哪一筆",
    chkLogNone: "還沒有決定的紀錄", chkLogNoneSub: "第一個決定會開始記",
    chkExpOk: "已匯出（{when}）", chkExpOkSub: "{who}。之後有改決定，要再匯出一次", chkExpNo: "還沒匯出", chkExpNoSub: "匯出後交給記帳士看過再申報",

    // the review screen
    revLeft: "剩 {n} 張", pos: "第 {k} 張，共 {n} 張",
    whyMust: "一定要你決定", whyLook: "建議看一下", also: "另外",
    reasonLaw: "理由與法條", dWhy: "原因", dLaw: "依據", dEvidence: "照片上的字", dCheck: "怎麼決定",
    decideLbl: "按一個鍵決定", decidePaper: "先看照片，再按一個鍵決定",
    d_confirm: "照這樣報", d_nondeductible: "不能扣稅", d_exclude: "這張不報", d_defer: "留到下期",
    d_confirm_sub: "紙本和讀到的數字一樣", d_nondeductible_sub: "會進申報檔，但稅不扣", d_exclude_sub: "重複、作廢、不是這家的", d_defer_sub: "這期先不報",
    d_confirm_tip: "紙本和讀到的一樣：照現在的數字放進申報檔", d_nondeductible_tip: "放進申報檔，但這張的稅不扣（扣抵代號 3）",
    d_confirm_exp: "看過沒問題，當費用", d_nondeductible_exp: "當費用，不進申報檔",
    d_confirm_plat: "平台檔案不用改", d_nondeductible_plat: "平台檔案裡改成不扣稅", d_exclude_plat: "從平台檔案拿掉", d_defer_plat: "這期先從平台檔案拿掉",
    d_exclude_tip: "這張不放進申報檔（重複、作廢、不是這家客戶的）", d_defer_tip: "這一期先不報，留到下期再扣稅（營業稅法施行細則第 29 條）",
    decidedAs: "已決定：{d}", change: "改決定",
    showAll: "顯示全部欄位", showKey: "只看有問題的欄位",
    askPaper: "請看紙本確認", readOnceTip: "兩種讀法只有一種讀到這個字",
    zoomIn: "放大", zoomOut: "縮小", fit: "符合視窗", openOriginal: "開原圖", back: "回到清單", prev: "上一張", next: "下一張",
    photoLoading: "照片載入中", photoFail: "照片沒有載入", photoRetry: "再試一次", photoWait: "等照片出來再決定", photoFailHelp: "還是不行，就換一張照片放回資料夾，再重新檢查。",
    photoFailUnread: "這個檔案打不開，所以沒有照片。可以照手上的紙本把右邊填上，或把檔案修好再檢查一次。",
    stakeTax: "稅額 {t}", stakeSame: "同一張：{d}",
    viewNone: "這張沒問題。", viewNotRun: "這張還沒檢查。", notRead: "還沒讀。",
    einvTitle: "電子發票・從財政部平台下載",
    einvNoPhoto: "這一筆是從財政部平台下載的電子發票資料，沒有照片。需要時到平台查明細。", einvFields: "平台下載的資料，不用讀。",
    sameVoucher: "可能是同一張",
    // filing amounts that do not add up: asked once more before they go into the tax file
    amMissing: "{f}沒讀到，照紙本填上。", amSum: "銷售額 {n} 加稅額 {x} 是 {s}，不是總計 {t}。", amFive: "稅額 {x} 不是銷售額 {n} 的 5%。",
    amAsk: "確定照這個數字報稅？紙本就印錯的話，先選「留到下期」，問記帳士。", amBack: "回去改", amGo: "照這個數字報",
    ubnAsk: "紙本就這樣印的話，先問記帳士。確定照這個號碼報？", ubnGo: "照這個號碼報",
    artTitle: "這張的稅，確定可以扣？", artAsk: "請客、送禮、員工福利，公司付的錢也不能扣。買來賣的，或做生意要用到的才可以。申報檔會註明是審核的人確認過的。", artGo: "不是請客送禮，可以扣", artAskCar: "買小客車的稅不能扣。公司用車的修理和保養可以扣，車行買來賣的車、租車業出租的車也可以。申報檔會註明是審核的人確認過的。", artGoCar: "是修理費，或買來賣、出租的，可以扣", artBack: "不確定，回去選",

    // fields
    f_doc_type: "類型", f_invoice_no: "發票號碼", f_date: "日期", f_invoice_period: "發票月份", f_seller_name: "賣方",
    f_seller_ubn: "賣方統一編號", f_buyer_name: "買方", f_buyer_ubn: "買方統一編號", f_items: "品項", f_net: "銷售額",
    f_tax: "稅額", f_total: "總計", f_note: "備註", f_category: "類別（AI 判斷）", f_tax_type: "課稅別",

    // decisions: toasts, group decisions
    toastOne: "{c}：{d}", toastGroup: "{n} 張決定為「{d}」", toastUndone: "已復原 {n} 張", undo: "復原", taken: "已收回決定",
    paperHint: "先看左邊照片。右邊的字讀錯了，點一下就能改。",
    paperHintNeed: "標「還缺這一格」的，照紙本填上，才能放進申報檔。",
    paperHintDemo: "示範模式不能改字。照片和右邊的數字一樣，照平常決定；不一樣，先按 4。",
    paperHintNeedDemo: "有一格沒讀到，平常照紙本補上就能報。示範模式不能改字，先按 4。",
    paperHintUbn: "如果紙本上的統一編號就是錯的，先問記帳士再決定。",
    paperHintDup: "先看兩張照片是不是同一張。是同一張，就留一張，另一張選「這張不報」；真的買了兩次，選「照這樣報」。",
    sugTag: "建議", sugTip: "依這個問題，記帳士通常會這樣決定；要不要照做由你決定",
    recheckClear: "改完重新檢查，這張沒問題了，會照規則放進申報檔。", nextDoc: "下一張",
    // correcting a field read wrong
    fEditTip: "讀錯了？點一下改（或按 C）", fSave: "儲存", fCancel: "取消", fRevert: "還原",
    fCorrected: "人改過", fCorrectedTip: "{who} 對照紙本改的・原本讀到 {old}", fWas: "原本讀到", fWasNone: "原本沒讀到",
    fSaved: "{f}改成 {v}・已重新檢查", fReverted: "{f}還原成讀到的 {v}", fSame: "跟原本一樣，沒有改",
    fEmpty: "（空白）", fInputAria: "改{f}", fNeed: "還缺這一格", again: "。另外有 {n} 張要重新決定", needsPaperOf: "{f}要對照紙本", fPickType: "請選類型",
    fErr_amount: "金額要是整數，例如 4652 或 4,652", fErr_invoice_no: "發票號碼是 2 個英文字母加 8 個數字，例如 AB12345678",
    fErr_ubn: "統一編號是 8 個數字", fErr_date: "日期寫成 2026-09-14 或 115/09/14", fErr_field: "這一欄不能在這裡改",
    fErr_doc_type: "類型請從清單裡選", fErr_voucher_no: "票號最多 10 個英文字母或數字", fErr_customs_no: "繳納證號碼是 14 個英文字母或數字",
    fErr_format: "格式不對", fErrNet: "沒有存進去（連不到這台電腦），請再試一次",
    editHint: "有底線的字可以點來改，也可以按 C。",
    boxMoved: "（人改過）",
    miniHide: "收起清單", miniShow: "展開清單",
    ev_run_start: "開始檢查", ev_doc_read: "讀單據", ev_exception: "找到問題", ev_run_end: "檢查結束", ev_run_done: "檢查完成",
    ev_run_failed: "檢查沒跑完", ev_run_stopped: "檢查停下來了", ev_review: "決定", ev_correct: "改欄位", ev_review_carried_over: "沿用上次決定", ev_export: "匯出", ev_export_media_csv: "匯出申報檔",
    ev_export_summary_csv: "匯出收據合計", ev_view_result: "看檢查結果", ev_view_audit_log: "看檢查紀錄", ev_view_oplog: "看操作紀錄",
    ev_login: "登入", ev_login_failed: "登入失敗", ev_login_locked: "登入鎖定", ev_logout: "登出", ev_denied: "拒絕存取", ev_unmask: "顯示個資",
    ev_server_start: "程式啟動", ev_encryption_check: "加密檢查", ev_purge_start: "開始清除", ev_purge_file: "清除檔案", ev_purge_end: "清除完成",
    ev_log_tail_broken: "紀錄最後不完整", ev_cached: "沿用",
    gdTitle: "整組決定：{r}", gdBody: "這一組有 {n} 張還沒決定。每一張都會用你的名字寫進紀錄，按「復原」可以收回。",
    gdPaper: "這一組另外有 {n} 張要看紙本，不能整組決定，請一張一張看。", gdOnlyPaper: "這一組要看紙本，不能整組決定，請一張一張看。",
    gdPick: "全部決定為", gdGo: "決定這 {n} 張", gdMore: "還有 {n} 張", saveFail: "這個決定沒有存進去：{e}",
    gdMissing: "另外 {n} 張要一張一張看：還缺欄位，或要先說明稅為什麼可以扣",
    // /api/review refuses to file it (409): e.body.code
    dErr_missing_fields: "還沒補齊：{f}。照紙本補上才能報",
    dErr_period: "這個日期不能在這一期報。日期讀錯了就改；沒讀錯，比這一期晚的選「留到下期」，超過十年的選「這張不報」",
    dErr_void: "電子發票平台上寫這張已經作廢，不能報，選「這張不報」。發票號碼讀錯了就改", dErr_buyer: "買方統一編號不是這家客戶的，不能報。讀錯了就照紙本改；是別家公司的，選「這張不報」；號碼印錯的，選「留到下期」，先問記帳士",
    dErrDemo: "示範模式不能改字，先按 4。",
    dErr_zero_tax: "稅額是 0，還不能放進申報檔。紙本有印稅額就填上；真的是免稅或零稅率，選「這張不報」，另外人工輸入",

    // key bar
    kMove: "上下張", kDecide: "決定", kOpen: "打開", kGroup: "同樣問題放一起", kDecideGroup: "整組決定", kSearch: "搜尋",
    kUndo: "復原", kBack: "回清單", kReason: "理由與法條", kFields: "全部欄位", kChange: "改決定",
    kEdit: "改欄位", kAccept: "照建議決定", kFix: "改有問題的欄位", kList: "收起／展開清單",
    // all vouchers
    docsTitle: "全部單據", docsSub: "{n} 張・{m} 家客戶", st_READY: "這期要報", st_HOLD: "還沒決定", st_NOT_IN_FILE: "不用逐張報", st_OUT: "這期不報", st_PLATFORM: "電子發票平台", noEx: "沒問題",

    // logs
    logTitle: "紀錄", auditHead: "檢查紀錄", auditSub: "這次檢查讀了哪些單據、找到哪些問題",
    logAdmin: "檢查紀錄和操作紀錄只有管理員看得到。", logNone: "還沒有檢查。", howVerified: "技術說明",
    logPlain: "每個動作都有記錄。有人偷改，這裡會顯示紅字。",
    logExplain: "每讀一張、每找到一個問題都記一筆：照片的 SHA-256 指紋、用的模型和硬體。每筆都連著上一筆的雜湊值，並用操作金鑰簽章（金鑰放在資料夾以外）。沒有金鑰的人改、插、刪任何一筆都查得出來；同時拿到硬碟和金鑰的人擋不住。對應記帳業個資安全維護辦法第 19 條（使用紀錄與軌跡資料至少保存五年）。",
    logRead: "每張都用兩種方法各讀一次", logModel: "讀單據的模型：{m}", metaRunBy: "由 {u} 執行", logPeriod: "電子發票 {e} 張、紙本 {p} 張",
    opHead: "操作紀錄", opSub: "誰登入、檢查、看過、匯出、做了什麼決定",
    lt_seq: "#", lt_time: "時間", lt_event: "動作", lt_doc: "單據", lt_detail: "內容", lt_hash: "雜湊值", lt_user: "使用者",
    v_broken: "第 {n} 筆之後的紀錄被動過，前後接不起來", v_mac: "第 {n} 筆之後的紀錄被人改過，簽章不對",
    v_tail: "紀錄最後少了幾筆，可能被刪掉", v_unsigned: "沒有人改過紀錄（{n} 筆）。這次檢查比較早，當時還沒有簽章。",
    v_ok: "沒有人改過紀錄（{n} 筆）", v_nokey: "沒有發現改動（{n} 筆），但這台電腦找不到操作金鑰，沒辦法完全確定",

    // dialogs
    confirmRunTitle: "檢查這一期", confirmRunBody: "要檢查 <b>{n}</b> 張單據（{m} 家客戶）。讀過的不會再讀一次。",
    confirmRunEta: "大約 {min} 分鐘（每張約 {s} 秒）。", confirmRunLeave: "可以關掉這一頁，回來會自動接上。但不要關掉黑色視窗。",
    start: "開始檢查", cancel: "取消", close: "關閉",
    confirmExpTitle: "匯出這一期的申報檔",
    expReady: "這期要報", expNonded: "其中不能扣稅", expExclude: "這張不報", expDefer: "留到下期", expNotIn: "本來就不用逐張報", expPlat: "在電子發票平台的檔案裡",
    expHold: "還沒決定", expNote: "這個檔案要先給記帳士看過，不能直接拿去報稅。",
    expAgain: "這一期 {when}已由 {who} 匯出過，再匯出會產生新的檔案。", expXlsx: "匯出 Excel 檔", expCsv: "改用 CSV 檔", expCsvWhy: "別的程式要匯入時才用；用 Excel 打開 CSV，號碼開頭的 0 會不見。", expSummary: "另外下載：免用統一發票收據的合計（401 申報書用）",
    expLocked: "還有 {n} 張一定要你決定。決定完才能匯出。", expNoRun: "這一期還沒檢查，沒有東西可以匯出。",
    loginTitle: "登入 Ledger Room", loginSub: "請向事務所管理員索取帳號。", user: "帳號", password: "密碼", signIn: "登入",
    loginFail: "登入失敗",
    unmaskAsk: "為什麼需要看這次檢查的個資？（理由會寫進紀錄）", notAllowed: "沒有權限",
    foot: "法條連到全國法規資料庫（law.moj.gov.tw）和財政部財政資訊中心。",
    justNow: "剛剛", minAgo: "{n} 分鐘前", hrAgo: "{n} 小時前", dayAgo: "{n} 天前",
    titlePending: "（{n}）待決定・Ledger Room",
    // demo mode: synthetic sample inboxes only, nothing on record
    demoStart: "先玩玩看，不會存檔", demoTitle: "示範模式",
    demoTip: "用這份示範資料，把決定和匯出整個做一遍。決定只留在這個分頁，不會存檔。",
    demoLine: "決定只留在這個分頁，不會存檔。匯出的檔案也會標明是示範。",
    demoFill: "其餘 {n} 張照建議決定", demoFillPaper: "其餘 {n} 張照建議決定，另外 {m} 張要看紙本", demoPaperLeft: "剩下 {m} 張要看紙本", demoDefer: "這 {m} 張先留到下期",
    demoEnd: "結束示範", demoUser: "示範",
    demoOn: "已進入示範模式：接下來的決定不會存檔", demoOff: "已結束示範，接下來的決定會存檔",
    demoFilled: "{n} 張已照建議決定（只在示範）", demoDeferred: "{n} 張先留到下期（只在示範）",
    demoNoEdit: "示範模式不能改欄位，按 1 到 4 決定。",
    demoEndTitle: "結束示範？", demoEndBody: "這次試的 {n} 個決定不會留下。", demoEndStay: "繼續示範", demoNoAgent: "示範模式不能改 AI 的結果，請先結束示範", demoNoRun: "示範模式不能重新檢查，請先結束示範",
    demoOffer: "想先看匯出結果？用示範模式走一遍，不會存檔。",
    demoExportedTitle: "示範的申報檔已經匯出", demoExportedSub: "沒有存檔。可以重來一次，或結束示範。",
    confirmExpTitleDemo: "匯出示範的申報檔", expGoDemo: "匯出示範檔",
    expNoteDemo: "示範檔和正式的申報檔用同一套規則，但不會存檔，檔名標明 DEMO，個資一律遮住。",
    expFail: "匯出失敗，請再試一次",
    // the result screen
    resTitle: "申報檔匯出完成", resTitleDemo: "示範的申報檔匯出完成",
    resSub: "檔案列出全部 {n} 張，這期要報的有 {r} 張。{d} 張照你的決定。先給記帳士看過，不能直接拿去報稅。（{who}・{when}）",
    resSubDemo: "檔案列出全部 {n} 張，這期要報的有 {r} 張。{d} 張照你的決定。這是示範，沒有存檔。",
    resAgain: "重來一次", resLog: "看紀錄", resBack: "回到待決定", resOpen: "看匯出結果",
    resFiles: "檔案", resCounts: "張數", resPreview: "檔案內容", resPrevSub: "共 {n} 列，欄位照國稅局的進項媒體申報檔排",
    resLines: "{n} 列", resXlsxNote: "申報檔（Excel，給記帳士看）", resMediaNote: "同一份資料（CSV，給別的程式匯入）", resSummaryNote: "免用統一發票收據的合計（401 申報書用）", resDownload: "下載",
    pvClient: "客戶", pvInv: "發票號碼", pvDate: "日期", pvCodes: "格式・扣抵代號", pvTax: "稅額",
    pvTotal: "總計", pvStatus: "結果", pvDecision: "決定", pvRule: "照規則",
    // the second look by an AI (the agent): AI checks, code verifies, a person signs
    tabAgent: "AI 查過沒問題", agentShort: "AI 查過，程式驗過",
    agentOn: "再查一次的 AI：{m}（{d}）", agentLater: "再查一次的 AI：{m}，第一次檢查時載入", agentMem: "顯示卡記憶體 {g} GB",
    metaAgent: "AI（{m}）再查了 {n} 張有問題的單據，程式驗過 {v} 張",
    metaAgentSplit: "其中 {a} 張沒問題了，{b} 張還有別的問題要你決定", metaAgentAllClear: "全部沒問題了",
    metaAgentNoneClear: "但都還有別的問題要你決定", metaAgentRejected: "{r} 張被人退回", metaAgentSep: "；",
    metaAgentReplay: "沿用之前 AI 再查的紀錄：查了 {n} 張，程式這次重新驗過 {v} 張", metaAgentNone: "這次沒有要 AI 再查的單據",
    noAgentList: "這次沒有 AI 查過、程式也驗過的單據。",
    thAgentDid: "AI 改了什麼", thAgentHow: "程式怎麼驗",
    agTitle: "AI 查了什麼", agSumVerified: "AI 查過、程式驗過，不用你決定", agSumHeld: "AI 查過，但程式沒驗過，請你決定",
    agSumError: "AI 沒有跑完，請你決定", agSumOverridden: "沒有用 AI 的結果",
    agStep1: "AI 看了哪裡", agStep2: "程式驗了什麼", agStep3: "結果",
    agTool_zoom: "放大重讀", agTool_calc: "驗算金額", agTool_ubn_check: "檢查統一編號", agTool_history: "查同客戶的其他單據",
    agTool_platform: "查電子發票平台", agTool_finish: "提出建議", agTool_bad: "看不懂的回覆",
    agZoomRead: "程式讀到：{t}", agZoomNone: "程式沒讀到字", agZoomFail: "放大的範圍不對",
    agCalcOk: "對得起來", agCalcBad: "對不起來", agCalcPart: "數字不齊，沒辦法驗",
    agUbnOk: "{u} 是對的", agUbnBad: "{u} 不對", agUbnNot8: "不是 8 個數字",
    agHistHit: "賣方統一編號 {u} 在其他 {n} 張單據確認過", agHistNone: "同名的賣方沒有確認過的單據",
    agHistInvSame: "同一個號碼也在：{d}", agHistInvNone: "這個號碼沒出現在其他單據",
    agPlatHit: "平台有這張：賣方統一編號 {u}、銷售額 {n}、稅額 {t}", agPlatMiss: "平台上沒有這張", agPlatNone: "這家客戶沒有平台資料",
    agPropose: "建議 {l}", agProposeNone: "沒有提出要改的", agNeedHuman: "留給人看：{l}", agNoProposal: "AI 沒有提出要改的",
    agConfirmF: "確認{f}", agConfirmV: "確認 {v}",
    "agEv_crop-ocr": "放大後程式讀到一樣的字", "agEv_page-ocr+first-reader": "整頁再讀有這些字，第一次讀到的也一樣",
    agEv_arithmetic: "銷售額＋稅額＝總計、稅額是 5%，另外兩個數字已確認", "agEv_total-label-line": "在印著「總計」的那一行",
    agEv_history: "同一賣方的其他單據確認過", agEv_platform: "電子發票平台資料",
    "agEvS_crop-ocr": "放大重讀", "agEvS_page-ocr+first-reader": "整頁再讀", agEvS_arithmetic: "金額驗算",
    "agEvS_total-label-line": "總計那一行", agEvS_history: "其他單據", agEvS_platform: "平台資料",
    agRefused: "不採用", agWhy_format: "格式不對", "agWhy_ocr-other-party": "照片上這是另一方的統一編號",
    "agWhy_same-as-other-party": "跟另一方的統一編號相同", "agWhy_no-independent-source": "只有 AI 這樣說，找不到其他根據",
    "agWhy_amounts-do-not-add-up": "改完金額還是對不起來",
    agResVerified: "重新檢查後沒問題了，照規則放進申報檔，不用你決定。",
    agResHeld: "還有沒驗過的字或別的問題，請你決定", agResError: "AI 執行出錯，請你決定。",
    agResOverridden: "{who} 沒有用 AI 的結果：這張回到第一次讀到的內容，等你決定。",
    agSecs: "{s} 秒", agSteps: "{n} 步", agReplayed: "之前的紀錄，程式重新驗過", agRule: "驗證規則 {v}",
    agHeldWas: "原本的問題", agDecided: "AI 查過、程式驗過，照規則放進申報檔",
    agReject: "不用 AI 的結果", agRestore: "恢復 AI 的結果",
    agRejected: "沒有用 AI 的結果，這張回到待決定", agRestored: "已恢復 AI 的結果",
    fAgent: "AI 建議・程式驗過", fAgentTip: "第一次讀到 {old}・AI 建議 {v}・程式用{ev}驗過", fAgentTipSame: "第一次讀到 {old}・AI 確認沒讀錯・程式用{ev}驗過",
    agSt_verified: "程式驗過", agSt_held: "請人決定", agSt_error: "出錯",
    ev_agent_check: "AI 再查一次", ev_agent_override: "AI 的結果", agOver_reject: "不用", agOver_restore: "恢復",
  },
  en: {
    navQueue: "To decide", navDocs: "All vouchers", navExport: "Export the tax file", navLog: "Log", navSettings: "Settings",
    sample: "Sample data",
    synth: "Sample data: every company, tax ID, invoice and receipt on this page was generated by code. No real businesses or people.",
    statusLocal: "On this computer",
    localTip: "The photos are read on this computer. The app connects to nothing outside.",
    modelLoading: "Model that reads the vouchers: loading…", modelOn: "Model that reads the vouchers: {m} ({d})", modelLater: "The model that reads the vouchers loads on the first check",
    userLocal: "local user", strict: "strict", masked: "Personal data hidden", shown: "Personal data shown (logged)",
    maskTip: "Names, phone numbers and ID numbers are hidden in the fields, explanations, exported files and the log (safeguard regulation Art. 17). Photos are not covered.",
    unmask: "Show personal data", remask: "Hide it again", unmaskTip: "Shows personal data for this check for 10 minutes. You give a reason; it goes into the log.",
    logout: "Log out", lang: "中文", langName: "Language", privacy: "Personal data", account: "Account", roleOf: "{u} · {r}",
    search: "Search client, invoice no., file",
    offline: "Can't reach this computer. It reconnects by itself; your decisions are kept in this browser and sent when it's back.",
    inbox: "Firm and period", clients: "Clients", allClients: "All clients", clientLeft: "{n} need your decision, out of {of} vouchers",

    lede: "<b>Ledger Room</b> checks your invoices before you file: which are duplicates, which tax you can't claim, which amounts are wrong. The photos never leave this computer.",
    ovMust: "{n} need your decision", ovMustSub: "Decide these, then you can export the tax file.",
    ovLook: "{n} are worth a look", ovLookSub: "You can export the tax file without looking.",
    riskHeld: "The tax on them comes to <b>{t}</b>.",
    riskWrong: "Filed as they are, you would claim <b>{t}</b> too much tax.",
    riskNote: "Corrected before the tax office asks: tax plus interest, no fine (Tax Collection Act Art. 48-1).",
    emptyTitle: "No vouchers here yet",
    emptyInbox: "Put this period's photos or PDFs in the <span class='mono'>data/{set}/clients/CLIENT/YYYY-MM/</span> folder, then reload this page. JPG, PNG, HEIC, PDF, TIF, WebP and BMP can be read.",
    noneReadTitle: "No voucher can be read yet", noneReadSub: "Fix the files below first, then reload this page.",
    openFolder: "Open the voucher folder", openFolderDone: "The folder is open. Once the files are in it, reload this page.",
    noRunTitle: "This period has not been checked", noRunSub: "Press “Check this period”: the app reads every voucher, then checks them against the tax rules.",
    newDocsTitle: "New vouchers not checked yet: {n}", newDocsSub: "Check this period again to include them. Vouchers already read are not read again.",
    allDoneTitle: "Everything is decided", allDoneSub: "You can export this period's tax file.",
    exportedTitle: "This period's tax file is exported", exportedSub: "{who} · {when}. If you change a decision, export again.",
    doneMust: "All read. {n} need your decision", doneLook: "All read. {n} are worth a look", doneZero: "All read. Nothing needs your decision",
    errTitle: "This check did not finish",

    intTitle: "The last check stopped at voucher {i} of {n}", intSub: "The computer restarted or the app was closed. Vouchers already read are kept: {d}.",

    runBtn: "Check this period", recheck: "Check again",
    startReview: "Start deciding", exportBtn: "Export the tax file",
    onlyAdmin: "Only an admin can start a check",
    carried: "Decision kept from last time, because the problems are the same: {n}.",
    lgAll: "read", lgMust: "need your decision", lgLook: "worth a look", lgReady: "no problem", lgAgent: "{n} of them after a second look by AI", lgDone: "decided",
    metaLast: "Last check: {when}", history: "Earlier checks", periodErr: "E-invoices were not checked together with these: {e}",
    unreadTitle: "{n} files cannot be read; fix these first", unreadMore: "{n} more: list them all", unreadShow: "Show them", unreadHide: "Hide",
    pageOf: "page {p} of {n}",
    unreadHeld: "The check will list it under To decide, so it is not lost.", unreadLost: "This file will not appear in the check.",
    unreadWhy_type: "Not a picture or a PDF", unreadFix_type: "If it is a voucher, save it as a PDF or JPG and add that; unpack zip files first.",
    unreadWhy_place: "In the wrong folder", unreadFix_place: "Move it into clients / CLIENT / YYYY-MM: not above that folder, and not in another folder inside it.",
    unreadWhy_damaged: "Damaged, or still being copied", unreadFix_damaged: "Try opening it on this computer. If it will not open, copy, scan or photograph it again.",
    unreadWhy_password: "The PDF has a password", unreadFix_password: "Open it with the password, save a copy without one, and replace this file.",
    unreadWhy_no_pages: "The PDF has no pages", unreadFix_no_pages: "Scan or download it again.",
    unreadWhy_too_big: "The picture is too large to open", unreadFix_too_big: "Photograph at 12 megapixels or scan at 300 dpi, and add it again.",
    unreadWhy_cannot_open: "The file cannot be opened right now", unreadFix_cannot_open: "Another program may be using it, or it is still downloading from the cloud. Close that program or wait, then reload this page.",
    unreadWhy_no_heic: "This computer has no HEIC reader installed", unreadFix_no_heic: "Ask whoever installed this to add pillow-heif, or set the iPhone to Settings, Camera, Formats, Most Compatible to take JPGs from now on.",
    unreadWhy_no_pdf: "This computer has no PDF reader installed", unreadFix_no_pdf: "Ask whoever installed this to add pypdfium2, or save each PDF page as a JPG.",

    loadingModel: "Getting ready. The first time takes longer", keepWindow: "Do not close the black window.", queued: "Waiting for the check before this one…",
    progTitle: "Checking this period", progMain: "Voucher {i} of {n}",
    progAgent: "AI is taking a second look at the vouchers with problems: {i} of {n}", progAgentRead: "all {n} read", progEta: "about {m} min left", progEtaS: "under a minute left",
    progPer: "about {s} s each", progFail: "{n} could not be read; you will be asked to look at them", progCached: "using what was read last time",
    progLeave: "You can close this page; it picks up again when you come back.",

    mdlLoading: "Loading the model, {s} s so far. The first time usually takes about a minute; the sample data and the vouchers already read can be opened now.",

    mdlNone: "This computer does not have the model yet, so new vouchers cannot be read. The sample data and the vouchers already read still open.", mdlFailed: "The model did not load",
    stopBtn: "Stop", stopping: "Stopping after this voucher…",
    stopTitle: "Stopped at {i} of {n}", stopSub: "The {d} vouchers already read are kept; continuing does not read them again.",
    errResumeSub: "The {d} vouchers already read are kept. Reason: {e}", resumeBtn: "Continue",
    progToRead: "{r} to read, {c} reused from the last reading", progNoneToRead: "All {n} already read; checking them against the rules",
    rereadAll: "Read all again", rereadAllTip: "Reads every voucher again instead of using the last reading.",
    rereadOne: "Read this one again", rereadOneTip: "Reads only this voucher again; the others keep their last reading.",
    boxBadTitle: "This inbox needs a fix first", boxBadSub: "Save the file, then reload this page. The other inboxes are not affected.",

    tabTodo: "To decide", tabDone: "Decided",
    byPriority: "Important first", byReason: "Same problem together",
    thClient: "Client", thNo: "Invoice no.", thWhy: "What is wrong", thTotal: "Total", thTax: "Tax", thSug: "Suggested", thDecision: "Decision",
    grpMust: "Need your decision", grpLook: "Worth a look · you can export without it",
    decideAll: "Decide the group…", collapse: "Collapse", expand: "Expand",
    listEmpty: "Once photos are added and checked, vouchers with a problem are listed here.", listWait: "Vouchers with a problem are listed here after the check.",
    listNotRun: "Not checked yet. Press “Check this period” above; vouchers with a problem will be listed here.",
    noTodo: "Nothing to decide.", noDone: "Nothing decided yet.",
    noMatch: "No vouchers match “{q}”.",
    must: "Needs your decision", should: "Worth a look", sugPaper: "Check the paper",
    decidedBy: "{who} · {when}", saving: "Saving…",

    chkHead: "Before you export",
    chkReadOk: "All vouchers are read", chkReadSkip: "Files that cannot be read: {n}, listed above",
    chkNone: "This period is not checked yet", chkNew: "There are new vouchers not checked yet", chkRun: "Checking: {i} of {n}", chkAgent: "Second look by AI: {i} of {n}", chkReadSub: "You can export after the check",
    chkDecOk: "Everything that needed you is decided", chkDecNo: "Some vouchers still need your decision", chkDecSub: "You can export once they are decided",
    chkLogOk: "Log complete", chkLogOkSub: "Nobody has changed the log", chkLogBad: "The log was changed", chkLogBadSub: "Open the Log page to see which entry",
    chkLogNone: "No decisions in the log yet", chkLogNoneSub: "Your first decision starts it",
    chkExpOk: "Exported {when}", chkExpOkSub: "{who}. Export again after any change", chkExpNo: "Not exported yet", chkExpNoSub: "Have your accountant check the file before filing",

    revLeft: "{n} left", pos: "{k} of {n}",
    whyMust: "Needs your decision", whyLook: "Worth a look", also: "Also",
    reasonLaw: "Reason and law", dWhy: "Why", dLaw: "The rule", dEvidence: "On the photo", dCheck: "How to decide",
    decideLbl: "Decide with one key", decidePaper: "Look at the photo first",
    d_confirm: "File as read", d_nondeductible: "Don't claim the tax", d_exclude: "Leave it out", d_defer: "Next period",
    d_confirm_sub: "paper says the same", d_nondeductible_sub: "filed, tax not claimed", d_exclude_sub: "duplicate, void, not theirs", d_defer_sub: "not filed this period",
    d_confirm_tip: "The paper says the same as what was read: these numbers go into the tax file", d_nondeductible_tip: "Goes into the tax file, but its tax is not claimed (deduction code 3)",
    d_confirm_exp: "looks right, an expense only", d_nondeductible_exp: "an expense, not in the tax file",
    d_confirm_plat: "keep it in the download", d_nondeductible_plat: "code 3 in the download", d_exclude_plat: "take it out of the download", d_defer_plat: "take it out for this period",
    d_exclude_tip: "Does not go into the tax file (a duplicate, voided, or not this client's)", d_defer_tip: "Not filed this period; claim the tax next period (VAT Enforcement Rules Art. 29)",
    decidedAs: "Decided: {d}", change: "Change",
    showAll: "Show all fields", showKey: "Only fields with a problem",
    askPaper: "Check the paper", readOnceTip: "Only one of the two readings found this",
    zoomIn: "Zoom in", zoomOut: "Zoom out", fit: "Fit", openOriginal: "Open original", back: "Back to the list", prev: "Previous", next: "Next",
    photoLoading: "Loading the photo", photoFail: "The photo did not load", photoRetry: "Try again", photoWait: "Wait for the photo, then decide", photoFailHelp: "If it still fails, put a new photo in the folder and check again.",
    photoFailUnread: "This file cannot be opened, so there is no photo. Type the fields on the right from the paper, or repair the file and check again.",
    stakeTax: "tax {t}", stakeSame: "same as {d}",
    viewNone: "No problem on this voucher.", viewNotRun: "This voucher is not checked yet.", notRead: "Not read yet.",
    einvTitle: "E-invoice · from the Ministry of Finance platform",
    einvNoPhoto: "This line was downloaded from the Ministry of Finance e-invoice platform, so there is no photo. Look it up on the platform if you need the details.", einvFields: "Platform data: nothing to read.",
    sameVoucher: "May be the same voucher",
    amMissing: "Not read: {f}. Fill it in from the paper.", amSum: "Net {n} plus tax {x} is {s}, not the total {t}.", amFive: "Tax {x} is not 5% of net {n}.",
    amAsk: "File these numbers anyway? If the paper itself is wrong, choose “Next period” and ask your accountant.", amBack: "Go back and correct", amGo: "File these numbers",
    ubnAsk: "If the paper is printed this way, ask your accountant first. File it with this number?", ubnGo: "File this number",
    artTitle: "Can this tax really be claimed?", artAsk: "Entertaining, gifts and staff benefits can't be claimed, even when the company pays. Goods for resale and things the business works with can. The tax file will note that the reviewer confirmed this.", artGo: "Not a gift or treat: claim it", artAskCar: "The tax on buying a car can't be claimed. Repairs of a company car can, and so can cars bought to sell or to rent out. The tax file will note that the reviewer confirmed this.", artGoCar: "A repair, for resale or for rent: claim it", artBack: "Not sure, go back",

    f_doc_type: "Type", f_invoice_no: "Invoice no.", f_date: "Date", f_invoice_period: "Invoice months", f_seller_name: "Seller",
    f_seller_ubn: "Seller tax ID", f_buyer_name: "Buyer", f_buyer_ubn: "Buyer tax ID", f_items: "Items", f_net: "Net",
    f_tax: "Tax", f_total: "Total", f_note: "Note", f_category: "Category (by AI)", f_tax_type: "Tax type (課稅別)",

    toastOne: "{c}: {d}", toastGroup: "{n} vouchers decided: {d}", toastUndone: "Undone: {n}", undo: "Undo", taken: "decision taken back",
    paperHint: "Look at the photo on the left first. If something on the right was read wrong, click it to correct it.",
    paperHintNeed: "Fill in what is marked “Still missing” from the paper before this can be filed.",
    paperHintDemo: "Nothing can be corrected in demo mode. If the photo says the same as the right side, decide as usual; if not, press 4.",
    paperHintNeedDemo: "A field was not read; normally you would fill it in from the paper. In demo mode, press 4.",
    paperHintUbn: "If the tax ID is wrong on the paper itself, ask your accountant before you decide.",
    paperHintDup: "First see whether the two photos show the same voucher. If so, keep one and choose “Leave it out” for the other; if it really was bought twice, choose “File as read”.",
    sugTag: "Suggested", sugTip: "What an accountant usually decides for this problem; the decision is yours",
    recheckClear: "Checked again after your correction: no problem left. It goes into the tax file by the rules.", nextDoc: "Next",
    fEditTip: "Read wrong? Click to correct (or press C)", fSave: "Save", fCancel: "Cancel", fRevert: "Restore",
    fCorrected: "Corrected", fCorrectedTip: "Corrected from the paper by {who} · read {old}", fWas: "Read", fWasNone: "not read",
    fSaved: "{f} changed to {v} · checked again", fReverted: "{f} restored to the reading {v}", fSame: "Same as before: nothing changed",
    fEmpty: "(blank)", fInputAria: "Correct {f}", fNeed: "Still missing", again: ". {n} more need a new decision", needsPaperOf: "Check on the paper: {f}", fPickType: "Choose a type",
    fErr_amount: "An amount is a whole number, e.g. 4652 or 4,652", fErr_invoice_no: "An invoice number is 2 letters and 8 digits, e.g. AB12345678",
    fErr_ubn: "A tax ID is 8 digits", fErr_date: "Write the date as 2026-09-14 or 115/09/14", fErr_field: "This field cannot be corrected here",
    fErr_doc_type: "Choose a type from the list", fErr_voucher_no: "A ticket or receipt number is up to 10 letters or digits",
    fErr_customs_no: "A customs certificate number is 14 letters or digits",
    fErr_format: "Not a valid value", fErrNet: "Not saved (no connection to this computer); try again",
    editHint: "Click an underlined value to correct it, or press C.",
    boxMoved: " (corrected)",
    miniHide: "Hide the list", miniShow: "Show the list",
    ev_run_start: "check started", ev_doc_read: "voucher read", ev_exception: "problem found", ev_run_end: "check ended", ev_run_done: "check done",
    ev_run_failed: "check did not finish", ev_run_stopped: "check stopped", ev_review: "decision", ev_correct: "field corrected", ev_review_carried_over: "last decision kept", ev_export: "export", ev_export_media_csv: "tax file exported",
    ev_export_summary_csv: "receipts total exported", ev_view_result: "result viewed", ev_view_audit_log: "check log viewed", ev_view_oplog: "activity log viewed",
    ev_login: "signed in", ev_login_failed: "sign-in failed", ev_login_locked: "sign-in locked", ev_logout: "signed out", ev_denied: "access denied", ev_unmask: "personal data shown",
    ev_server_start: "app started", ev_encryption_check: "encryption check", ev_purge_start: "clean-up started", ev_purge_file: "file removed", ev_purge_end: "clean-up done",
    ev_log_tail_broken: "end of log incomplete", ev_cached: "from last time",
    gdTitle: "Decide the group: {r}", gdBody: "{n} vouchers to decide in this group. Each one goes into the log under your name; Undo takes them back.",
    gdPaper: "{n} more can't be decided as a group: look at the paper for each one.", gdOnlyPaper: "This group needs the paper. It can't be decided as a group; look at them one by one.",
    gdPick: "Decision for all of them", gdGo: "Decide {n} vouchers", gdMore: "and {n} more", saveFail: "This decision was not saved: {e}",
    gdMissing: "{n} left out: a field is missing, or you have to say why the tax can be claimed",
    dErr_missing_fields: "Not complete yet: {f}. Fill it in from the paper before this can be filed",
    dErr_period: "This date can't be filed this period. Correct it if it was read wrong; if not, choose “Next period” for a later one and “Leave it out” for one over ten years old",
    dErr_void: "The e-invoice platform says this invoice was voided: choose “Leave it out”. Correct the number if it was read wrong", dErr_buyer: "The buyer's tax ID is not this client's, so this can't be filed. Correct it if it was read wrong. Another company's: choose “Leave it out”. Printed wrong: choose “Next period” and ask your accountant",
    dErrDemo: "Nothing can be corrected in demo mode: press 4.",
    dErr_zero_tax: "The tax is 0, so this cannot be filed yet. If the paper prints a tax, type it in; if the sale is exempt or zero-rated, choose “Leave it out” and key it by hand",

    kMove: "move", kDecide: "decide", kOpen: "open", kGroup: "same problem together", kDecideGroup: "decide the group", kSearch: "search",
    kUndo: "undo", kBack: "back", kReason: "reason and law", kFields: "all fields", kChange: "change",
    kEdit: "correct a field", kAccept: "take the suggestion", kFix: "correct the field", kList: "hide / show list",

    docsTitle: "All vouchers", docsSub: "{n} vouchers · {m} clients", st_READY: "Filed this period", st_HOLD: "Not decided yet", st_NOT_IN_FILE: "No line needed", st_OUT: "Not filed this period", st_PLATFORM: "E-invoice download", noEx: "no problem",

    logTitle: "Log", auditHead: "Check log", auditSub: "which vouchers this check read and which problems it found",
    logAdmin: "Only admins can see the check log and the activity log.", logNone: "No check yet.", howVerified: "Technical details",
    logPlain: "Every action is logged. If someone changes the log, this turns red.",
    logExplain: "Every read and every problem is logged with the photo's SHA-256, the model and the device. Each entry carries the hash of the previous one and an HMAC under the operator key, kept outside the data folder. That detects edits, insertions and deletions by anyone without the key; it cannot stop someone who holds both the disk and the key. Supports Art. 19 of the bookkeepers' personal-data safeguard regulation (usage records kept at least five years).",
    logRead: "Each voucher is read twice, in two different ways", logModel: "model that reads the vouchers: {m}", metaRunBy: "run by {u}", logPeriod: "{e} e-invoices, {p} on paper",
    opHead: "Activity log", opSub: "who signed in, checked, viewed, exported and decided",
    lt_seq: "#", lt_time: "Time", lt_event: "Action", lt_doc: "Voucher", lt_detail: "Detail", lt_hash: "Hash", lt_user: "User",
    v_broken: "The log was changed after entry {n}: the entries no longer connect", v_mac: "The log was changed after entry {n}: the signature is wrong",
    v_tail: "Entries are missing from the end of the log; they may have been deleted", v_unsigned: "Nobody has changed the log ({n} entries). This check is from before the log was signed.",
    v_ok: "Nobody has changed the log ({n} entries)", v_nokey: "No changes found ({n} entries), but the operator key is not on this computer, so this is not certain",

    confirmRunTitle: "Check this period", confirmRunBody: "This checks <b>{n}</b> vouchers ({m} clients). Vouchers already read are not read again.",
    confirmRunEta: "About {min} min (about {s} s each).", confirmRunLeave: "You can close this page; it picks up again when you come back. But do not close the black window.",
    start: "Start the check", cancel: "Cancel", close: "Close",
    confirmExpTitle: "Export this period's tax file",
    expReady: "Filed this period", expNonded: "of which tax not claimed", expExclude: "Leave it out", expDefer: "Next period", expNotIn: "No line needed anyway", expPlat: "In the e-invoice download",
    expHold: "Not decided yet", expNote: "Have your accountant check this file first. Do not file it as it is.",
    expAgain: "{who} already exported this period {when}. Exporting again makes a new file.", expXlsx: "Export to Excel", expCsv: "Use a CSV file instead", expCsvWhy: "Only for importing into another program; a CSV opened in Excel loses the 0 at the start of a number.", expSummary: "Also: receipt totals for the 401 return",
    expLocked: "{n} still need your decision. You can export once they are decided.", expNoRun: "This period has not been checked; there is nothing to export.",
    loginTitle: "Sign in to Ledger Room", loginSub: "Ask the firm's admin for an account.", user: "User", password: "Password", signIn: "Sign in",
    loginFail: "Sign-in failed",
    unmaskAsk: "Why do you need to see personal data for this check? (goes into the log)", notAllowed: "Not allowed",
    foot: "The law links go to the Laws & Regulations Database of the R.O.C. (law.moj.gov.tw) and the MOF Fiscal Information Agency.",
    justNow: "just now", minAgo: "{n} min ago", hrAgo: "{n} h ago", dayAgo: "{n} days ago",
    titlePending: "({n}) to decide · Ledger Room",
    demoStart: "Try it out, nothing is saved", demoTitle: "Demo mode",
    demoTip: "Go through deciding and exporting with this sample data. Decisions stay in this tab and are not saved.",
    demoLine: "Decisions stay in this tab and are not saved. Exported files are marked as a demo.",
    demoFill: "Take the suggestion for the other {n}", demoFillPaper: "Take the suggestion for {n}; {m} need the paper", demoPaperLeft: "{m} left to decide with the paper", demoDefer: "Leave these {m} for next period",
    demoEnd: "End demo", demoUser: "demo",
    demoOn: "Demo mode is on: decisions from here are not saved", demoOff: "Demo ended: decisions are saved again",
    demoFilled: "{n} vouchers decided as suggested (demo only)", demoDeferred: "{n} vouchers left for the next period (demo only)",
    demoNoEdit: "Fields can't be corrected in demo mode. Press 1 to 4 to decide.",
    demoEndTitle: "End the demo?", demoEndBody: "The {n} decisions you tried will not be kept.", demoEndStay: "Keep going", demoNoAgent: "The AI's result can't be changed in demo mode. End the demo first.", demoNoRun: "End the demo before checking again",
    demoOffer: "Want to see the export first? Go through it in demo mode; nothing is saved.",
    demoExportedTitle: "The demo tax file is exported", demoExportedSub: "Nothing was saved. Start over, or end the demo.",
    confirmExpTitleDemo: "Export a demo tax file", expGoDemo: "Export the demo file",
    expNoteDemo: "The demo file follows the same rules as the real tax file, but nothing is saved, the file name says DEMO, and personal data is always hidden.",
    expFail: "The export failed. Try again.",
    resTitle: "Tax file exported", resTitleDemo: "Demo tax file exported",
    resSub: "The file lists all {n} vouchers; {r} are filed this period. {d} follow your decisions. Have your accountant check it; do not file it as it is. ({who} · {when})",
    resSubDemo: "The file lists all {n} vouchers; {r} are filed this period. {d} follow your decisions. This is a demo: nothing was saved.",
    resAgain: "Start over", resLog: "Open the log", resBack: "Back to the list", resOpen: "View the export",
    resFiles: "Files", resCounts: "Vouchers", resPreview: "What is in the file", resPrevSub: "{n} lines, laid out like the tax office's input records",
    resLines: "{n} lines", resXlsxNote: "Tax file (Excel, for your accountant)", resMediaNote: "The same lines (CSV, for another program)", resSummaryNote: "Receipt totals for the 401 return", resDownload: "Download",
    pvClient: "Client", pvInv: "Invoice no.", pvDate: "Date", pvCodes: "Format · deduction", pvTax: "Tax",
    pvTotal: "Total", pvStatus: "Result", pvDecision: "Decision", pvRule: "by the rules",
    tabAgent: "Cleared by AI", agentShort: "Checked by AI, verified by code",
    agentOn: "AI for the second look: {m} ({d})", agentLater: "AI for the second look: {m}, loads on the first check", agentMem: "card memory {g} GB",
    metaAgent: "AI ({m}) took a second look at {n} vouchers with problems; code verified {v}",
    metaAgentSplit: "no problem left on {a}, another problem for you to decide on {b}", metaAgentAllClear: "none of them has a problem left",
    metaAgentNoneClear: "but all have another problem for you to decide", metaAgentRejected: "{r} turned down by a person",
    metaAgentSep: "; ",
    metaAgentReplay: "Using an earlier second look by AI: {n} checked, {v} verified again by code now", metaAgentNone: "Nothing needed a second look by AI this time",
    noAgentList: "No voucher was checked by AI and verified by code this time.",
    thAgentDid: "What the AI changed", thAgentHow: "How code verified it",
    agTitle: "What the AI checked", agSumVerified: "Checked by AI, verified by code: no decision needed", agSumHeld: "Checked by AI, not verified by code: please decide",
    agSumError: "The AI did not finish: please decide", agSumOverridden: "The AI's result is not used",
    agStep1: "Where the AI looked", agStep2: "What code verified", agStep3: "Result",
    agTool_zoom: "Zoom and read again", agTool_calc: "Check the sums", agTool_ubn_check: "Check the tax ID", agTool_history: "Client's other vouchers",
    agTool_platform: "E-invoice platform", agTool_finish: "Suggestion", agTool_bad: "Unreadable reply",
    agZoomRead: "Code read: {t}", agZoomNone: "Code read nothing", agZoomFail: "Bad zoom area",
    agCalcOk: "adds up", agCalcBad: "does not add up", agCalcPart: "numbers missing, cannot check",
    agUbnOk: "{u} is valid", agUbnBad: "{u} is not valid", agUbnNot8: "not 8 digits",
    agHistHit: "seller tax ID {u} also confirmed on {n} vouchers", agHistNone: "no confirmed voucher from a seller of that name",
    agHistInvSame: "same number also on: {d}", agHistInvNone: "number not on any other voucher",
    agPlatHit: "on the platform: seller tax ID {u}, net {n}, tax {t}", agPlatMiss: "not on the platform", agPlatNone: "no platform data for this client",
    agPropose: "suggests {l}", agProposeNone: "nothing to change", agNeedHuman: "left to a person: {l}", agNoProposal: "The AI suggested no change",
    agConfirmF: "confirmed {f}", agConfirmV: "confirmed {v}",
    "agEv_crop-ocr": "code read the same after zooming in", "agEv_page-ocr+first-reader": "found again on the whole page, and the first reading agrees",
    agEv_arithmetic: "net + tax = total, tax is 5%, the other two numbers confirmed", "agEv_total-label-line": "on the line printed as the total",
    agEv_history: "confirmed on the same seller's other vouchers", agEv_platform: "e-invoice platform data",
    "agEvS_crop-ocr": "zoom", "agEvS_page-ocr+first-reader": "whole page", agEvS_arithmetic: "sums",
    "agEvS_total-label-line": "total line", agEvS_history: "other vouchers", agEvS_platform: "platform",
    agRefused: "not used", agWhy_format: "wrong format", "agWhy_ocr-other-party": "on the photo this is the other party's tax ID",
    "agWhy_same-as-other-party": "same as the other party's tax ID", "agWhy_no-independent-source": "only the AI says so, nothing else confirms it",
    "agWhy_amounts-do-not-add-up": "amounts still do not add up",
    agResVerified: "Checked again, no problem left: it goes into the tax file by the rules, no decision needed.",
    agResHeld: "Something is not verified or has another problem: please decide", agResError: "The AI failed: please decide.",
    agResOverridden: "{who} did not use the AI's result: the voucher is back to what was read first, waiting for your decision.",
    agSecs: "{s} s", agSteps: "{n} steps", agReplayed: "earlier record, verified again by code", agRule: "check {v}",
    agHeldWas: "What was wrong", agDecided: "Checked by AI, verified by code: in the tax file by the rules",
    agReject: "Don't use the AI's result", agRestore: "Use the AI's result again",
    agRejected: "The AI's result is not used: back to To decide", agRestored: "The AI's result is used again",
    fAgent: "AI · verified by code", fAgentTip: "First read {old} · AI suggested {v} · verified by {ev}", fAgentTipSame: "First read {old} · AI confirmed it · verified by {ev}",
    agSt_verified: "verified by code", agSt_held: "to a person", agSt_error: "error",
    ev_agent_check: "second look by AI", ev_agent_override: "the AI's result", agOver_reject: "not used", agOver_restore: "used again",
  },
};

// Each rule: a one-line verdict (v) for the list and the top of the review panel, why it matters (why) and how to
// decide (check). These are the rule's general sentences; ruleSays() below puts the voucher's own figures in.
// English shows the rule engine's own title and message under "Reason and law".
const RULES_TEXT = {
  UBN_CHECKSUM: {
    zh: { v: "統一編號不對", why: "這 8 個數字不合統一編號的編碼規則：可能讀錯，也可能紙本就印錯。", check: "先看照片上的統一編號。讀錯了就點來改；如果紙本上的統一編號就是錯的，先問記帳士再決定。" },
    en: { v: "Tax ID is not valid", check: "Look at the tax ID on the photo. If it was read wrong, correct it; if the paper itself is wrong, ask your accountant before you decide." } },
  DUP_CROSS_MONTH: {
    zh: { v: "同一張單據交了兩次", why: "同一張單據在這家客戶出現兩次。同樣的稅扣兩次，會被認定虛報。", check: "只留一張；另一張選「這張不報」。" },
    en: { v: "Same voucher handed in twice", check: "Keep one copy and choose “Leave it out” for the other." } },
  DUP_CROSS_CLIENT: {
    zh: { v: "兩家客戶有同一張", why: "同一張單據出現在兩家客戶的資料夾，只能算在其中一家。", check: "問清楚這張是哪一家的；另一家選「這張不報」。" },
    en: { v: "Same voucher under two clients", check: "Ask which client it belongs to; choose “Leave it out” for the other." } },
  S19_NONDEDUCTIBLE: {
    zh: { v: "這張的稅不能扣", why: "品項看起來是交際應酬、員工福利，或不是公司業務用的，稅不能扣。", check: "買來賣的，或做生意要用到的，選「照這樣報」；請客、送禮、員工福利，選「不能扣稅」。" },
    en: { v: "This tax can't be claimed", check: "Goods for resale or things the business works with: choose “File as read”. Entertaining, gifts and staff benefits: choose “Don't claim the tax”." } },
  OVER_LIMIT: {
    zh: { v: "超過這家客戶設定的上限", why: "金額超過這家客戶設定的單筆上限。", check: "確認這筆有沒有核准。" },
    en: { v: "Over this client's limit", check: "Check that this expense was approved." } },
  PERIOD_MISMATCH: {
    zh: { v: "日期和期別對不上", why: "比這一期早的單據，可以延到這一期扣稅（營業稅法施行細則第 29 條）；比這一期晚的，要留到下期。", check: "比這一期早的，確認之前沒報過；比這一期晚的，選「留到下期」。" },
    en: { v: "Date and period don't match", check: "Earlier than this period: check it was not filed before. Later: choose “Next period”." } },
  READ_REVIEW: {
    zh: { v: "有欄位要對照紙本", why: "有的字只有一種讀法讀到，或整張讀不到，程式沒有把握。", check: "標出來的欄位，跟照片對一次；讀錯了就點來改。" },
    en: { v: "A field needs the paper", check: "Compare the marked fields with the photo; correct what was read wrong." } },
  AMOUNT_MISMATCH: {
    zh: { v: "金額對不起來", why: "銷售額加稅額要等於總計，稅額要是銷售額的 5%。", check: "跟照片對一次銷售額、稅額和總計，讀錯了就點來改。紙本就印錯，先選「留到下期」，問記帳士。" },
    en: { v: "Amounts don't add up", check: "Compare net, tax and total with the photo; correct what was read wrong. If the paper itself is wrong, choose “Next period” and ask your accountant." } },
  ZERO_TAX: {
    zh: { v: "稅額是 0", title: "稅額是 0，要對照紙本", why: "稅額 0 有三種可能：真的免稅或零稅率、發票沒有單獨印稅額、稅額沒讀到。照片上分不出來，所以先不放進申報檔。", check: "紙本有印稅額就填上。沒有印銷售額和稅額（都含在總計裡），就把這兩欄清空。真的是免稅或零稅率，選「這張不報」，另外人工輸入。" },
    en: { v: "Tax is 0", check: "If the paper prints a tax, type it in. If it prints no net and no tax line (all inside the total), clear both fields. If the sale is exempt or zero-rated, leave it out and key it by hand." } },
  SEVERAL_INVOICES: {
    zh: { v: "一張圖有兩張以上發票", title: "一張圖有兩張以上發票", why: "圖上有兩個以上不同的發票號碼。一張圖只會變成一筆，另一張會漏掉，或兩張的金額混在一起。", check: "請分開拍，一張發票一張圖，放回資料夾再檢查一次；這張選「這張不報」。其實只有一張發票，就選「照這樣報」。" },
    en: { v: "More than one invoice on the photo", check: "Photograph each invoice on its own, check the inbox again and leave this photo out. If it shows one invoice only, choose “File as read”." } },
  BUYER_NOT_CLIENT: {
    zh: { v: "買方不是這家客戶", why: "發票上的買方是別家公司，這家客戶不能扣它的稅。", check: "買方真的是別家，選「這張不報」；統一編號讀錯了就點來改。" },
    en: { v: "Buyer is not this client", check: "If the buyer really is another company, choose “Leave it out”; if the tax ID was read wrong, correct it." } },
  BUYER_PRESUMED: {
    zh: { v: "買方統一編號讀不到", why: "沒有買方統一編號，就不知道這張的稅能不能扣。", check: "跟照片對一次買方統一編號，把它填上。紙本上真的沒有，選「這張不報」。" },
    en: { v: "Buyer tax ID can't be read", check: "Find the buyer's tax ID on the photo and fill it in. If the paper has none, choose “Leave it out”." } },
  NOT_A_VOUCHER: {
    zh: { v: "不是發票，也不是收據", why: "這是交易明細或付款單，沒有發票號碼，不能單獨拿來報稅。", check: "找出這筆的發票或收據；這張選「這張不報」。" },
    en: { v: "Not an invoice or a receipt", check: "Find the invoice or receipt for this payment; choose “Leave it out” for this one." } },
  SMALL_RECEIPT_CAP: {
    zh: { v: "免用統一發票的收據超過 3%", why: "這類收據的合計，超過製造費用加營業費用的 3%。", check: "超過的部分不能列；選「這張不報」。" },
    en: { v: "Receipts without a uniform invoice are over 3%", check: "The part over the limit cannot be used; choose “Leave it out”." } },
  UBN_NOT_REGISTERED: {
    zh: { v: "查不到這個賣方", why: "賣方統一編號的寫法沒錯，但不在營業登記資料裡。", check: "確認賣方是不是還在營業。" },
    en: { v: "Seller is not registered", check: "Check that the seller is still in business." } },
  RECEIPT_TAX_UNVERIFIED: {
    zh: { v: "收據上的稅可能不能扣", why: "只有財政部核定的幾種單據才能扣稅，這張看不出是不是。", check: "不確定就選「不能扣稅」。" },
    en: { v: "Tax on this receipt may not count", check: "If you are not sure, choose “Don't claim the tax”." } },
  TRANSPORT_TICKET: {
    zh: { v: "交通票：稅用總額算", why: "車票、機票上沒有寫稅額，稅是總額的 5/105。只有員工出差用的才能扣。", check: "確認是員工出差用的。" },
    en: { v: "Transport ticket: tax worked out from the total", check: "Check that it was for a business trip." } },
  CUSTOMS_KEY_BY_HAND: {
    zh: { v: "海關繳納證要自己輸入", why: "海關代徵營業稅繳納證的號碼和稅額，程式不會讀，要自己輸入。", check: "照紙本輸入繳納證的號碼和稅額。" },
    en: { v: "Customs certificate: type it in", check: "Type the certificate number and the tax from the paper." } },
  FIXED_ASSET_HINT: {
    zh: { v: "可能是固定資產", why: "金額在 8 萬元以上，或品項像設備：申報檔裡的扣抵代號可能要改成 2（或 4）。", check: "是設備的話，請記帳士把扣抵代號改成 2（或 4）。" },
    en: { v: "May be a fixed asset", check: "If it is equipment, ask your accountant to set the deduction code to 2 (or 4)." } },
  VOID_ON_PLATFORM: {
    zh: { v: "這張發票已經作廢", why: "電子發票平台上寫這張已經作廢，稅不能扣。", check: "選「這張不報」。" },
    en: { v: "This invoice was voided", check: "Choose “Leave it out”." } },
  UTILITY_BILL_PLATFORM: {
    zh: { v: "水電帳單：用電子發票報", why: "水電的稅用平台下載的電子發票來報，這張帳單留著當付款證明。", check: "這張選「這張不報」。" },
    en: { v: "Utility bill: file the e-invoice instead", check: "Choose “Leave it out” and keep the bill as proof of payment." } },
  IN_PLATFORM: {
    zh: { v: "電子發票裡已經有這張", why: "平台下載的電子發票裡已經有這張，不用再報一次。", check: "選「這張不報」。" },
    en: { v: "Already among the e-invoices", check: "Choose “Leave it out”." } },
  DUP_PRIOR_FILING: {
    zh: { v: "以前報過或匯出過", why: "這張在以前的申報裡，或在以前從這個程式匯出的檔案裡。同一張的稅不能扣兩次。", check: "真的報過了，選「這張不報」；上次只是匯出、沒有拿去報，選「照這樣報」。" },
    en: { v: "Already filed or exported before", check: "If it was filed, choose “Leave it out”. If it was only exported and never filed, choose “File as read”." } },
  PLATFORM_AMOUNT_DIFF: {
    zh: { v: "照片和電子發票的金額不同", why: "照片上的金額，和平台下載的電子發票不一樣。", check: "跟照片對一次，看哪邊才對。" },
    en: { v: "Photo and e-invoice amounts differ", check: "Compare with the photo to see which one is right." } },
  PLATFORM_RECORD_CONFLICT: {
    zh: { v: "電子發票有兩筆，金額不同", why: "同一張發票在平台下載的資料裡出現兩次，金額不同。", check: "到平台查這張發票正確的金額。" },
    en: { v: "Two e-invoice records, different amounts", check: "Look the invoice up on the platform to find the right amount." } },
};
const KIND_OF = {
  zh: { lodging: "住宿", meal: "餐費", taxi: "計程車", entertainment: "交際應酬", employee_benefit: "員工福利", passenger_car: "自用小客車", non_business: "非公司業務用" },
  en: { lodging: "Lodging", meal: "Meals", taxi: "Taxi", entertainment: "entertainment", employee_benefit: "a staff benefit", passenger_car: "a private car", non_business: "not for the business" },
};
const money = (n) => Number(n).toLocaleString("en-US");

// net, tax and total that do not add up, in words; null when they do
function amountSays(f, tr) {
  if (f.total != null && Math.abs(f.net + f.tax - f.total) > 1) return tr("amSum", { n: money(f.net), x: money(f.tax), s: money(f.net + f.tax), t: money(f.total) });
  return Math.abs(f.tax - f.net * 0.05) > 1 ? tr("amFive", { x: money(f.tax), n: money(f.net) }) : null;
}
// a duplicate found without a shared invoice number: perhaps the same voucher, perhaps two purchases (rules.py: warning)
const unsureDup = (e) => /^DUP_CROSS_/.test(e.rule_id) && e.severity === "warning";
// what the page says about one exception: the rule's general text, with this voucher's figures where e.params (rules.py)
// carries them. A check saved before params existed keeps the general text. line: the sentence shown under the verdict.
function ruleSays(e, f, lang, tr) {
  const R = RULES_TEXT[e.rule_id]?.[lang] || RULES_TEXT[e.rule_id]?.en || { v: e.rule_id };
  const p = e.params || {}, zh = lang === "zh", kind = KIND_OF[lang][p.category];
  const say = (v, line, check) => ({ ...R, v: v || R.v, line, check: check || R.check });
  if (e.rule_id === "AMOUNT_MISMATCH") {
    // an amount nobody read is not zero: say which one is missing instead of adding it up
    const gone = ["net", "tax"].filter((k) => f[k] == null).map((k) => tr("f_" + k));
    if (!gone.length && f.total != null && Math.abs(f.net + f.tax - f.total) > 1) return say(zh ? "金額加總對不起來" : null, amountSays(f, tr));
    if (!gone.length) return say(zh ? "稅額不是 5%" : "Tax is not 5%", amountSays(f, tr));
    return { ...say(zh ? "有金額沒讀到" : "An amount was not read", tr("amMissing", { f: gone.join(zh ? "和" : ", ") }), zh ? "照紙本把沒讀到的金額填上。" : "Fill in the missing amount from the paper."),
      why: zh ? "少了銷售額或稅額，就不知道可以扣多少稅。" : R.why };
  }
  if (e.rule_id === "READ_REVIEW" && e.reason) {
    const line = I18N[lang]["unreadWhy_" + e.reason], fix = I18N[lang]["unreadFix_" + e.reason];
    return { ...say(zh ? "這張讀不到" : "This file could not be read", line ? line + (zh ? "。" : ".") : zh ? "檔案打不開，或讀到一半出錯。" : "It did not open, or reading it failed.",
      (zh ? "照手上的紙本把欄位填上，先選類型。或把檔案修好再檢查一次" : "Type the fields in from the paper, the type first. Or repair the file and check again") + (fix ? (zh ? "：" : ": ") + fix : zh ? "。" : ".")),
      why: zh ? "整張都沒有讀到，程式不知道上面寫什麼。" : R.why };
  }
  if (badCheckDigit(e)) {
    const k = e.evidence_fields[0], U = RULES_TEXT.UBN_CHECKSUM[lang];
    return { ...say(zh ? "統一編號可能不對" : "Tax ID may be wrong", zh ? `${tr("f_" + k)} ${f[k] || ""} 不合統一編號的編碼規則。` : `${tr("f_" + k)} ${f[k] || ""} does not follow the tax ID check-digit rule.`, U.check),
      why: zh ? "可能讀錯，也可能紙本就印錯；程式也沒有把握這幾個數字讀對了。" : R.why };
  }
  if (e.rule_id === "NOT_A_VOUCHER" && f.doc_type === "receipt" && /without seller UBN or invoice number/.test(e.message || "")) {
    return { ...say(zh ? "收據上沒有賣方統一編號" : "The receipt has no seller tax ID", zh ? "也沒有號碼，看不出是誰開的。" : "It has no number either, so nothing says who issued it.",
      zh ? "紙本上有，就點右邊的欄位填上；真的沒有，選「這張不報」，再跟客戶要發票或收據。" : "If the paper has one, fill it in on the right; if not, choose “Leave it out” and ask the client for an invoice or a receipt."),
      why: zh ? "看不出是誰開的單據，不能單獨拿來報稅。" : R.why };
  }
  if (e.rule_id === "BUYER_NOT_CLIENT" && !f.buyer_ubn) {
    return { ...say(zh ? "沒有買方統一編號" : "No buyer tax ID", zh ? "發票上沒有印買方統一編號，稅不能扣，只能當公司的費用。" : "The invoice prints no buyer tax ID: its tax can't be claimed, it is an expense only.",
      zh ? "是公司的費用，選「不能扣稅」；是私人買的，選「這張不報」。" : "If it is a company expense, choose “Don't claim the tax”; if it was a private purchase, choose “Leave it out”."),
      why: zh ? "要扣稅的發票，上面一定要有買方的統一編號。" : R.why };
  }
  if (e.rule_id === "TRANSPORT_TICKET" && p.kind === "air_or_sea") {
    return { ...say(zh ? "機票或船票：看是不是國內線" : "Air or ship ticket: domestic or not?", zh ? "國內線的票價含 5% 的稅，去離島的也是，出差用的可以扣。國際線和從離島出發的票沒有稅可以扣。" : "A domestic fare includes 5% VAT, to an outlying island too, claimable for a business trip. An international fare, or one that departs from an outlying island, has none.",
      zh ? "國內線、員工出差用的，選「照這樣報」；國際線或從離島出發的，選「這張不報」。" : "Domestic and for a business trip: choose “File as read”. International, or departing from an outlying island: choose “Leave it out”."),
      why: zh ? "國際運輸適用零稅率，票價裡沒有稅；從澎湖、金門、馬祖、綠島、蘭嶼、小琉球出發的那一段免稅。" : R.why };
  }
  if (e.rule_id === "DUP_PRIOR_FILING" && e.exported_at) {
    const day = String(e.exported_at).slice(0, 10);
    return say(null, zh ? `${day} 從這個程式匯出過，不一定真的報了。` : `Exported from this program on ${day}; it may not have been filed.`);
  }
  if (e.rule_id === "OVER_LIMIT" && p.limit != null && f.total != null) {
    return say(null, zh ? `${kind || "這張"} ${money(f.total)} 元，超過這家客戶設定的上限 ${money(p.limit)} 元。`
      : `${kind || "This voucher"}: NT$${money(f.total)}, over this client's limit of NT$${money(p.limit)}.`);
  }
  if (e.rule_id === "S19_NONDEDUCTIBLE") {
    const maybe = e.severity === "warning", w = hant(p.keyword);
    const v = maybe ? (zh ? "這張的稅可能不能扣" : "This tax may not be claimable") : null;
    if (!kind) return say(v);
    if (p.repair) return say(v, zh ? `品名有「${w}」，像是車子的修理或保養：公司業務要用的車，修理費的稅可以扣；私人的車不行。` : "It looks like a car repair: the tax can be claimed if the business needs the car, not for a private car.");
    const why = w ? (zh ? `品名有「${w}」，` : `The items say “${w}”: `) : (zh ? "看品項，" : "From the items: ");
    return say(v, maybe ? (zh ? `${why}如果屬於${kind}，稅不能扣；買來賣的就可以扣。` : `${why}if this was ${kind}, the tax can't be claimed; if it was bought for resale, it can.`)
      : (zh ? `${why}屬於${kind}，稅不能扣。` : `${why}${kind}, so the tax can't be claimed.`));
  }
  if (e.rule_id === "PERIOD_MISMATCH" && p.kind) {
    const m = String(f.invoice_period || "").match(/-(\d+)\/\d+-(\d+)/), months = m ? `${+m[1]}–${+m[2]}` : "";
    return {
      early: () => say(zh ? "日期比這一期早" : "Dated before this period",
        zh ? `日期是 ${f.date}。比這一期早的單據，可以延到這一期扣稅，但要確認之前沒報過。` : `Dated ${f.date}. An earlier voucher can still be claimed this period, as long as it was not filed before.`,
        zh ? "之前沒報過，選「照這樣報」；報過了，選「這張不報」。" : "Not filed before: choose “File as read”. Already filed: choose “Leave it out”."),
      late: () => say(zh ? "日期比這一期晚" : "Dated after this period",
        zh ? `日期是 ${f.date}，要留到下期再報。` : `Dated ${f.date}: it belongs to the next period.`, zh ? "選「留到下期」。日期讀錯了就點來改。" : "Choose “Next period”, or correct the date if it was read wrong."),
      old: () => say(zh ? "日期超過十年" : "More than ten years old",
        zh ? `日期是 ${f.date}。超過十年的單據不能再扣稅。` : `Dated ${f.date}: after ten years the tax can no longer be claimed.`,
        zh ? "先看照片上的年份，讀錯了就點來改；真的超過十年，選「這張不報」。" : "Check the year on the photo and correct it if it was read wrong; if it really is that old, choose “Leave it out”."),
      label: () => say(zh ? "發票印的月份和日期對不上" : "The invoice's months and its date don't match",
        zh ? `發票印的是 ${months} 月，日期卻是 ${f.date}。` : `The invoice is printed for months ${months}, but it is dated ${f.date}.`,
        zh ? "跟照片對一次月份和日期；日期讀錯了就點來改。" : "Compare the months and the date with the photo; correct the date if it was read wrong."),
    }[p.kind]();
  }
  if (unsureDup(e)) {
    const o = (e.related_docs || [])[0] || "", sale = p.match === "sale";
    return say(sale ? (zh ? "可能重複：同一家店、同一天、同樣金額" : "Maybe a duplicate: same shop, day and amount") : (zh ? "可能重複：同一天、同樣金額" : "Maybe a duplicate: same day and amount"),
      p.match === "slip" ? (zh ? `另一張是 ${o}。其中一張是付款單或明細，可能是同一筆消費。` : `The other one is ${o}. One of them is a payment slip or a detail list, perhaps for the same purchase.`)
        : (zh ? `另一張是 ${o}，沒有相同的發票號碼。` : `The other one is ${o}; they share no invoice number.`), tr("paperHintDup"));
  }
  return say();
}

// What an accountant would usually decide for a voucher held for this rule (a suggestion; the person decides).
// null: the photo has to be compared first, so no key is suggested, Enter opens the field to correct, and no bulk
// decision (a group, the demo's "take the suggestion") includes the voucher.
const PAPER_FIRST = new Set(["READ_REVIEW", "AMOUNT_MISMATCH", "UBN_CHECKSUM", "BUYER_PRESUMED", "PLATFORM_AMOUNT_DIFF",
  "PLATFORM_RECORD_CONFLICT", "CUSTOMS_KEY_BY_HAND", "ZERO_TAX", "SEVERAL_INVOICES"]);
const SUGGEST = {
  DUP_CROSS_MONTH: "exclude", DUP_CROSS_CLIENT: "exclude", DUP_PRIOR_FILING: "exclude", VOID_ON_PLATFORM: "exclude",
  NOT_A_VOUCHER: "exclude", SMALL_RECEIPT_CAP: "exclude", IN_PLATFORM: "exclude", UTILITY_BILL_PLATFORM: "exclude",
  S19_NONDEDUCTIBLE: "nondeductible", BUYER_NOT_CLIENT: "nondeductible", RECEIPT_TAX_UNVERIFIED: "nondeductible",
  UBN_NOT_REGISTERED: "confirm", OVER_LIMIT: "confirm", TRANSPORT_TICKET: "confirm", FIXED_ASSET_HINT: "confirm",
  PERIOD_MISMATCH: "confirm",
};
// the printed months and the date of one invoice disagree: one of the two was read wrong (rules.py, kind "label")
const periodLabel = (e) => e.rule_id === "PERIOD_MISMATCH" && (e.evidence_fields || []).includes("invoice_period");
// one reading only, and its check digit is wrong too (rules.py run_rules, 1.): the message is the one place that says so
const badCheckDigit = (e) => e.rule_id === "READ_REVIEW" && /check digit is wrong/.test(e.message || "");
// an air or ship ticket (the route is on it), or a date over ten years old (more likely a year read wrong)
const lookAgain = (e) => (e.rule_id === "TRANSPORT_TICKET" && e.severity === "hold") || (e.rule_id === "PERIOD_MISMATCH" && e.params?.kind === "old");
const needsPaper = (e) => PAPER_FIRST.has(e.rule_id) || unsureDup(e) || periodLabel(e) || lookAgain(e);
// a date after the filing period goes to the next one; an earlier date can still be claimed now (Art. 29)
const isLate = (e) => e.rule_id === "PERIOD_MISMATCH" && e.severity !== "warning" && !periodLabel(e);
const suggestFor = (exs, f) => (exs.some(needsPaper) ? null
  : isLate(exs[0]) ? "defer" : exs[0].rule_id === "BUYER_NOT_CLIENT" && f?.buyer_ubn ? "exclude" : SUGGEST[exs[0].rule_id] || "confirm");

// ---- what was read, for the eye only: result.json and the export keep the reader's own text ----
// Simplified characters the reader writes, as Traditional: GB2312 level 1 characters that Big5 does not have, so no
// character of a Traditional text is touched.
const HANT = new Map("皑皚蔼藹碍礙爱愛袄襖奥奧坝壩罢罷摆擺败敗颁頒办辦绊絆帮幫绑綁镑鎊谤謗剥剝饱飽宝寶报報鲍鮑辈輩贝貝钡鋇狈狽备備惫憊绷繃笔筆毕畢毙斃币幣闭閉边邊编編贬貶变變辩辯辫辮标標鳖鱉别別瘪癟濒瀕滨濱宾賓摈擯饼餅拨撥钵缽铂鉑驳駁补補财財参參残殘惭慚惨慘灿燦苍蒼舱艙仓倉沧滄厕廁侧側册冊测測层層诧詫搀攙掺摻蝉蟬馋饞谗讒缠纏铲鏟产產阐闡颤顫场場尝嘗长長偿償肠腸畅暢钞鈔车車彻徹尘塵陈陳衬襯撑撐称稱惩懲诚誠骋騁迟遲驰馳耻恥齿齒炽熾冲沖宠寵畴疇踌躊筹籌绸綢橱櫥厨廚锄鋤雏雛础礎储儲处處传傳疮瘡闯闖创創锤錘纯純绰綽辞辭词詞赐賜聪聰葱蔥囱囪从從丛叢凑湊蹿躥窜竄错錯达達带帶贷貸担擔单單郸鄲掸撣胆膽惮憚诞誕弹彈当當挡擋荡蕩档檔捣搗岛島祷禱导導盗盜灯燈邓鄧敌敵涤滌递遞缔締颠顛点點垫墊电電钓釣调調谍諜叠疊钉釘顶頂锭錠订訂丢丟东東动動栋棟冻凍犊犢独獨读讀赌賭镀鍍锻鍛断斷缎緞兑兌队隊对對顿頓钝鈍夺奪堕墮鹅鵝额額讹訛恶惡饿餓尔爾饵餌贰貳发發罚罰阀閥珐琺矾礬钒釩烦煩贩販饭飯访訪纺紡飞飛诽誹废廢费費纷紛坟墳奋奮愤憤粪糞枫楓锋鋒风風疯瘋冯馮缝縫讽諷凤鳳肤膚辐輻抚撫辅輔赋賦负負讣訃妇婦缚縛该該钙鈣盖蓋秆稈赣贛冈岡刚剛钢鋼纲綱岗崗镐鎬搁擱鸽鴿阁閣铬鉻个個给給龚龔宫宮巩鞏贡貢钩鉤沟溝购購够夠蛊蠱顾顧剐剮关關观觀馆館惯慣贯貫广廣规規归歸龟龜闺閨轨軌诡詭贵貴刽劊辊輥滚滾锅鍋国國过過骇駭韩韓汉漢号號阂閡鹤鶴贺賀横橫轰轟鸿鴻红紅壶壺护護沪滬户戶哗嘩华華画畫话話欢歡环環还還缓緩换換唤喚痪瘓焕煥涣渙黄黃谎謊挥揮辉輝毁毀贿賄秽穢会會烩燴汇匯讳諱诲誨绘繪荤葷浑渾获獲货貨祸禍击擊积積饥饑迹跡讥譏鸡雞绩績缉緝辑輯级級挤擠蓟薊剂劑济濟计計记記际際继繼纪紀夹夾荚莢颊頰贾賈钾鉀驾駕歼殲监監坚堅笺箋间間艰艱缄緘检檢碱堿硷鹼拣揀捡撿简簡俭儉减減槛檻鉴鑒践踐贱賤见見键鍵舰艦剑劍饯餞渐漸溅濺涧澗将將浆漿蒋蔣桨槳奖獎讲講酱醬胶膠浇澆骄驕娇嬌搅攪铰鉸矫矯侥僥脚腳饺餃缴繳绞絞轿轎较較阶階节節结結诫誡届屆紧緊锦錦仅僅谨謹进進晋晉烬燼尽盡劲勁荆荊茎莖鲸鯨经經颈頸静靜镜鏡径徑痉痙竞競净凈纠糾厩廄旧舊驹駒举舉锯鋸惧懼剧劇鹃鵑绢絹觉覺决決诀訣绝絕钧鈞军軍骏駿开開凯凱颗顆壳殼课課垦墾恳懇抠摳库庫裤褲块塊侩儈宽寬矿礦旷曠况況亏虧岿巋窥窺馈饋溃潰扩擴阔闊莱萊来來赖賴蓝藍栏欄拦攔篮籃阑闌兰蘭澜瀾谰讕揽攬览覽懒懶缆纜烂爛滥濫捞撈劳勞涝澇乐樂镭鐳垒壘类類泪淚鲤鯉礼禮丽麗厉厲励勵砾礫历歷沥瀝隶隸俩倆联聯莲蓮连連镰鐮涟漣敛斂脸臉链鏈恋戀炼煉练練粮糧凉涼两兩辆輛谅諒疗療辽遼镣鐐猎獵临臨邻鄰鳞鱗凛凜赁賃龄齡铃鈴灵靈领領馏餾刘劉龙龍聋聾咙嚨笼籠垄壟拢攏陇隴楼樓娄婁搂摟篓簍芦蘆卢盧颅顱庐廬炉爐掳擄卤鹵虏虜鲁魯赂賂禄祿录錄陆陸驴驢吕呂铝鋁侣侶屡屢缕縷虑慮滤濾绿綠峦巒挛攣孪孿滦灤乱亂抡掄轮輪伦倫仑侖沦淪纶綸论論萝蘿罗羅逻邏锣鑼箩籮骡騾骆駱络絡妈媽玛瑪码碼蚂螞马馬骂罵吗嗎买買麦麥卖賣迈邁脉脈瞒瞞馒饅蛮蠻满滿谩謾猫貓锚錨铆鉚贸貿没沒镁鎂门門闷悶们們锰錳梦夢谜謎弥彌觅覓幂冪绵綿缅緬庙廟灭滅悯憫闽閩鸣鳴铭銘谬謬谋謀亩畝呐吶钠鈉纳納难難挠撓脑腦恼惱闹鬧馁餒内內拟擬腻膩撵攆酿釀鸟鳥聂聶啮嚙镊鑷镍鎳柠檸狞獰拧擰钮鈕纽紐脓膿浓濃农農疟瘧诺諾欧歐鸥鷗殴毆呕嘔沤漚盘盤庞龐抛拋赔賠喷噴鹏鵬骗騙飘飄频頻贫貧凭憑评評泼潑颇頗铺鋪谱譜脐臍齐齊骑騎岂豈启啟弃棄讫訖牵牽钎釬铅鉛迁遷签簽谦謙钱錢钳鉗潜潛浅淺谴譴堑塹枪槍呛嗆墙墻蔷薔强強抢搶锹鍬桥橋乔喬侨僑翘翹窍竅窃竊钦欽亲親寝寢轻輕氢氫倾傾顷頃请請庆慶琼瓊穷窮趋趨区區躯軀驱驅龋齲颧顴权權劝勸却卻鹊鵲让讓饶饒绕繞热熱韧韌认認纫紉荣榮绒絨软軟锐銳闰閏润潤萨薩鳃鰓赛賽伞傘丧喪骚騷扫掃涩澀杀殺刹剎纱紗筛篩删刪闪閃陕陜赡贍缮繕墒墑伤傷赏賞烧燒绍紹赊賒摄攝慑懾设設绅紳审審婶嬸肾腎渗滲声聲绳繩师師狮獅湿濕诗詩时時蚀蝕实實识識驶駛势勢释釋饰飾视視试試寿壽兽獸枢樞输輸书書赎贖属屬术術树樹竖豎数數帅帥双雙谁誰税稅顺順说說硕碩烁爍丝絲饲飼耸聳怂慫颂頌讼訟诵誦擞擻苏蘇诉訴肃肅虽雖随隨绥綏岁歲孙孫损損笋筍缩縮琐瑣锁鎖獭獺挞撻态態摊攤贪貪瘫癱滩灘坛壇谭譚谈談叹嘆汤湯烫燙涛濤绦絳讨討腾騰誊謄锑銻题題屉屜条條贴貼铁鐵厅廳烃烴铜銅统統头頭秃禿图圖团團颓頹蜕蛻脱脫鸵鴕驮馱驼駝椭橢袜襪弯彎湾灣顽頑韦韋违違围圍为為潍濰维維苇葦伟偉伪偽纬緯谓謂卫衛温溫闻聞纹紋稳穩问問挝撾蜗蝸涡渦窝窩卧臥呜嗚钨鎢乌烏诬誣无無芜蕪吴吳坞塢雾霧务務误誤锡錫牺犧袭襲习習铣銑戏戲细細虾蝦辖轄峡峽侠俠狭狹厦廈吓嚇鲜鮮纤纖贤賢衔銜闲閑显顯险險现現献獻县縣馅餡宪憲线線厢廂镶鑲乡鄉详詳响響项項萧蕭嚣囂销銷晓曉啸嘯协協挟挾携攜胁脅谐諧写寫泻瀉谢謝锌鋅衅釁兴興汹洶锈銹绣繡虚虛嘘噓须須许許叙敘绪緒续續轩軒悬懸选選癣癬绚絢学學勋勛询詢寻尋驯馴训訓讯訊逊遜压壓鸦鴉鸭鴨哑啞亚亞讶訝阉閹烟煙盐鹽严嚴颜顏阎閻艳艷厌厭砚硯彦彥谚諺验驗鸯鴦杨楊扬揚疡瘍阳陽养養样樣瑶瑤摇搖尧堯遥遙窑窯谣謠药藥爷爺页頁业業叶葉医醫铱銥颐頤遗遺仪儀蚁蟻艺藝亿億忆憶义義诣詣议議谊誼译譯绎繹荫蔭阴陰银銀饮飲隐隱樱櫻婴嬰鹰鷹应應缨纓莹瑩萤螢营營荧熒蝇蠅赢贏颖穎哟喲拥擁痈癰咏詠忧憂邮郵铀鈾犹猶诱誘舆輿鱼魚渔漁娱娛屿嶼语語狱獄誉譽预預驭馭鸳鴛渊淵辕轅园園员員圆圓缘緣远遠约約跃躍钥鑰粤粵悦悅阅閱郧鄖匀勻陨隕运運蕴蘊酝醞晕暈韵韻杂雜灾災载載攒攢暂暫赞贊赃贓脏臟凿鑿枣棗责責择擇则則泽澤贼賊赠贈轧軋铡鍘闸閘栅柵诈詐斋齋债債毡氈盏盞斩斬辗輾崭嶄栈棧战戰绽綻张張涨漲帐帳账賬胀脹赵趙蛰蟄辙轍锗鍺这這贞貞针針侦偵诊診镇鎮阵陣挣掙睁睜狰猙争爭帧幀郑鄭证證织織职職执執纸紙挚摯掷擲帜幟质質滞滯钟鐘终終肿腫众眾诌謅轴軸皱皺昼晝骤驟猪豬诸諸诛誅烛燭瞩矚嘱囑贮貯铸鑄驻駐专專砖磚转轉赚賺桩樁装裝妆妝壮壯状狀锥錐赘贅坠墜缀綴谆諄着著浊濁兹茲资資渍漬踪蹤综綜总總纵縱邹鄒诅詛组組钻鑽".match(/../gu).map((x) => [...x]));
const hant = (s) => [...String(s ?? "")].map((c) => HANT.get(c) || c).join("");
// receipt lines that are not goods: only ever dropped when the line has no quantity and no amount of its own
const NOT_GOODS = /^(交易序號|共\d+件|小計|總金額|合計|已收|應收|應付|實收|找零|現金|刷卡|信用卡|卡號|授權碼|悠遊卡|悠游卡|餘額|本次點數|轉帳|銷售額|稅額|備註|備注|金額Amount|數量Qty|退貨電子發票)/;
const goods = (items) => (items || []).filter((i) => i.qty != null || i.amount != null || !NOT_GOODS.test(hant(i.desc).replace(/\s/g, "")));

// Law names for citation links in Chinese (pcode on law.moj.gov.tw)
const LAW_ZH = { G0340080: "營業稅法", G0340081: "營業稅法施行細則", G0340051: "營利事業所得稅查核準則", G0340003: "所得稅法" };

// Voucher kinds as the reader names them
const DOC_TYPE = {
  zh: { triplicate_invoice: "三聯式發票", e_invoice: "電子發票證明聯", two_part_register: "二聯式收銀機發票", receipt: "收據",
        transport_ticket: "交通票", customs_payment: "海關代徵營業稅繳納證" },
  en: { triplicate_invoice: "Triplicate invoice", e_invoice: "E-invoice printout", two_part_register: "Two-part register invoice",
        receipt: "Receipt", transport_ticket: "Transport ticket", customs_payment: "Customs VAT certificate" },
};

// ---------- the guessing game (guess.js) and the show table (--booth) ----------
Object.assign(I18N.zh, {
  gEntry: "第一次看到這個？先猜 3 題，看它在抓什麼",
  gWhat: "報稅前幫你檢查發票", gSynth: "這裡的發票都是做出來的範例",
  gPos: "第 {i} 題，共 {n} 題", gNextOne: "換下一位", gExit: "離開", gAgain: "再玩一次",
  gHow: "點一張發票，或按", gSkip: "看不出來，直接看答案",
  gCard: "第 {n} 張", gYours: "你選這張", gThis: "是這張", gYoursRight: "你選這張，就是它",
  gRight: "猜對了。", gWrong: "答案是第 {n} 張。", gNext: "下一題", gSeeEnd: "看結果",
  gWineLead: "公司買東西付的營業稅，報稅時通常可以扣回來。", gWineAsk: "這 3 張發票，有 1 張很可能不能扣。你猜哪一張？",
  gWineV: "租單車的公司，買了 3 瓶紅酒。", gWineWhy: "請客、送禮的酒，稅不能扣（營業稅法第 19 條）。電腦把它挑出來，請人先問清楚用途。",
  gWineShort: "買紅酒，稅可能不能扣",
  gLateLead: "現在要報的是 9 月和 10 月的稅。", gLateAsk: "這 3 張發票，哪一張不該放進來？",
  gLateV: "這張是 11 月 4 日開的。", gLateWhy: "它混在 10 月的資料夾裡。11 月的發票要等下一期才能報，電腦先把它挑出來。",
  gLateShort: "日期不在這一期",
  gUbnLead: "每家店都有一組 8 個數字的統一編號。", gUbnAsk: "這 2 張是同一家店開的，有 1 張的賣方統編印錯了。哪一張？",
  gUbnV: "41110459 是錯的。", gUbnWhy: "統一編號有固定算法，這一組算不過，另一張的 41120459 算得過。只差一個數字，人很難看出來，電腦每一張都會算。",
  gUbnShort: "統一編號印錯一個數字",
  gEndTitle: "你猜對 {k} 題，共 {n} 題", gEndLine: "這 {n} 個問題，電腦都自己找出來了，再交給人決定。報稅前把每張發票檢查一遍，就是它在做的事。",
  gYouRight: "你猜對了", gYouPicked: "你選第 {n} 張", gYouSkipped: "你直接看了答案",
  gEndAll: "同一批範例，這一期有 {n} 張發票和收據。電腦全部讀過，結果是：",
  gEndMust: "張一定要人決定", gEndLook: "張建議看一下", gEndOk: "張沒有發現問題", gSee: "看它怎麼檢查這 {n} 張",
  gWait: "發票準備中…", gFail: "範例沒有載入成功。", gRetry: "再試一次",
  ev_sample_copied: "放入隨附的範例結果",
});
Object.assign(I18N.en, {
  gEntry: "New here? Guess 3 invoices and see what it catches",
  gWhat: "Checks your invoices before you file tax", gSynth: "Every invoice here is a made-up sample",
  gPos: "Question {i} of {n}", gNextOne: "Next visitor", gExit: "Leave", gAgain: "Play again",
  gHow: "Click an invoice, or press", gSkip: "I can't tell, show me",
  gCard: "Invoice {n}", gYours: "Your pick", gThis: "This one", gYoursRight: "Your pick, and it is the one",
  gRight: "Correct.", gWrong: "It is invoice {n}.", gNext: "Next question", gSeeEnd: "See the result",
  gWineLead: "A company can usually claim back the sales tax on what it buys.", gWineAsk: "On 1 of these 3 it probably cannot. Which one?",
  gWineV: "A bike rental firm bought red wine.", gWineWhy: "Tax on wine for guests or gifts cannot be claimed (VAT Act, Article 19). The computer picks it out so a person can ask what it was for.",
  gWineShort: "Red wine: the tax may not count",
  gLateLead: "This tax return covers September and October.", gLateAsk: "Which of these 3 invoices does not belong in it?",
  gLateV: "This one is dated 4 November (115 is the year 2026).", gLateWhy: "It was sitting in the October folder. A November invoice waits for the next return, so the computer sets it aside.",
  gLateShort: "Dated outside this period",
  gUbnLead: "Every shop has an 8-digit tax ID.", gUbnAsk: "Same shop on both, but 1 seller tax ID (賣方統編) is misprinted. Which one?",
  gUbnV: "41110459 is wrong.", gUbnWhy: "Tax IDs follow a fixed sum. This one fails it; 41120459 on the other invoice passes. One digit apart is hard to spot, and the computer checks every invoice.",
  gUbnShort: "Tax ID with one wrong digit",
  gEndTitle: "You got {k} of {n}", gEndLine: "The computer found all {n} by itself and leaves the decision to a person. That is what it does: it checks every invoice before you file.",
  gYouRight: "You got it", gYouPicked: "You picked invoice {n}", gYouSkipped: "You went straight to the answer",
  gEndAll: "The same sample period has {n} invoices and receipts. The computer read them all:",
  gEndMust: "need a person to decide", gEndLook: "worth a look", gEndOk: "nothing found", gSee: "See how it checked all {n}",
  gWait: "Getting the invoices ready…", gFail: "The samples did not load.", gRetry: "Try again",
  ev_sample_copied: "bundled sample result copied in",
});
