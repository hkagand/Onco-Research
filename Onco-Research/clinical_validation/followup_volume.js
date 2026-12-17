"use strict";
(() => {
  const byId = id=>document.getElementById(id);
  const form = byId("followupForm");
  const fileInput = byId("followupMask");
  const confirmation = byId("followupConfirm");
  const result = byId("followupResult");
  const baselineDate = byId("baselineDate");
  const followupDate = byId("followupDate");
  let revision=0;

  function volume(item) {
    const voxel = voxelVolume(item.affine) ||
      item.spacingMm?.reduce((product,spacing)=>product*spacing,1);
    if (!Number.isFinite(voxel) || voxel<=0 || item.spacingMm?.some(spacing=>spacing<=0))
      throw Error("Her iki maskede de geçerli fiziksel voksel boyutu gerekli.");
    const count = measure(item).count;
    if (!count) throw Error("Boş maske bulundu. İşaretlemenin doğru kaydedildiğini kontrol edin.");
    return count*voxel/1000;
  }

  function invalidate() {
    revision++;
    result.textContent="";
    delete result.dataset.measured;
  }

  form.addEventListener("input",invalidate);
  document.addEventListener("onco-imaging-change",()=>{
    invalidate();
    fileInput.value="";
    confirmation.checked=false;
    baselineDate.value="";
    followupDate.value="";
  });
  form.addEventListener("submit",async event=>{
    event.preventDefault();
    invalidate();
    const ticket=revision;
    const baseline=mask;
    const file=fileInput.files[0];
    if (!confirmation.checked || !file || !baseline || !uploaded.mask ||
        readerMain.dataset.exampleSource || (image && !match(image,baseline))) {
      result.textContent="Önce uyumlu başlangıç maskesini yükleyin ve iki maskenin aynı bölgeye ait olduğunu onaylayın.";
      return;
    }
    const elapsed=(followupDate.valueAsNumber-baselineDate.valueAsNumber)/86400000;
    if (!Number.isInteger(elapsed) || elapsed<=0) {
      result.textContent="Takip MR tarihi başlangıç MR tarihinden sonra olmalı.";
      return;
    }
    try {
      const before=volume(baseline);
      const after=volume(await read(file));
      if (ticket!==revision) return;
      const change=100*(after-before)/before;
      const label=change<0 ? "azalma" : change>0 ? "artış" : "değişim";
      result.dataset.measured = "true";
      result.textContent = format(before)+" mL → "+format(after)+" mL · %"+
        format(Math.abs(change))+" "+label+" · "+elapsed+" gün arayla. "+
        "İşaretli bölgenin gözlenen hacim farkı.";
    } catch (error) {
      if (ticket===revision) result.textContent=error.message;
    }
  });
})();
