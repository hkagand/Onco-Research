"use strict";

const ovarianEvidence = Object.freeze({
  pdq: "https://www.cancer.gov/types/ovarian/hp/ovarian-epithelial-treatment-pdq",
  gog0218: "https://pubmed.ncbi.nlm.nih.gov/31216226/",
});

function reviewOvarianEvidence({histology, stage, setting, residual}) {
  const missing = [
    [histology, "patoloji"],
    [stage, "FIGO evresi"],
    [setting, "tedavi ve ameliyat bağlamı"],
  ].filter(([value]) => !value).map(([, label]) => label);
  if (missing.length) return {state: "missing", missing, cards: []};
  if (histology !== "high-grade-serous" || !["III", "IV"].includes(stage) ||
      setting !== "post-primary-surgery") return {state: "outside", cards: []};

  const cards = [{
    title: "Karboplatin + paklitaksel",
    used: ["Patoloji", "FIGO evresi", "Primer cerrahi sonrası ilk basamak"],
    category: "Başlangıç kemoterapisi için referans rejim",
    detail: "NCI PDQ, ileri evre hastalıkta cerrahi sonrası platin bazlı kemoterapiyi özetler. Bu kombinasyon GOG-0218'in kontrol koludur.",
    links: [["NCI PDQ", ovarianEvidence.pdq], ["GOG-0218", ovarianEvidence.gog0218]],
  }];
  if (stage === "IV" || residual === "present") {
    cards.push({
      title: "Karboplatin + paklitaksel + bevacizumab, ardından bevacizumab",
      used: ["Patoloji", "FIGO evresi", "Primer cerrahi sonrası ilk basamak",
             ...(stage === "III" ? ["Cerrahi sonrası rezidü var"] : [])],
      category: "Faz III çalışmada değerlendirilen ekleme ve idame stratejisi",
      detail: "GOG-0218, evre IV veya tam rezeksiyon sağlanmamış evre III bağlamında bu stratejiyi değerlendirdi. Progresyonsuz sağkalımda iyileşme görüldü. Nihai analiz genel örneklemde genel sağkalım artışı göstermedi.",
      links: [["NCI PDQ ve çalışmanın özeti", ovarianEvidence.pdq],
              ["GOG-0218 nihai genel sağkalım analizi", ovarianEvidence.gog0218]],
    });
  }
  return {state: "review", cards, needsResidual: stage === "III" && !residual};
}

function describeMolecular(record) {
  if (!record.status) return {state: "Belirtilmedi", rows: []};
  if (record.status !== "available") return {state: "Rapor mevcut değil", rows: []};
  const rows = [
    ["Test", {brca: "BRCA1/2 dizileme", hrd: "HRD testi", rna: "RNA-seq",
              other: "Diğer test"}[record.test]],
    ["Örnek", {tumor: "Tümör dokusu", blood: "Kan", other: "Diğer örnek"}[record.specimen]],
    ["Raporlanan sonuç", record.finding.trim()],
    ["Kaynak", {laboratory: "Laboratuvar raporu", publication: "Araştırma veri seti / yayın",
                synthetic: "Sentetik örnek"}[record.source]],
  ];
  const missing = rows.filter(([, value]) => !value).map(([label]) => label);
  return {state: missing.length ? "Eksik: " + missing.join(", ") : "Beyan edilen bulgu kaydedildi",
          rows: rows.filter(([, value]) => value)};
}

function describeCaseInputs(imaging, molecular) {
  const fileStatus = {missing: "Yüklenmedi", loaded: "Yüklendi", synthetic: "Sentetik örnek"};
  const alignment = {aligned: "Gridler eşleşiyor", separate: "Gridler farklı",
                     unavailable: "İki dosya gerekli"};
  const report = describeMolecular(molecular);
  return [
    ["MR", imaging.loading ? "Dosya okunuyor" : fileStatus[imaging.image]],
    ["Tümör maskesi", fileStatus[imaging.mask]],
    ["Görüntü–maske uyumu", alignment[imaging.alignment]],
    ["Maskeden ölçülen hacim", imaging.loading ? "Bekleniyor" : imaging.volume],
    ["Moleküler rapor", report.state], ...report.rows,
  ];
}

