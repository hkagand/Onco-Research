"use strict";

// Conditional equilibrium for one class of independent binding sites.
function summarizeOccupancy(normalizedField, boundaryFree, kd) {
  if (!normalizedField?.length || !Number.isFinite(boundaryFree) || boundaryFree < 0 ||
      !Number.isFinite(kd) || kd <= 0) throw Error("Serbest konsantrasyon ve pozitif Kd gir.");
  let occupancySum = 0, min = Infinity, max = -Infinity;
  for (const normalized of normalizedField) {
    if (!Number.isFinite(normalized) || normalized < 0)
      throw Error("Taşınım alanında geçersiz konsantrasyon var.");
    const free = normalized * boundaryFree;
    if (!Number.isFinite(free)) throw Error("Konsantrasyon hesaplama aralığını aşıyor.");
    const occupancy = free === 0 ? 0 : 1 / (1 + kd / free);
    occupancySum += occupancy;
    min = Math.min(min, occupancy);
    max = Math.max(max, occupancy);
  }
  return {mean: occupancySum / normalizedField.length, min, max, count: normalizedField.length};
}

function occupancyEnvelope(field, freeLow, freeHigh, kdLow, kdHigh) {
  if (freeLow > freeHigh || kdLow > kdHigh)
    throw Error("Üst sınırlar alt sınırların altında olamaz.");
  // Occupancy increases with free concentration and decreases with Kd.
  const low = summarizeOccupancy(field, freeLow, kdHigh);
  const high = summarizeOccupancy(field, freeHigh, kdLow);
  return {meanLow: low.mean, meanHigh: high.mean, voxelLow: low.min,
          voxelHigh: high.max, count: low.count};
}

function bindOccupancyScenario() {
  const form = document.getElementById("occupancyForm");
  const output = document.getElementById("occupancyResult");
  const lines = new Intl.NumberFormat("tr-TR", {style: "percent", maximumFractionDigits: 1});
  function invalidate() {
    output.textContent = "Hesaplamak için taşınımı çalıştır ve senaryo parametrelerini gir.";
  }

  document.addEventListener("onco-transport-change", invalidate);
  form.addEventListener("input", invalidate);
  form.addEventListener("submit", event => {
    event.preventDefault();
    try {
      const snapshot = readBindingTransportSnapshot();
      if (!snapshot) throw Error("Önce tümör maskesiyle taşınımı hesapla.");
      const scenario = Number(form.elements.namedItem("scenario").value);
      const number = name => form.elements.namedItem(name).valueAsNumber;
      const upper = (name, fallback) => form.elements.namedItem(name).value === ""
        ? fallback : number(name);
      const free = number("free"), kd = number("kd");
      const result = occupancyEnvelope(snapshot.fields[scenario], free, upper("freeUpper", free),
                                       kd, upper("kdUpper", kd));
      const interval = (low, high) => low === high ? lines.format(low)
        : `${lines.format(low)}–${lines.format(high)}`;
      output.textContent = `${scenario === 0 ? "Düşük" : "Yüksek"} geçirgenlik, ${snapshot.hours} saat sonunda. `
        + `Voksel ortalaması için senaryo aralığı ${interval(result.meanLow, result.meanHigh)}. `
        + `Tüm voksel ve senaryoların uçları ${interval(result.voxelLow, result.voxelHigh)}. `
        + `Maske vokseli: ${result.count}.`;
    } catch (error) {
      output.textContent = error.message;
    }
  });
}

if (typeof document !== "undefined") bindOccupancyScenario();
