"use strict";

const exampleRegimens = [
  {name: "Örnek rejim A", pathology: "A", line: "1", signature: "a", threshold: 0.7},
  {name: "Örnek rejim B", pathology: "A", line: "1", signature: "b", threshold: 0.5},
  {name: "Örnek rejim C", pathology: "A", line: "1", signature: "a", threshold: 0.4},
  {name: "Örnek rejim D", pathology: "A", line: "2", signature: "b", threshold: 0.7},
  {name: "Örnek rejim E", pathology: "B", line: "1", signature: "a", threshold: 0.6},
];

function evaluateExampleCase(context) {
  const missing = [];
  if (!context.geometry) missing.push("görüntü ve maske geometrisi");
  if (!context.pathology) missing.push("patoloji bağlamı");
  if (!context.line) missing.push("tedavi basamağı");
  if (![context.a, context.b].every(value => Number.isFinite(value) && value >= 0 && value <= 1)) {
    missing.push("0–1 aralığında iki moleküler imza skoru");
  }
  if (missing.length) return {missing, candidates: []};

  const candidates = exampleRegimens
    .filter(rule => rule.pathology === context.pathology && rule.line === context.line &&
                    context[rule.signature] >= rule.threshold)
    .map(rule => ({...rule, score: context[rule.signature]}))
    .sort((left, right) => right.score - left.score || left.name.localeCompare(right.name, "tr"))
    .slice(0, 3);
  return {missing, candidates};
}

function bindExampleCase() {
  const get = id => document.getElementById(id);
  const candidates = get("unifiedCandidates");
  const status = get("unifiedStatus");
  const inputs = get("unifiedInputs");
  const number = id => get(id).valueAsNumber;
  let active = false;

  function invalidate() {
    active = false;
    candidates.replaceChildren();
    inputs.disabled = true;
    status.textContent = "Vaka değişti. Aday akışını yeniden denemek için sentetik vakayı yükle.";
  }

  get("demo").addEventListener("click", invalidate);
  for (const id of ["image", "mask"]) get(id).addEventListener("change", invalidate);
  get("unifiedCaseForm").addEventListener("input", () => {
    candidates.replaceChildren();
    status.textContent = "Girdiler değişti. Aday kartlarını yeniden oluştur.";
  });
  get("loadUnifiedCase").addEventListener("click", () => {
    if (get("demo").disabled) return;
    get("demo").click();
    get("demoPathology").value = "A";
    get("demoLine").value = "1";
    get("demoExpressionA").value = "0.84";
    get("demoExpressionB").value = "0.68";
    inputs.disabled = false;
    active = true;
    status.textContent = "Sentetik MR, maske ve moleküler skorlar yüklendi.";
  });
  get("unifiedCaseForm").addEventListener("submit", event => {
    event.preventDefault();
    if (!active) return;
    candidates.replaceChildren();
    const volume = get("volume").textContent;
    const geometry = /mL$/.test(volume.trim());
    const result = evaluateExampleCase({
      geometry,
      pathology: get("demoPathology").value,
      line: get("demoLine").value,
      a: number("demoExpressionA"),
      b: number("demoExpressionB"),
    });
    if (result.missing.length) {
      status.textContent = "Eksik girdi: " + result.missing.join(", ") + ".";
      return;
    }
    status.textContent = result.candidates.length
      ? `${result.candidates.length} kurgusal aday. Maskeden ölçülen örnek hacim: ${volume}.`
      : "Örnek kuralları karşılayan aday bulunamadı.";
    for (const rule of result.candidates) {
      const card = document.createElement("article");
      const title = document.createElement("h3");
      const reason = document.createElement("p");
      const evidence = document.createElement("small");
      title.textContent = rule.name;
      reason.textContent = `Patoloji ve basamak eşleşti. İmza ${rule.signature.toUpperCase()} skoru ${rule.score.toFixed(2)}, örnek eşik ${rule.threshold.toFixed(2)}.`;
      evidence.textContent = "Kanıt: sentetik senaryo kuralı. Geometri vaka özeti için kullanılır.";
      card.append(title, reason, evidence);
      candidates.append(card);
    }
  });
}

if (typeof document !== "undefined") bindExampleCase();
