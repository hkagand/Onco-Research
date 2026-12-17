"use strict";

(() => {
  const byId = id => document.getElementById(id);
  const view = byId("caseOutcome");
  let reviewedProtein = null;

  function append(parent, tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    parent.append(node);
    return node;
  }

  function addEvidence(list, label, value, route, action) {
    const row = append(list, "p", label + " · " + value + " ");
    append(row, "a", action).href = route;
  }

  function render() {
    if (readerMain.dataset.view !== "outcome") return;
    const visit = caseVisit.snapshot();
    const imaging = readCaseImaging();
    const imageReview = globalThis.readImagingReview?.();
    const rna = drugPanel.snapshot();
    const linkedMR = visit.linked && !readerMain.dataset.exampleSource &&
      !imaging.loading && imaging.image === "loaded";
    const linkedImaging = linkedMR && imaging.mask === "loaded" &&
      imaging.alignment === "aligned" && imaging.volume !== "—";
    const linkedRNA = visit.linked && rna.cell_line === 0;
    const notes = visit.demo ? [] : [
      ["diagnosis", "Patoloji"], ["biomarkers", "Biyobelirteç"],
      ["stage", "Evre ve konum"], ["intent", "Amaç ve basamak"],
      ["priorTherapy", "Önceki tedaviler"], ["safetyNotes", "Güvenlilik"]
    ].flatMap(([id, label]) => {
      const value = byId(id).value.trim();
      return value ? [label + " · " + value] : [];
    });
    const recorded = visit.demo ? [] : Array.from(document.querySelectorAll(".regimen"),
      input => input.value.trim()).filter(Boolean);
    const hasInputs = Boolean(visit.context || notes.length || recorded.length || linkedMR || linkedRNA);
    byId("outcomeStatus").textContent = visit.demo
      ? "Örnek vaka açık. Buradaki seçenekler örnek klinik bağlamdan gelir."
      : hasInputs ? "Vaka bilgileri ve bağlı bulgular bu oturumdan alındı."
      : "Özet henüz boş. Vaka bilgilerini ekleyin veya örnek vaka açın.";

    byId("outcomeClinical").textContent = [visit.context, ...notes].filter(Boolean).join(" • ") ||
      "Klinik bilgi girilmedi.";
    byId("outcomeImaging").textContent = linkedImaging
      ? imaging.volume + " işaretli hacim · " + ui.extent.textContent + " · " + (mask.origin || "Yüklenen maske")
      : imaging.loading ? "MR okunuyor."
      : readerMain.dataset.exampleSource ? "Örnek görüntü açık."
      : imaging.alignment === "separate" ? "MR ve maskenin fiziksel konumları uyuşmuyor."
      : imaging.image === "loaded" && imaging.mask === "loaded" && imaging.volume === "—"
        ? "İşaretli bölgenin hacmi ölçülemedi. MR ekranındaki ölçüm notunu kontrol edin."
      : imaging.image === "loaded" && imaging.mask === "loaded"
        ? "MR ve maske açık. Vaka bilgilerinde dosyaların bu vakaya ait olduğunu onaylayın."
      : linkedMR && imageReview?.text ? imageReview.text
      : imaging.image === "loaded" && !visit.linked ? "MR açık. Vaka bilgilerinde bu vakaya bağlayın."
      : imaging.mask === "loaded" ? "Hacim için uyumlu MR ve maske birlikte gerekli."
      : "Vakaya bağlı MR ölçümü yok.";
    byId("outcomeRNA").textContent = linkedRNA
      ? "Yüklenen RNA profili · Araştırma paneliyle eşleşen " + rna.matched_genes + " gen."
      : rna.cell_line === 1 ? "Araştırma hücre hattı profili açık."
      : rna.cell_line === 0 ? "RNA profili açık. Vaka bilgilerinde dosyanın bu vakaya ait olduğunu onaylayın."
      : "Vakaya bağlı RNA profili yok. Moleküler rapor bulguları klinik bilgilerde görünür.";

    const analysis = compoundWorkspace.timeline();
    caseTimeline.render(analysis && (linkedImaging || !analysis.linkable) ? analysis : null,linkedRNA);
    byId("outcomeDecision").textContent = "Kişiye özgü tedavi sırası belirlenemedi. Bu prototipte MR, RNA ve taşınım bulgularının hasta yanıtı, zarar ve tedavi süresini birlikte öngördüğü doğrulanmadı.";
    byId("outcomeNext").textContent = !linkedImaging
      ? "İlk inceleme · Bu vakaya ait MR’ı ve incelenmiş maskeyi bağlayın."
      : !analysis ? "İlk inceleme · İlgili bileşikler için zaman grafiğini çalıştırın."
      : !linkedRNA ? "İlk inceleme · Varsa RNA profili ve doğrulanmış moleküler raporu bu vakaya ekleyin."
      : "Ekip incelemesi · Moleküler bulguları, patolojiyi, önceki tedavileri ve güvenlilik bilgilerini birlikte gözden geçirin.";

    const options = byId("outcomeOptions");
    options.replaceChildren();
    options.hidden = !recorded.length && !visit.options.length;
    byId("outcomeOptionsHeading").textContent = recorded.length ? "Ekibin kaydettiği seçenekler" : "Görüşülecek seçenekler";
    byId("outcomeOptionsStatus").textContent = recorded.length ? "Ekip tarafından girilen sırada."
      : visit.options.length ? "Klinik bağlamla eşleşen çalışma senaryoları. Kişisel yarar sırası için bağımsız klinik doğrulama gerekiyor."
      : "Bu vaka için kaydedilen veya kaynakla eşleşen seçenek bulunmuyor.";
    for (const name of [...new Set(recorded)]) append(options, "li", name);
    if (!recorded.length) {
      for (const item of visit.options) {
        const row = append(options, "li", item.name + " · ");
        const link = append(row, "a", item.source);
        link.href = item.url;
        link.target = "_blank";
        link.rel = "noopener";
      }
    }

    const evidence = byId("outcomeEvidenceItems");
    evidence.replaceChildren();
    const simulations = linkedImaging ? compoundWorkspace.snapshot() : [];
    const followup = byId("followupResult");
    if (linkedImaging && followup.dataset.measured === "true") {
      addEvidence(evidence, "Takip MR", followup.textContent, "#followupWorkspace", "Ölçümü aç");
    }
    if (simulations.length) {
      for (const row of simulations) {
        const label = compoundRecords.find(record => record.key === row.key)?.label || row.key;
        const values = [row.low, row.high].map(format).join(" / ");
        addEvidence(evidence, label + " · taşınım simülasyonu",
          row.hours + " saatte, %" + format(row.threshold * 100) + " eşiğine ulaşan hacim oranı %" + values +
          " (düşük / yüksek geçirgenlik).", "#compoundWorkspace", "Karşılaştırmayı aç");
      }
    } else if (linkedImaging && readBindingTransportSnapshot()) {
      addEvidence(evidence, "Taşınım",
        "Bu maskeyle iki varsayımsal yayılım senaryosu çalıştırıldı.", "#transport-workspace", "Haritayı aç");
    } else {
      addEvidence(evidence, "Taşınım", "Vakaya bağlı simülasyon bulunmuyor.", "#transport-workspace", "Taşınım ekranına git");
    }
    if (reviewedProtein) {
      addEvidence(evidence, "İncelenen deneysel protein referansı", reviewedProtein.name + " · " +
        reviewedProtein.id + ".", "#proteinWorkspace", "3B yapıya git");
    }
  }

  const findPapers = byId("outcomeFindPapers");
  const topic = byId("outcomeTopic");
  const literatureStatus = byId("outcomeLiteratureStatus");
  const bibliography = byId("outcomeLiteratureList");
  let searchVersion = 0;
  topic.addEventListener("change",()=>{
    searchVersion++;
    bibliography.replaceChildren();
    literatureStatus.textContent = "";
    findPapers.disabled = false;
  });
  findPapers.onclick = async () => {
    if (location.protocol !== "http:") {
      literatureStatus.textContent = "Yayın aramasını yerel Onco sunucusunda açın.";
      return;
    }
    const ticket = ++searchVersion;
    bibliography.replaceChildren();
    literatureStatus.textContent = "Yayın kayıtları aranıyor…";
    findPapers.disabled = true;
    try {
      const response = await fetch("/api/literature", {
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({topic:topic.value}),signal:AbortSignal.timeout(25000)
      });
      const result = await response.json();
      if(ticket!==searchVersion) return;
      if(!response.ok) throw Error(result.error);
      literatureStatus.textContent = result.status;
      for(const record of result.entries) {
        const row=append(bibliography,"li","");
        append(row,"a",record.title).href=record.source;
        row.append(" · " + record.origin);
        const detail=append(row,"details","");
        append(detail,"summary","Özet");
        append(detail,"p",record.text);
      }
    } catch (error) {
      if(ticket===searchVersion) literatureStatus.textContent=error.message;
    } finally {
      if(ticket===searchVersion) findPapers.disabled=false;
    }
  };

  function rememberReference() {
    const id = byId("proteinChoice").value;
    reviewedProtein = proteinStructures.find(row => row.id === id);
  }

  function routeChanged() {
    if (readerMain.dataset.view === "protein") rememberReference();
    if (readerMain.dataset.view !== "outcome") caseTimeline.closeMap();
    render();
  }

  byId("proteinChoice").addEventListener("change", rememberReference);
  byId("clinicalPanel").addEventListener("input", render);
  byId("linkFiles").addEventListener("change", render);
  for (const name of ["onco-imaging-change", "onco-imaging-review", "onco-rna-change", "onco-transport-change"]) {
    document.addEventListener(name, render);
  }
  document.addEventListener("onco-compound-timeline",render);
  window.addEventListener("hashchange", routeChanged);
  routeChanged();
})();
