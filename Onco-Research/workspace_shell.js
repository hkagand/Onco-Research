"use strict";
(() => {
  const byId = id => document.getElementById(id);
  const shell = document.querySelector(".onco-shell");
  const sidebar = byId("workspaceSidebar");
  const menu = byId("workspaceMenu");
  const links = Array.from(sidebar.querySelectorAll('nav a[href^="#"]'));
  const stageByView = {
    home: "home", myfiles: "myfiles", brain: "brain", example: "brain",
    rna: "rnaWorkspace", assistant: "assistantWorkspace",
    review: "compoundWorkspace", transport: "transport-workspace", protein: "proteinWorkspace",
    outcome: "caseOutcome",
    tools: "tools", findings: "tools"
  };

  function menuOpen(open) {
    shell.dataset.menuOpen = String(open);
    menu.setAttribute("aria-expanded", String(open));
  }

  function refreshCaseState() {
    const imaging = readCaseImaging();
    const profile = drugPanel.snapshot();
    const activeCase = !byId("compactResults").hidden;
    const example = Boolean(readerMain.dataset.exampleSource);
    const measured = !imaging.loading && !example && imaging.volume !== "—" &&
      imaging.mask === "loaded" && imaging.alignment === "aligned";
    const panelGenes = Number(profile.matched_genes) || 0;
    const setReview = (id, label, ready = false) => {
      const node = byId(id);
      node.textContent = label;
      node.parentElement.dataset.ready = ready ? "yes" : "pending";
    };
    setReview("reviewClinical", activeCase ? byId("compactCase").textContent : "Vaka bilgisi bekleniyor");
    setReview("reviewImaging", imaging.loading ? "Görüntü okunuyor" : example ? "Örnek görüntü" :
      measured ? (mask?.origin || "Yüklenen maske") + " · " + imaging.volume :
      imaging.mask === "loaded" ? "MR ve maske uyumunu kontrol edin" :
      imaging.image === "loaded" ? "MR açık · sınır bekleniyor" : "Görüntü bekleniyor", measured && !mask?.origin);
    setReview("reviewRNA", profile.cell_line === 1 ? "Hücre hattı örneği" :
      profile.cell_line === 0 ? "Hasta dosyası · panelde " + panelGenes + " gen" :
      "Dosya bekleniyor", profile.cell_line === 0 && panelGenes === 256);
    byId("railCaseStatus").textContent = byId("compactResults").hidden ? "Klinik bağlam" : "Vaka açıldı";
    byId("railImagingStatus").textContent = imaging.loading ? "Görüntü okunuyor" :
      readerMain.dataset.exampleSource ? "Örnek görüntü" :
      imaging.image === "loaded" && imaging.alignment === "aligned" && imaging.volume !== "—" ? imaging.volume + " · maske açık" :
      imaging.image === "loaded" ? "MR açık · maske bekleniyor" : "Dosya bekleniyor";
    byId("railRNAStatus").textContent = profile.cell_line === 1 ? "Hücre hattı açık" :
      profile.cell_line === 0 ? "Hasta profili açık" : "Dosya bekleniyor";
  }

  function applyRoute() {
    const route = location.hash.slice(1) || "home";
    const active = links.find(link=>link.hash === "#" + route) ||
      links.find(link=>link.hash === "#" + stageByView[readerMain.dataset.view]);
    for (const link of links) {
      if (link === active) link.setAttribute("aria-current","page");
      else link.removeAttribute("aria-current");
    }
    const secondary = active?.closest("details");
    if (secondary) secondary.open = true;
    byId("workspacePage").textContent = active?.querySelector("span:nth-child(2)")?.firstChild.textContent.trim() ||
      active?.textContent.trim() || "Araştırma araçları";
    const rna = byId("drugWorkspace");
    const standalone = readerMain.dataset.view === "rna";
    const mount = byId(standalone ? "rnaMount" : "drugResearchMount");
    if (rna.parentElement !== mount) mount.append(rna);
    if (standalone) rna.open = true;
    refreshCaseState();
    menuOpen(false);
  }

  menu.addEventListener("click",()=>menuOpen(menu.getAttribute("aria-expanded") !== "true"));
  sidebar.addEventListener("click",event=>{if(event.target.closest("a")) menuOpen(false);});
  document.addEventListener("keydown",event=>{
    if (event.key === "Escape" && shell.dataset.menuOpen === "true") {
      menuOpen(false);
      menu.focus();
    }
  });
  new MutationObserver(refreshCaseState).observe(byId("compactResults"),{attributes:true,attributeFilter:["hidden"]});
  for (const event of ["onco-imaging-change","onco-rna-change"]) document.addEventListener(event,refreshCaseState);
  window.addEventListener("hashchange",applyRoute);
  applyRoute();
})();