function bindOvarianEvidence() {
  const get = id => document.getElementById(id);
  const form = get("ovarianEvidenceForm");
  const status = get("ovarianEvidenceStatus");
  const results = get("ovarianEvidenceCards");
  const value = id => get(id).value;
  function readCase() {
    return {
      histology: value("reviewHistology"), stage: value("reviewStage"),
      setting: value("reviewSetting"), residual: value("reviewResidual"),
      imaging: readCaseImaging(), molecular: {
        status: value("reviewMolecular"), test: value("reviewMolecularTest"),
        specimen: value("reviewMolecularSpecimen"), finding: value("reviewMolecularFinding"),
        source: value("reviewMolecularSource"),
      },
    };
  }

  function renderInputs(record) {
    get("reviewMolecularDetails").hidden = record.molecular.status !== "available";
    const summary = get("ovarianCaseInputs");
    summary.replaceChildren();
    for (const [label, state] of describeCaseInputs(record.imaging, record.molecular)) {
      const key = document.createElement("dt");
      const detail = document.createElement("dd");
      key.textContent = label;
      detail.textContent = state;
      summary.append(key, detail);
    }
  }

  function render(event) {
    event?.preventDefault();
    results.replaceChildren();
    const record = readCase();
    renderInputs(record);
    const review = reviewOvarianEvidence(record);
    if (review.state === "missing") {
      status.textContent = "Kanıt eşleştirmesi için eksik bilgi: " + review.missing.join(", ") + ".";
      return;
    }
    if (review.state === "outside") {
      status.textContent = "Bu kanıt kartları, primer cerrahi sonrası ilk basamak evre III–IV yüksek dereceli seröz over kanseriyle sınırlı.";
      return;
    }
    status.textContent = review.needsResidual
      ? "Referans rejim gösteriliyor. GOG-0218 popülasyonuyla eşleştirmek için evre III rezidü bilgisi gerekiyor."
      : `${review.cards.length} kaynaklı kanıt kartı. Kartlar klinik faydaya göre sıralanmadı.`;
    for (const card of review.cards) {
      const article = document.createElement("article");
      const title = document.createElement("h3");
      const category = document.createElement("small");
      const detail = document.createElement("p");
      title.textContent = card.title;
      category.textContent = card.category;
      detail.textContent = card.detail;
      const provenance = document.createElement("p");
      provenance.textContent = "Kartın dayandığı vaka bilgileri: " + card.used.join(", ") + ".";
      const unused = document.createElement("small");
      unused.textContent = "MR, maske ve moleküler rapor bu kartın seçiminde kullanılmadı.";
      article.append(title, category, detail, provenance, unused);
      const links = document.createElement("ul");
      for (const [label, href] of card.links) {
        const item = document.createElement("li");
        const anchor = document.createElement("a");
        anchor.href = href;
        anchor.textContent = label;
        item.append(anchor);
        links.append(item);
      }
      article.append(links);
      results.append(article);
    }
  }

  form.addEventListener("submit", render);
  document.addEventListener("onco-imaging-change", () => renderInputs(readCase()));
  renderInputs(readCase());
  form.addEventListener("input", () => {
    renderInputs(readCase());
    results.replaceChildren();
    status.textContent = "Bağlam değişti. Kanıt kartlarını yeniden oluştur.";
  });
  get("loadOvarianExample").addEventListener("click", () => {
    if (get("demo").disabled) return;
    get("demo").click();
    get("reviewMolecular").value = "available";
    get("reviewMolecularTest").value = "brca";
    get("reviewMolecularSpecimen").value = "tumor";
    get("reviewMolecularFinding").value = "Sentetik örnek bulgu: klinik anlamı belirsiz varyant";
    get("reviewMolecularSource").value = "synthetic";
    get("reviewHistology").value = "high-grade-serous";
    get("reviewStage").value = "III";
    get("reviewSetting").value = "post-primary-surgery";
    get("reviewResidual").value = "present";
    render();
  });
}

if (typeof document !== "undefined") bindOvarianEvidence();
